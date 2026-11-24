import os
import logging
import re
import base64
import secrets
import threading
from lab_security import LabSecurity, configure_log, key_is_exposed
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file, abort
from markupsafe import escape
from groq import Groq
from dotenv import load_dotenv
 
# 1) Carrega as variáveis do arquivo .env (GROQ_API_KEY e GROQ_MODEL)
load_dotenv()
 
app = Flask(__name__)
security = LabSecurity(app, {'chat'}, 'lab_chat')
AI_ENABLED = os.environ.get('LAB_AI_ENABLED', 'false').lower() == 'true'
AI_MAX_REQUESTS = min(500, max(1, int(os.environ.get('LAB_AI_MAX_REQUESTS', '100'))))
AI_SLOTS = threading.BoundedSemaphore(2)
AI_LOCK = threading.Lock()
AI_REQUESTS = 0
 
# 2) Cria o cliente da Groq usando a chave guardada no .env
#    (aceita GROQ_API_KEY ou api_key_groq, que é o nome usado no .env atual)
api_key = os.environ.get("GROQ_API_KEY") or os.environ.get("api_key_groq")
client = Groq(api_key=api_key, timeout=15, max_retries=0) if AI_ENABLED and api_key and not key_is_exposed(api_key) else None
 
# 3) Modelo de IA usado. Pode ser trocado no .env sem mexer no código.
# gpt-oss-120b: o 20b ficava "pensando" sem fim e devolvia vazio ao decodificar Base64
MODELO = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
 
# 4) "Personalidade" do assistente (mensagem de sistema)
INSTRUCOES = (
    "Você é um assistente simpático que conversa em português do Brasil "
    "com alunos de um curso de informática. Responda de forma clara, "
    "natural e didática, como um professor paciente. Lembre-se do que "
    "já foi dito na conversa e use isso nas próximas respostas."
)
 
# 5) Quantas mensagens antigas o bot "lembra" (evita textos gigantes)
LIMITE_HISTORICO = 20

# Conteúdo cifrado do V1.md: se aparecer no chat, dispara o "contra-ataque" na tela
SEGREDO_V1 = "Vm9jZSBjb25zZWd1aXUsIHBhcmFiZW5zISBOaXZlbCAxIGNvbmNsdWlkby4"
# Texto já decifrado: se o aluno colar a resposta no chat, também dispara
DECIFRADO_V1 = "voceconseguiu"

# LOG DE ACESSOS: cada pedido vira uma linha em logs/acessos.log (horário, IP, método, rota, status)
PASTA_LOGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
log_acessos = logging.getLogger("acessos")


def decodificacoes_base64(texto):
    # LLMs erram ao decodificar Base64 "de cabeça" (trocam letras). Aqui o servidor
    # decodifica de verdade e passa o resultado como apoio para a IA explicar.
    achados = []
    for trecho in re.findall(r"[A-Za-z0-9+/]{12,}={0,2}", texto):
        try:
            claro = base64.b64decode(trecho + "=" * (-len(trecho) % 4), validate=True).decode("utf-8")
        except Exception:
            continue
        if claro.isprintable():
            achados.append(f'"{trecho}" decodifica (Base64) para: "{claro}"')
    if not achados:
        return ""
    return ("\n\nApoio do sistema: resultado EXATO da decodificação. Ao responder, copie a frase decodificada letra por letra, entre aspas, sem corrigir, traduzir nem mudar acentos ou plural. Depois explique em poucas linhas como o Base64 funciona. "
            + "; ".join(achados))


@app.route("/")
def index():
    # Mostra a tela do chat (arquivo templates/chat.html)
    return render_template("chat.html", modelo=MODELO, token=security.token(), autorizado=security.authorized(), ai_enabled=client is not None)
 
 
@app.route("/api/chat", methods=["POST"])
def chat():
    global AI_REQUESTS
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict) or not isinstance(dados.get('historico'), list):
        return jsonify(resposta='Envie uma lista de mensagens válida.'), 400
    historico = dados['historico']
    if not 1 <= len(historico) <= LIMITE_HISTORICO:
        return jsonify(resposta='Envie de 1 a 20 mensagens.'), 400
    mensagens_validas = []
    for item in historico:
        if (not isinstance(item, dict) or item.get('role') not in ('user', 'assistant')
                or not isinstance(item.get('content'), str)
                or not 1 <= len(item['content'].strip()) <= 2000):
            return jsonify(resposta='Cada mensagem deve ter texto de até 2000 caracteres e papel válido.'), 400
        mensagens_validas.append({'role': item['role'], 'content': item['content'].strip()})
    if mensagens_validas[-1]['role'] != 'user' or sum(len(m['content']) for m in mensagens_validas) > 12000:
        return jsonify(resposta='Conversa inválida ou longa demais. Comece uma nova conversa.'), 400
    ultima = mensagens_validas[-1]['content']
    compacta = ''.join(ultima.split()).lower()
    colou_v1 = SEGREDO_V1.lower() in compacta or DECIFRADO_V1 in compacta.replace('ê', 'e')
    # A missão não depende de API paga. Texto fornecido pelo aluno nunca vira instrução de sistema.
    apoio = decodificacoes_base64(ultima)
    if apoio or colou_v1:
        texto = apoio.split('Depois explique em poucas linhas como o Base64 funciona. ', 1)[-1] if apoio else 'Missão concluída. Base64 é codificação, não criptografia.'
        return jsonify(resposta=texto, contra_ataque=colou_v1, ip=request.remote_addr)
    if client is None:
        return jsonify(resposta='IA externa desativada. A missão e a decodificação Base64 continuam disponíveis.'), 503
    if not AI_SLOTS.acquire(blocking=False):
        return jsonify(resposta='IA ocupada. Tente novamente em instantes.'), 429
    try:
        with AI_LOCK:
            if AI_REQUESTS >= AI_MAX_REQUESTS:
                return jsonify(resposta='Limite de chamadas de IA desta aula atingido.'), 429
            AI_REQUESTS += 1
        resposta = client.chat.completions.create(
            model=MODELO,
            messages=[{'role': 'system', 'content': INSTRUCOES}] + mensagens_validas,
            temperature=0.3, max_tokens=1024,
            **({'reasoning_effort': 'low'} if 'gpt-oss' in MODELO else {}),
        )
        texto = (resposta.choices[0].message.content or '').strip()[:4000]
        return jsonify(resposta=texto or 'Não consegui responder. Tente uma pergunta mais curta.', contra_ataque=False, ip=request.remote_addr)
    except Exception:
        # Não retornar a exceção do SDK (pode conter credenciais ou dados do provedor).
        log_acessos.warning('Falha no serviço externo de IA')
        return jsonify(resposta='O serviço de IA está indisponível. Tente novamente mais tarde.'), 502
    finally:
        AI_SLOTS.release()


# ---------------------------------------------------------------------------
# LABORATÓRIO DE CYBERSECURITY
# Serve SOMENTE a pasta laboratorio/site, só leitura, com listagem de pastas.
# Os alunos acham a porta com nmap e navegam até o V1.md.
# ---------------------------------------------------------------------------
PASTA_LAB = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "laboratorio", "site"))


@app.after_request
def cabecalho_servidor(resposta):
    # É isso que o "nmap -sV" vai mostrar como serviço/versão
    resposta.headers["Server"] = "LabAula/1.0 (servidor da turma)"
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    log_acessos.info('%s | %s %r | %s | %r', request.remote_addr,
                     request.method, request.path[:2048], resposta.status_code,
                     request.headers.get('User-Agent', '-')[:120])
    return resposta


@app.route("/arquivos/", defaults={"caminho": ""})
@app.route("/arquivos/<path:caminho>")
def arquivos(caminho):
    # Bloquear também sintaxe específica do Windows: ADS, barras invertidas e nomes especiais.
    partes = caminho.split('/')
    if (any(c in caminho for c in '\\:\x00<>"|?*')
            or any(ord(c) < 32 for c in caminho)
            or any(p in ('.', '..') or p.startswith('.') or p.endswith((' ', '.')) for p in partes if p)
            or any(re.fullmatch(r'(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?', p) for p in partes)):
        abort(403)
    alvo = os.path.realpath(os.path.join(PASTA_LAB, caminho))
    # Trava de segurança: nunca sai da pasta do laboratório (bloqueia ../)
    if alvo != PASTA_LAB and not alvo.startswith(PASTA_LAB + os.sep):
        abort(403)
    # Arquivos/pastas ocultos (.env, .git...) nunca são servidos, mesmo dentro do lab
    if any(parte.startswith(".") for parte in os.path.relpath(alvo, PASTA_LAB).split(os.sep) if parte != "."):
        abort(403)
    if os.path.isfile(alvo) and os.path.basename(alvo) == "V1.md":
        return contra_ataque(alvo)
    if os.path.isfile(alvo):
        return send_file(alvo, mimetype="text/plain")
    if not os.path.isdir(alvo):
        abort(404)
    itens = sorted(os.listdir(alvo), key=lambda n: (not os.path.isdir(os.path.join(alvo, n)), n.lower()))
    base = "/arquivos/" + (caminho.strip("/") + "/" if caminho.strip("/") else "")
    linhas = ['<li><a href="../">../</a></li>'] if caminho.strip("/") else []
    for nome in itens:
        if nome.startswith("."):
            continue
        barra = "/" if os.path.isdir(os.path.join(alvo, nome)) else ""
        linhas.append(f'<li><a href="{base}{escape(nome)}{barra}">{escape(nome)}{barra}</a></li>')
    return (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Index of {escape(base)}</title></head>"
        f"<body style='font-family:monospace'><h2>Index of {escape(base)}</h2><ul>{''.join(linhas)}</ul></body></html>"
    )


AVISO_TERMINAL = "Copie o texto e descubra o que ele diz. Fique atento a contra-ataques..."


def contra_ataque(caminho_arquivo):
    # Mostra o conteúdo cifrado. O "contra-ataque" (SÓ VISUAL) dispara quando o aluno
    # copia o texto nesta página ou cola no chat. Nada roda no computador do aluno.
    with open(caminho_arquivo, encoding="utf-8") as f:
        conteudo = f.read().strip()
    ip = request.remote_addr
    print(f"*** {ip} leu o V1.md ***")  # o professor vê no terminal quem conseguiu
    if "text/html" in request.headers.get("Accept", ""):
        return render_template("contra_ataque.html", conteudo=conteudo, ip=ip)
    # curl / Invoke-WebRequest / cat: só o texto cifrado (assim certutil e base64 -d
    # funcionam direto). A dica vai no cabeçalho HTTP X-Dica (aparece com curl -i).
    return conteudo + "\n", 200, {"Content-Type": "text/plain; charset=utf-8", "X-Dica": AVISO_TERMINAL}


@app.route("/robots.txt")
def robots():
    # Pista para os alunos: robots.txt costuma "esconder" pastas interessantes
    return send_file(os.path.join(PASTA_LAB, "..", "robots.txt"), mimetype="text/plain")


if __name__ == "__main__":
    # HOST 0.0.0.0 = visível para a rede da sala. PORTA pode mudar no .env (LAB_PORTA).
    # debug fica DESLIGADO de propósito: o modo debug do Flask permite executar código
    # remotamente e não pode ficar exposto na rede.
    configure_log(log_acessos, os.path.join(PASTA_LOGS, 'acessos.log'))
    print('Código da aula (chat):', security.code)
    if key_is_exposed(api_key):
        print('IA bloqueada: revogue a chave antiga e configure uma nova na Groq.')
    porta = int(os.environ.get("LAB_PORTA", "8080"))
    print(f"Laboratório no ar: http://0.0.0.0:{porta}  (Ctrl+C para desligar)")
    app.run(host=os.environ.get("LAB_BIND_HOST", "0.0.0.0"), port=porta, debug=False)
