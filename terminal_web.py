"""Terminal didático: reconhecimento simulado e leitura real apenas do laboratório."""
import base64
import binascii
import ipaddress
import logging
import os
import secrets
import shlex
import threading
import time
from collections import OrderedDict
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError, URLError
from flask import Flask, jsonify, render_template, request, session
from lab_security import LabSecurity, configure_log
from lab_simulator import execute, prepare
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)
security = LabSecurity(app, {'run'}, 'lab_terminal')
app.config.update(MAX_CONTENT_LENGTH=8192, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE='Strict', SESSION_COOKIE_NAME='lab_terminal')
PORTA = int(os.environ.get('LAB_TERM_PORTA', '8081'))
LAB_PORTA = int(os.environ.get('LAB_PORTA', '8080'))
ALVO = os.environ.get('LAB_ALVO', '').strip()
LOCK = threading.Lock()
VAGAS = threading.BoundedSemaphore(4)
ESTADOS = OrderedDict()
LIMITE_BYTES = 262144
log_term = logging.getLogger('terminal')

class SemRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

HTTP = build_opener(ProxyHandler({}), SemRedirect())

def alvo_atual():
    return ALVO or os.environ.get('LAB_SCENARIO_IP', '11.0.65.110')

def conferir_alvo(valor, descoberta=False):
    if valor in {alvo_atual(), 'localhost', '127.0.0.1'}:
        return
    if descoberta:
        try:
            rede = ipaddress.ip_network(valor, strict=False)
            ip = ipaddress.ip_address(alvo_atual())
            if rede.num_addresses <= 2048 and ip in rede:
                return
        except ValueError:
            pass
    raise ValueError('Use somente o alvo indicado na tela. Nenhuma outra máquina será consultada.')

def ler_url(valor):
    u = urlsplit(valor)
    if u.scheme != 'http' or u.username or u.password or u.fragment or u.query:
        raise ValueError('Use uma URL HTTP do laboratório, sem credenciais, query ou fragmento.')
    conferir_alvo(u.hostname)
    if u.port != LAB_PORTA:
        raise ValueError(f'Use somente a porta {LAB_PORTA} do laboratório.')
    caminho = u.path or '/'
    if not (caminho in ('/', '/robots.txt') or caminho.startswith('/arquivos/')):
        raise ValueError('Neste exercício consulte /, /robots.txt ou /arquivos/.')
    # Destino fixo: a URL digitada nunca controla a máquina consultada.
    try:
        resposta = HTTP.open(f'http://127.0.0.1:{LAB_PORTA}{caminho}', timeout=5)
    except HTTPError as e:
        resposta = e
    except (URLError, TimeoutError, OSError):
        raise ValueError('O site não respondeu. Peça ao professor para iniciar o site do laboratório.')
    try:
        with resposta:
            dados = resposta.read(LIMITE_BYTES + 1)
            if len(dados) > LIMITE_BYTES:
                raise ValueError('Resposta maior que o limite do exercício.')
            texto = dados.decode('utf-8', errors='replace')
            cabecalhos = f'HTTP {resposta.code}\n' + str(resposta.headers)
    except (TimeoutError, OSError):
        raise ValueError('Tempo limite ao ler o site do laboratório.')
    return texto, cabecalhos

def executar(linha, estado):
    return execute(linha, estado, alvo_atual(), LAB_PORTA, ler_url)

@app.after_request
def headers(resp):
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['X-Frame-Options'] = 'DENY'
    return resp

@app.get('/')
def index():
    session.setdefault('token', secrets.token_urlsafe(24))
    return render_template('terminal.html', porta=PORTA, alvo=alvo_atual(), lab_porta=LAB_PORTA, token=session['token'], autorizado=security.authorized(), site_host=request.host.split(':')[0])

@app.post('/run')
def run():
    if not session.get('token') or request.headers.get('X-Lab-Token') != session['token']:
        return jsonify(saida='Reabra a página do terminal para iniciar a sessão.'), 403
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict) or not isinstance(dados.get('cmd'), str):
        return jsonify(saida='Envie um comando de texto.'), 400
    chave = session['token']
    with LOCK:
        estado = ESTADOS.setdefault(chave, {'texto': '', 'ultimo': 0, 'ocupado': False})
        ESTADOS.move_to_end(chave)
        for old, value in list(ESTADOS.items()):
            if not value['ocupado'] and time.monotonic() - value['ultimo'] > 1800:
                del ESTADOS[old]
        if chave not in ESTADOS:
            ESTADOS[chave] = estado
        if len(ESTADOS) > 128:
            ESTADOS.pop(chave, None)
            return jsonify(saida='Turma no limite de sessões. Tente novamente mais tarde.'), 503
        agora = time.monotonic()
        if estado['ocupado'] or agora - estado['ultimo'] < .3:
            return jsonify(saida='Aguarde antes de enviar outro comando.'), 429
        estado['ultimo'] = agora
        estado['ocupado'] = True
    if not VAGAS.acquire(blocking=False):
        with LOCK:
            estado['ocupado'] = False
        return jsonify(saida='Terminal ocupado. Tente novamente em instantes.'), 429
    try:
        linha = dados['cmd']
        log_term.info('%s | %r', request.remote_addr, linha[:4096])
        saida = executar(linha, estado)
        return jsonify(saida=saida, cwd=estado.get('cwd', r'C:\Users\aluno'), etapas=estado.get('etapas', []), ip=request.remote_addr)
    except ValueError as e:
        return jsonify(saida=str(e)), 400
    finally:
        with LOCK:
            estado['ocupado'] = False
        VAGAS.release()

if __name__ == '__main__':
    pasta = os.path.join(os.path.dirname(__file__), 'logs')
    os.makedirs(pasta, exist_ok=True)
    configure_log(log_term, os.path.join(pasta, 'terminal.log'))
    print('Código da aula (terminal):', security.code)
    app.run(host=os.environ.get('LAB_BIND_HOST', '0.0.0.0'), port=PORTA, debug=False)
