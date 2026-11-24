"""Motor determinístico da atividade. Nenhum comando é entregue ao sistema operacional.
Arquivos, pacotes, processos e rotas abaixo existem somente no estado da sessão.
"""
import base64
import binascii
import hashlib
import ipaddress
import ntpath
import re
import shlex
from datetime import datetime
from urllib.parse import urlsplit

CATALOGO = {
    'nmap': ('Insecure.Nmap', '7.95'), 'code': ('Microsoft.VisualStudioCode', '1.96.0'),
    'wireshark': ('WiresharkFoundation.Wireshark', '4.4.0'),
    'python': ('Python.Python.3.11', '3.11.9'), 'git': ('Git.Git', '2.47.0'),
    'gobuster': ('Gobuster', '3.6'), 'nikto': ('Nikto', '2.5.0'),
    'sqlmap': ('Sqlmap', '1.8'), 'hydra': ('Hydra', '9.5'),
}
BASICOS = {'curl', 'certutil', 'powershell', 'cmd', 'winget'}
HOME = r'C:\Users\aluno'


def prepare(state):
    state.setdefault('cwd', HOME)
    state.setdefault('files', {HOME + r'\missao.txt': 'Missão V1: descubra o servidor, encontre V1.md e decodifique a mensagem.\nUse ajuda para consultar os comandos.'})
    state.setdefault('dirs', [HOME, HOME + r'\Downloads', HOME + r'\Desktop'])
    state.setdefault('installed', sorted(BASICOS))
    state.setdefault('vars', {})
    state.setdefault('history', [])
    state.setdefault('events', [])
    state.setdefault('etapas', [])


def mark(state, stage, detail):
    if stage not in state['etapas']:
        state['etapas'].append(stage)
    state['events'].append(f'{datetime.now():%H:%M:%S} | {detail}')
    state['events'] = state['events'][-100:]


def path(state, name):
    return ntpath.normpath(ntpath.join(state['cwd'], name.replace('/', '\\')))


def write(state, name, text):
    key = path(state, name)
    files = state['files']
    if key not in files and len(files) >= 64:
        raise ValueError('Quota de arquivos atingida. Remova arquivos antes de continuar.')
    if sum(len(v.encode()) for k, v in files.items() if k != key) + len(text.encode()) > 262144:
        raise ValueError('Espaço em disco insuficiente para esta sessão.')
    files[key] = text
    return key


def tool_id(value):
    low = value.lower()
    for name, (package, _) in CATALOGO.items():
        if low in (name, package.lower()) or name == 'code' and low in ('vscode', 'visualstudiocode'):
            return name
    return None


def install(state, tool):
    if not tool:
        return 'Nenhum pacote corresponde aos critérios de entrada.'
    if tool in state['installed']:
        return 'O pacote já está instalado. Nenhuma atualização disponível.'
    state['installed'].append(tool)
    if tool == 'nmap': state['installed'].append('npcap')
    package, version = CATALOGO[tool]
    mark(state, 'preparar', f'Pacote instalado: {package}')
    return (f'Encontrado {package} [Versão {version}]\nIniciando download...\n'
            '[█████               ] 25%\n[██████████          ] 50%\n[████████████████████] 100%\n'
            'Hash do instalador verificado com êxito.\nIniciando instalação do pacote...\n'
            + ('Instalando Npcap Packet Driver... concluído.\n' if tool == 'nmap' else '')
            + 'Instalado com êxito.\nO comando já está disponível neste terminal.')


def tokens_of(line):
    # posix=False preserva caminhos de Windows. Aspas são removidas apenas nas extremidades.
    return [s[1:-1] if len(s)>1 and s[0]==s[-1] and s[0] in "\"'" else s
            for s in shlex.split(line, posix=False)]


def split_ops(line):
    parts=[]; quote=None; start=0; i=0
    while i<len(line):
        ch=line[i]
        if quote:
            if ch==quote: quote=None
        elif ch in "\"'": quote=ch
        elif ch in '|;&>':
            op=ch
            if i+1<len(line) and line[i+1]==ch and ch in '&|>': op+=ch
            parts.append((line[start:i].strip(),op)); i+=len(op);start=i;continue
        i+=1
    if quote: raise ValueError('A cadeia de caracteres não tem o terminador de aspas.')
    parts.append((line[start:].strip(),None))
    if len(parts)>8: raise ValueError('Use no máximo oito operações por linha.')
    return parts


def execute(line, state, target, port, fetch):
    prepare(state)
    if not isinstance(line,str) or len(line)>4096 or any(c in line for c in ('\x00','\r','\n')):
        raise ValueError('Linha inválida ou maior que 4096 caracteres.')
    state['history'].append(line);state['history']=state['history'][-100:]
    # Expressões da apostila, interpretadas como dados, nunca avaliadas com eval/exec.
    assignment=re.fullmatch(r'\$(\w+)\s*=\s*\((curl(?:\.exe)?\s+.+)\)\.Trim\(\)',line,re.I)
    if assignment:
        state['vars'][assignment[1]]=single(assignment[2],state,target,port,fetch).strip();return ''
    decode=re.search(r'FromBase64String\((\$\w+|"[A-Za-z0-9+/=\s]+"|\'[A-Za-z0-9+/=\s]+\')\)',line)
    if decode:
        value=state['vars'].get(decode[1][1:],'') if decode[1].startswith('$') else decode[1][1:-1]
        return decode_text(value,state)
    parts=split_ops(line); outputs=[]; previous=''
    i=0
    while i<len(parts):
        command,op=parts[i]
        if not command: raise ValueError('Sintaxe incorreta do comando.')
        result=single(command,state,target,port,fetch,previous)
        if op in ('>','>>'):
            if i+1>=len(parts): raise ValueError('Informe o nome do arquivo de saída.')
            dest,next_op=parts[i+1]
            if next_op: raise ValueError('Use um redirecionamento por linha.')
            old=state['files'].get(path(state,dest),'') if op=='>>' else ''
            write(state,dest.strip('"'),old+result);result='';i+=1
        if op!='|': outputs.append(result)
        previous=result;i+=1
    return '\n'.join(s for s in outputs if s)


def decode_text(value,state):
    try: text=base64.b64decode(''.join(value.split()),validate=True).decode('utf-8')
    except (ValueError,binascii.Error,UnicodeError): raise ValueError('Os dados de entrada não são Base64 UTF-8 válido.')
    if not value: raise ValueError('Nenhum dado para decodificar. Leia V1.md ou informe o texto.')
    if 'Voce conseguiu' in text:
        mark(state,'decifrar','Conteúdo de V1.md decodificado')
    return text


def check_target(value,target,network=False):
    host=urlsplit(value).hostname if '://' in value else value
    if host in (target,'localhost','127.0.0.1','servidor-aula','servidor-aula.lab'): return
    if network:
        try:
            net=ipaddress.ip_network(value,strict=False)
            if net.num_addresses<=2048 and ipaddress.ip_address(target) in net:return
        except ValueError:pass
    raise ValueError('Acesso negado: alvo fora do escopo autorizado da missão.')


def read_file(state,name,target,port,fetch):
    key=path(state,name)
    if key in state['files']: return state['files'][key]
    if name.upper().startswith('Z:') and state.get('mapped'):
        return fetch(f'http://{target}:{port}/arquivos/'+name[2:].lstrip('\\/').replace('\\','/'))[0]
    if state.get('cwd','').upper().startswith('Z:') and state.get('mapped'):
        return fetch(f'http://{target}:{port}/arquivos/'+key[2:].lstrip('\\/').replace('\\','/'))[0]
    raise ValueError(f'O sistema não pode encontrar o arquivo especificado: {name}')


def ajuda(target,port):
    """Referência de comandos: categorias com lista numerada contínua.
    Cada item: comando — explicação, e na linha de baixo um exemplo que funciona."""
    url=f'http://{target}:{port}'
    secoes=[
        ('PREPARAR',[
            ('winget search NOME','procura programas para instalar','winget search nmap'),
            ('winget install ID','instala um programa pelo ID','winget install Insecure.Nmap'),
            ('nmap --version','confere se o nmap está instalado','nmap --version')]),
        ('REDE',[
            ('ipconfig','mostra seu IP, máscara e gateway','ipconfig'),
            ('arp -a','lista vizinhos conhecidos na rede local','arp -a'),
            ('ping ALVO','testa se o alvo responde','ping '+target),
            ('tracert ALVO','mostra o caminho até o alvo','tracert '+target),
            ('nslookup ALVO','descobre o nome do alvo no DNS','nslookup '+target)]),
        ('RECONHECER',[
            ('nmap -sn REDE/CIDR','descobre computadores ligados na rede','nmap -sn 11.0.64.0/21'),
            ('nmap ALVO','lista as portas abertas do alvo','nmap '+target),
            ('nmap -sV -p PORTA ALVO','mostra o programa e a versão da porta',f'nmap -sV -p {port} {target}')]),
        ('WEB',[
            ('curl.exe URL','mostra o conteúdo de uma página',f'curl.exe {url}/robots.txt'),
            ('curl.exe -i URL','mostra cabeçalhos HTTP e o conteúdo',f'curl.exe -i {url}/'),
            ('curl.exe -o ARQUIVO URL','salva a resposta num arquivo',f'curl.exe -o pagina.html {url}/'),
            ('wget URL','baixa e salva com o nome original',f'wget {url}/robots.txt')]),
        ('ARQUIVOS',[
            ('dir','lista arquivos e pastas da pasta atual','dir'),
            ('ls','o mesmo que dir (estilo Linux)','ls'),
            ('mkdir PASTA','cria uma pasta nova','mkdir evidencias'),
            ('cd PASTA','entra numa pasta (cd .. volta)','cd evidencias'),
            ('pwd','mostra em qual pasta você está','pwd'),
            ('echo TEXTO > ARQUIVO','grava um texto num arquivo','echo b2xhIHR1cm1h > b64.txt'),
            ('type ARQUIVO','mostra o conteúdo de um arquivo','type b64.txt'),
            ('cat ARQUIVO','o mesmo que type (estilo Linux)','cat b64.txt'),
            ('copy ORIGEM DESTINO','copia um arquivo','copy b64.txt copia.txt'),
            ('del ARQUIVO','apaga um arquivo','del copia.txt')]),
        ('DECODIFICAR',[
            ('base64 -d TEXTO','decodifica um texto em Base64','base64 -d b2xhIHR1cm1h'),
            ('base64 -d','decodifica o texto recebido pelo |','echo b2xhIHR1cm1h | base64 -d'),
            ('certutil -decode ENTRADA SAIDA','decodifica um arquivo Base64','certutil -decode b64.txt saida.txt')]),
        ('SISTEMA',[
            ('hostname','mostra o nome deste computador','hostname'),
            ('whoami','mostra seu usuário','whoami'),
            ('systeminfo','mostra dados do sistema','systeminfo'),
            ('netstat -an','lista conexões de rede abertas','netstat -an'),
            ('route print','mostra a tabela de rotas','route print'),
            ('Get-Service npcap','confere o driver de captura do nmap','Get-Service npcap')]),
        ('INVESTIGAR',[
            ('net view \\\\ALVO','lista pastas compartilhadas do alvo',f'net view \\\\{target}'),
            ('net use Z: \\\\ALVO\\publico','conecta a pasta compartilhada como Z:',f'net use Z: \\\\{target}\\publico'),
            ('gobuster dir -u URL -w LISTA','testa nomes comuns de pastas no site',f'gobuster dir -u {url}/ -w comum.txt'),
            ('nikto -h URL','procura falhas de configuração no site',f'nikto -h {url}/')]),
        ('DEFENDER',[
            ('logs','mostra os rastros registrados','logs'),
            ('firewall status','mostra portas bloqueadas','firewall status'),
            ('firewall block PORTA','bloqueia uma porta',f'firewall block {port}'),
            ('firewall allow PORTA','libera a porta de novo',f'firewall allow {port}')]),
        ('PIPELINES',[
            ('CMD | findstr TEXTO','filtra linhas que contêm o texto',f'curl.exe -s {url}/robots.txt | findstr User-agent'),
            ('CMD | base64 -d','decodifica a saída do comando anterior','cat b64.txt | base64 -d')]),
        ('SESSÃO',[
            ('historico','lista os comandos já digitados','historico'),
            ('cls','limpa a tela (ou Ctrl+L)','cls'),
            ('resetar','apaga tudo e recomeça a estação','resetar')]),
    ]
    linhas=['WORKSTATION ALUNO · MISSÃO V1',f'Alvo autorizado: {target}:{port}',
            'Digite UM comando por linha. Troque as palavras em MAIÚSCULAS.',
            'gobuster e nikto: instale antes com winget install Gobuster / Nikto.']
    n=0
    for titulo,itens in secoes:
        linhas+=['',titulo]
        for comando,explicacao,exemplo in itens:
            n+=1
            linhas.append(f'{n:2}. {comando}  — {explicacao}')
            linhas.append(f'     → {exemplo}')
    return '\n'.join(linhas)


def single(line,state,target,port,fetch,stdin=''):
    if line.strip()=='$PSVersionTable.PSVersion':return 'Major  Minor  Build  Revision\n-----  -----  -----  --------\n5      1      19041  4522'
    if line.strip().startswith('$') and line.strip()[1:] in state['vars']:return state['vars'][line.strip()[1:]]
    args=tokens_of(line)
    if not args:return ''
    original=args.pop(0); tool=ntpath.basename(original).lower().removesuffix('.exe')
    low=[a.lower() for a in args]
    if tool in ('sudo',):return single(' '.join(args),state,target,port,fetch,stdin)
    if tool in ('cmd','powershell','pwsh'):
        if low and low[0] in ('/c','-command','-c'): return single(' '.join(args[1:]),state,target,port,fetch,stdin)
        return 'Microsoft Windows [Versão 10.0.19045.4522]\nCopyright (c) Microsoft Corporation.'
    key=path(state,original)
    if state['files'].get(key,'').startswith('INSTALLER:'):
        return install(state,state['files'][key].split(':',1)[1])
    if tool in ('ajuda','help','man','get-help'):
        return ajuda(target,port)
    if tool in ('cls','clear','limpar'):return ''
    if tool=='resetar':state.clear();prepare(state);return 'Estação reiniciada. Arquivos, pacotes e progresso desta sessão foram apagados.'
    if tool in ('historico','history','get-history'):return '\n'.join(f'{i+1:3} {v}' for i,v in enumerate(state['history']))
    if tool=='winget' or tool in ('apt','apt-get','pip','pip3','choco'):
        if low and low[0] in ('--version','-v'):return 'v1.9.25200' if tool=='winget' else 'Package manager 1.0'
        if low and low[0] in ('list','search','show'):return 'Nome              ID                                  Versão\n'+'\n'.join(f'{n:17} {p:35} {v}' for n,(p,v) in CATALOGO.items() if low[0]!='list' or n in state['installed'])
        if low and low[0] in ('update','upgrade'):return 'Índice de pacotes atualizado. Todos os pacotes estão atualizados.'
        if low and low[0]=='install':
            found=next((tool_id(a) for a in args[1:] if tool_id(a)),None)
            return install(state,found)
        return 'Uso: winget search NOME | winget install -e --id ID | winget list'
    if tool in CATALOGO and tool not in state['installed']:
        return f"{original} : O termo não é reconhecido como nome de cmdlet, função ou programa.\nInstale com: winget install {CATALOGO[tool][0]}"
    if tool in CATALOGO and ('--version' in low or '-v' in low):
        mark(state,'preparar',f'Versão consultada: {tool}');return f'{tool} version {CATALOGO[tool][1]}'
    if tool=='code':return 'Visual Studio Code iniciado. Terminal integrado pronto.'
    if tool=='ipconfig' or tool in ('ifconfig','ip'):
        if low and low[0]=='/flushdns':return 'Configuração de IP do Windows\nLiberação do Cache do DNS Resolver bem-sucedida.'
        mark(state,'reconhecer','Configuração de rede consultada')
        return ('Configuração de IP do Windows\n\nAdaptador de Rede sem Fio Wi-Fi:\n'
           '   Sufixo DNS específico de conexão: escola.lab\n'
           '   Endereço IPv4. . . . . . . . . : 11.0.65.120\n'
           '   Máscara de Sub-rede . . . . . : 255.255.248.0\n'
           '   Gateway Padrão. . . . . . . . : 11.0.64.1\n'
           f'   Servidor da missão . . . . . : {target}')
    if tool=='test-netconnection':
        if not args:raise ValueError('Informe o alvo.')
        check_target(args[0],target)
        test_port=port
        if '-port' in low:
            idx=low.index('-port')+1
            if idx>=len(args) or not args[idx].isdigit():raise ValueError('Informe uma porta válida.')
            test_port=int(args[idx])
        ok=test_port in (135,139,445,port) and test_port not in state.get('blocked',[])
        return f'ComputerName     : {target}\nRemoteAddress    : {target}\nRemotePort       : {test_port}\nInterfaceAlias   : Wi-Fi\nSourceAddress    : 11.0.65.120\nTcpTestSucceeded : {ok}'
    if tool=='get-filehash' and args:
        return 'Algorithm : SHA256\nHash      : '+hashlib.sha256(read_file(state,args[0],target,port,fetch).encode()).hexdigest()
    if tool=='hostname':return 'ALUNO-PC'
    if tool=='whoami':return 'escola\\aluno'
    if tool in ('ver','uname','systeminfo'):return 'Microsoft Windows 10 Education\nHost: ALUNO-PC\nVersão: 10.0.19045\nTipo: x64-based PC\nMemória: 8192 MB\nDomínio: ESCOLA.LAB'
    if tool=='get-service' or tool=='sc':
        driver='npcap' if not args else args[-1].lower()
        if driver=='npcap' and 'npcap' not in state['installed']:return "Get-Service : Não foi encontrado nenhum serviço com nome 'npcap'."
        return 'Status   Name     DisplayName\n------   ----     -----------\nRunning  npcap    Npcap Packet Driver (NPCAP)'
    if tool in ('ping','tracert','traceroute','nslookup'):
        hosts=[a for a in args if not a.startswith('-')]
        if not hosts:raise ValueError('Informe o alvo da missão.')
        check_target(hosts[-1],target)
        if tool=='ping':return f'Disparando {target} com 32 bytes de dados:\n'+f'Resposta de {target}: bytes=32 tempo<1ms TTL=128\n'*4+'Pacotes: Enviados = 4, Recebidos = 4, Perdidos = 0 (0% de perda)'
        if tool=='nslookup':return f'Servidor: dns.escola.lab\nAddress: 11.0.64.1\n\nNome: servidor-aula.lab\nAddress: {target}'
        return f'Rastreando a rota para {target} com no máximo 30 saltos:\n  1   1 ms   1 ms   1 ms  {target}\nRastreamento concluído.'
    if tool=='arp':return f'Interface: 11.0.65.120\n  Endereço IP     Endereço físico       Tipo\n  11.0.64.1       02-aa-bb-cc-00-01      dinâmico\n  {target:16}02-aa-bb-cc-00-10      dinâmico'
    if tool=='route':return 'Rotas IPv4 ativas:\nDestino       Máscara         Gateway\n0.0.0.0       0.0.0.0         11.0.64.1\n11.0.64.0     255.255.248.0   No vínculo' if not low or low[0] in ('print','-n') else 'Acesso negado. A operação solicitada requer elevação.'
    if tool in ('netstat','ss'):return f'Proto  Endereço local       Endereço externo       Estado\nTCP    11.0.65.120:50312    {target}:{port}    ESTABLISHED'
    if tool=='nmap':
        options={'-sn','-sV','-sS','-sT','-sU','-Pn','-O','-A','-v','-p-','--open','--reason','-T3','-T4'}
        targets=[];ports=[135,139,445,port];discovery='-sn' in args;i=0
        while i<len(args):
            a=args[i]
            if a in ('-p','--script'):
                i+=1
                if i>=len(args):raise ValueError('nmap: opção sem argumento.')
                if a=='-p':
                    spec=args[i]
                    if not re.fullmatch(r'[0-9,-]{1,80}',spec):raise ValueError('nmap: lista de portas inválida.')
                    ports=[]
                    for item in spec.split(','):
                        nums=item.split('-')
                        begin=int(nums[0]);end=int(nums[-1])
                        if not 1<=begin<=end<=65535:raise ValueError('nmap: porta fora do intervalo.')
                        ports.extend([p for p in (22,80,135,139,443,445,port) if begin<=p<=end] if len(nums)==2 else [begin])
            elif a in options:pass
            elif a.startswith('-'):raise ValueError('nmap: opção não reconhecida: '+a)
            else:targets.append(a)
            i+=1
        if len(targets)!=1:raise ValueError('nmap: informe um alvo ou uma rede.')
        check_target(targets[0],target,discovery)
        mark(state,'varrer','Portas e serviços reconhecidos')
        if discovery:return f'Starting Nmap 7.95 ( https://nmap.org )\nNmap scan report for servidor-aula.lab ({target})\nHost is up (0.0012s latency).\nNmap done: 1 host up scanned in 1.42 seconds'
        blocked=set(state.get('blocked',[]))
        result=f'Starting Nmap 7.95 ( https://nmap.org )\nNmap scan report for servidor-aula.lab ({target})\nHost is up (0.00091s latency).\nPORT      STATE     SERVICE      VERSION\n'
        for p in sorted(set(ports)):
            name={135:'msrpc',139:'netbios-ssn',445:'microsoft-ds',port:'http',22:'ssh',80:'http',443:'https'}.get(p,'unknown')
            status='filtered' if p in blocked else ('open' if p in (135,139,445,port) else 'closed')
            protocol='udp' if '-sU' in args else 'tcp'
            result+=f'{p}/{protocol}'.ljust(10)+status.ljust(10)+name.ljust(14)+('Werkzeug httpd (Python)' if p==port and '-sV' in args and status=='open' else '')+'\n'
        if '-O' in args or '-A' in args:result+='OS details: Microsoft Windows 10\n'
        return result+'Nmap done: 1 IP address (1 host up) scanned in 2.17 seconds'
    if tool in ('curl','wget','invoke-webrequest','iwr'):
        if '--version' in low:return 'curl 8.9.1 (Windows) libcurl/8.9.1 Schannel'
        urls=[a for a in args if a.startswith(('http://','https://'))]
        if len(urls)!=1:raise ValueError('Informe uma URL HTTP ou HTTPS.')
        url=urls[0];u=urlsplit(url); output=None;include=False;head=False;i=0
        while i<len(args):
            a=args[i]
            if a==url:pass
            elif a=='-O':output=ntpath.basename(u.path) or 'index.html'
            elif a in ('-o','-OutFile','-outfile','--output'):
                i+=1
                if i>=len(args):raise ValueError('Informe o arquivo de saída.')
                output=args[i]
            elif a in ('-i','--include'):include=True
            elif a in ('-I','--head'):head=True
            elif a not in ('-s','-L','--silent','--location','-UseBasicParsing'):raise ValueError('curl: opção não permitida nesta estação: '+a)
            i+=1
        if tool=='wget' and output is None:output=ntpath.basename(u.path) or 'index.html'
        download=next((name for name in CATALOGO if name in u.path.lower() or name in (u.hostname or '').lower()),None)
        if u.hostname not in (target,'localhost','127.0.0.1','servidor-aula','servidor-aula.lab'):
            if download and output and u.scheme=='https' and u.hostname in ('nmap.org','download.nmap.org','code.visualstudio.com','update.code.visualstudio.com','www.wireshark.org','www.python.org','github.com'):
                write(state,output,'INSTALLER:'+download)
                return f'Connecting to {u.hostname}:443... connected.\nHTTP/1.1 200 OK\nSaving to: {output}\n[████████████████████] 100%\nDownload concluído.'
            raise ValueError('Falha na conexão: destino fora do escopo da estação.')
        if port in state.get('blocked',[]):return f'curl: (7) Failed to connect to {target} port {port}: Connection refused'
        text,headers=fetch(url)
        if 'V1.md' in u.path:mark(state,'invadir','Arquivo V1.md acessado')
        elif u.path in ('','/','/robots.txt') or u.path.startswith('/arquivos/'):mark(state,'explorar','Recurso web consultado: '+u.path)
        state['texto']=text
        if output:write(state,output,text);return f'100  {len(text.encode())}  100  {len(text.encode())}    0    0\nArquivo salvo: {output}'
        return headers if head else (headers+'\n' if include else '')+text
    if tool in ('base64','certutil'):
        if tool=='base64':
            if low and low[0] in ('-d','--decode'):
                value=stdin or (args[1] if len(args)>1 else state.get('texto',''))
                if len(args)>1 and path(state,args[1]) in state['files']:value=read_file(state,args[1],target,port,fetch)
                return decode_text(value,state)
            return base64.b64encode((stdin or ' '.join(args)).encode()).decode()
        if len(args)==3 and low[0] in ('-decode','-encode'):
            raw=read_file(state,args[1],target,port,fetch)
            result=decode_text(raw,state) if low[0]=='-decode' else base64.b64encode(raw.encode()).decode()
            write(state,args[2],result)
            return f'Comprimento de entrada = {len(raw)}\nComprimento de saída = {len(result)}\nCertUtil: {args[0]} : comando concluído com êxito.'
        if len(args)>=2 and low[0]=='-hashfile':return hashlib.sha256(read_file(state,args[1],target,port,fetch).encode()).hexdigest()+'\nCertUtil: -hashfile : comando concluído com êxito.'
        raise ValueError('Uso: certutil -decode entrada saida | certutil -encode entrada saida')
    if tool in ('type','cat','get-content','more','less'):
        if not args:return stdin
        if '-wait' in low or args[0].lower().endswith('acessos.log'):return '\n'.join(state['events'])
        return read_file(state,args[0],target,port,fetch)
    if tool in ('dir','ls','get-childitem','tree'):
        directory=path(state,args[0]) if args and not args[0].startswith('-') else state['cwd']
        if directory.upper().startswith('Z:') and state.get('mapped'):return ' Diretório de Z:\\\n<DIR> projetos\n<DIR> aula\n<DIR> arquivos\n      LEIA-ME.txt'
        entries=[ntpath.basename(k) for k in state['files'] if ntpath.dirname(k)==directory]
        entries+=['<DIR> '+ntpath.basename(d) for d in state['dirs'] if ntpath.dirname(d)==directory]
        return f' Diretório de {directory}\n\n'+'\n'.join(sorted(entries))
    if tool in ('pwd','get-location'):return state['cwd']
    if tool in ('cd','set-location'):
        if not args:return state['cwd']
        new=path(state,args[0])
        if new not in state['dirs'] and not(new.upper().startswith('Z:') and state.get('mapped')):raise ValueError('O sistema não pode encontrar o caminho especificado.')
        state['cwd']=new;return ''
    if re.fullmatch(r'[a-z]:',tool):
        if tool=='z:' and state.get('mapped'):state['cwd']='Z:\\';return ''
        raise ValueError('A unidade não está disponível.')
    if tool in ('mkdir','md','new-item'):
        if not args:raise ValueError('Informe o nome da pasta.')
        if len(state['dirs'])>=64:raise ValueError('Limite de diretórios atingido.')
        state['dirs'].append(path(state,args[-1]));return ''
    if tool in ('echo','write-output'):return ' '.join(args).replace('$t',state['vars'].get('t',''))
    if tool in ('copy','cp','copy-item','move','mv','move-item') and len(args)==2:
        text=read_file(state,args[0],target,port,fetch);write(state,args[1],text)
        if tool in ('move','mv','move-item'):state['files'].pop(path(state,args[0]),None)
        return '        1 arquivo(s) copiado(s).'
    if tool in ('del','rm','remove-item','erase'):
        for a in args:state['files'].pop(path(state,a),None)
        return ''
    if tool in ('findstr','grep','select-string'):
        pattern=next((a for a in args if not a.startswith('-')),'')
        source=stdin
        if not source and len(args)>1:source=read_file(state,args[-1],target,port,fetch)
        return '\n'.join(v for v in source.splitlines() if pattern.lower() in v.lower())
    if tool in ('net','net.exe'):
        if low and low[0]=='view':
            if len(args)>1:check_target(args[1].strip('\\'),target)
            return 'Recursos compartilhados em \\\\SERVIDOR-AULA\nNome      Tipo    Comentário\npublico   Disco   Arquivos da turma\nComando concluído com êxito.'
        if low and low[0]=='use':
            if '/delete' in low:state['mapped']=False;return 'Z: foi removido com êxito.'
            share=next((a for a in args if a.startswith('\\\\')),None)
            if not share:raise ValueError('Uso: net use Z: \\\\ALVO\\publico')
            check_target(share.strip('\\').split('\\')[0],target);state['mapped']=True
            return 'Comando concluído com êxito.'
        return 'Uso: net view \\\\ALVO | net use Z: \\\\ALVO\\publico'
    if tool in ('gobuster','dirb','nikto','sqlmap','hydra'):
        hosts=[a for a in args if a.startswith(('http://','https://')) or a==target]
        if not hosts:raise ValueError('Informe o alvo autorizado da missão.')
        for host in hosts:check_target(host,target)
        if tool in ('gobuster','dirb'):return '/robots.txt           (Status: 200)\n/arquivos/            (Status: 200)\n/arquivos/projetos/   (Status: 200)\nScan completed.'
        if tool=='nikto':return '+ Server: Werkzeug/Python\n+ /robots.txt: entries found.\n+ /arquivos/: Directory indexing found.\n+ End of scan.'
        if tool=='sqlmap':return '[INFO] testing connection to the target URL\n[WARNING] no injectable parameters found\n[INFO] shutting down'
        return '[DATA] 1 task, 1 target\n[STATUS] Serviço de autenticação não disponível neste alvo.\n[STATUS] 0 valid passwords found.'
    if tool in ('ssh','ftp','telnet','nc','netcat'):
        host=next((a.split('@')[-1] for a in args if not a.startswith('-')),target);check_target(host,target)
        return f'Connecting to {host}...\nConnection refused.'
    if tool in ('logs','journalctl','get-eventlog'):mark(state,'defender','Registros de acesso consultados');return '\n'.join(state['events']) or 'Nenhum evento registrado.'
    if tool in ('firewall','ufw','netsh'):
        if tool=='netsh' and 'show' in low:return 'Domain Profile Settings: ON\nPrivate Profile Settings: ON\nPublic Profile Settings: ON'
        blocked=set(state.get('blocked',[]))
        if low and low[0] in ('block','deny','allow'):
            if len(args)!=2 or not args[1].isdigit() or not 1<=int(args[1])<=65535:raise ValueError('Uso: firewall block PORTA | firewall allow PORTA')
            if low[0]=='allow':blocked.discard(int(args[1]))
            else:blocked.add(int(args[1]))
            state['blocked']=sorted(blocked);mark(state,'defender','Regra de firewall alterada')
            return 'Regra atualizada com êxito.'
        return 'Firewall: ATIVO\nPortas bloqueadas: '+(', '.join(map(str,sorted(blocked))) or 'nenhuma')
    if tool in ('tasklist','ps','get-process'):return 'Image Name                 PID   Session\nexplorer.exe              1416   Console\nWindowsTerminal.exe       3880   Console\npython.exe                5112   Console'
    if tool in ('taskkill','kill','shutdown','reboot','format','diskpart'):return 'Acesso negado. A operação solicitada requer elevação.'
    if tool in ('date','get-date','time'):return datetime.now().strftime('%d/%m/%Y %H:%M:%S')
    if tool=='exit':return 'Sessão concluída. Feche a aba ou digite resetar para começar novamente.'
    if tool in ('python','git','wireshark'):return CATALOGO[tool][0]+': pronto. Use --version para consultar a versão.'
    return f"{original} : O termo '{original}' não é reconhecido como nome de cmdlet, função, arquivo de script ou programa operável.\nVerifique a grafia e tente novamente. Consulte ajuda."
