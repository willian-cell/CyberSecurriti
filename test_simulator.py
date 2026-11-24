import ast
import base64
from html.parser import HTMLParser
import pathlib
import subprocess
import unittest
from unittest.mock import Mock
from lab_simulator import execute,prepare,HOME
import terminal_web as terminal

TARGET='11.0.65.110'
ENC=base64.b64encode(b'Voce conseguiu, parabens! Nivel 1 concluido.').decode()

class ScenarioTests(unittest.TestCase):
    def setUp(self):
        self.state={}
        self.fetch=Mock(return_value=(ENC,'HTTP 200 OK'))
    def run_cmd(self,line,state=None):
        return execute(line,self.state if state is None else state,TARGET,8080,self.fetch)
    def test_install_then_nmap(self):
        self.assertIn('winget install',self.run_cmd('nmap --version'))
        self.assertIn('Instalado',self.run_cmd('winget install -e --id Insecure.Nmap --source winget'))
        self.assertIn('7.95',self.run_cmd('nmap --version'))
        self.assertIn('Running',self.run_cmd('Get-Service npcap'))
        self.assertIn('http',self.run_cmd('nmap -sV -p 8080 '+TARGET))
    def test_all_mission_steps(self):
        for cmd in ['winget install Insecure.Nmap','ipconfig','nmap '+TARGET,'curl http://'+TARGET+':8080/','curl http://'+TARGET+':8080/arquivos/projetos/secreto/V1.md','base64 -d','logs']:
            self.run_cmd(cmd)
        self.assertEqual(set(self.state['etapas']),{'preparar','reconhecer','varrer','explorar','invadir','decifrar','defender'})
    def test_cmd_download_decode_type(self):
        self.run_cmd('curl -s http://'+TARGET+':8080/arquivos/V1.md -o v1.txt')
        self.run_cmd('certutil -decode v1.txt saida.txt')
        self.assertIn('Voce conseguiu',self.run_cmd('type saida.txt'))
    def test_powershell_from_manual(self):
        self.run_cmd('$t = (curl.exe -s http://'+TARGET+':8080/arquivos/V1.md).Trim()')
        self.assertIn('Voce conseguiu',self.run_cmd('[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($t))'))
    def test_fake_installer_download_never_fetches(self):
        self.run_cmd('curl -L https://nmap.org/dist/nmap-7.95-setup.exe -o nmap-setup.exe')
        self.assertIn('Instalado',self.run_cmd('.\\nmap-setup.exe'))
        self.fetch.assert_not_called()
    def test_pipeline_and_redirection(self):
        self.run_cmd('echo SGVsbG8= > entrada.txt')
        self.assertEqual(self.run_cmd('cat entrada.txt | base64 -d'),'Hello')
        self.assertIn('Hello',self.run_cmd('echo Hello && whoami'))
    def test_files_and_dirs_are_session_only(self):
        self.run_cmd('mkdir evidencias');self.run_cmd('cd evidencias');self.run_cmd('echo privado > prova.txt')
        self.assertEqual(self.run_cmd('cat prova.txt'),'privado')
        other={}
        with self.assertRaises(ValueError):self.run_cmd('cat prova.txt',other)
        self.assertEqual(self.state['cwd'],HOME+'\\evidencias')
    def test_real_files_cannot_be_read(self):
        for name in ['C:\\Windows\\win.ini','..\\.env','C:\\Users\\Willian\\Documents\\kkkkkkkkk\\.env']:
            with self.assertRaises(ValueError):self.run_cmd('type '+name)
        self.fetch.assert_not_called()
    def test_unknown_command_is_native_error(self):
        result=self.run_cmd('alguma-ferramenta-nao-implementada')
        self.assertIn('não é reconhecido',result)
        self.fetch.assert_not_called()
    def test_no_real_shell_primitives_in_engine(self):
        tree=ast.parse(pathlib.Path('lab_simulator.py').read_text(encoding='utf-8'))
        imports=[n for n in ast.walk(tree) if isinstance(n,(ast.Import,ast.ImportFrom))]
        self.assertFalse(any(any(x in ast.unparse(n) for x in ['subprocess','socket','urllib.request','ctypes']) for n in imports))
        for n in ast.walk(tree):
            if isinstance(n,ast.Call):self.assertNotIn(ast.unparse(n.func),['eval','exec','open','os.system','os.popen'])
    def test_no_external_target(self):
        self.run_cmd('winget install Insecure.Nmap')
        for cmd in ['nmap 8.8.8.8','nmap -sn 0.0.0.0/0','ping 8.8.8.8','curl http://example.invalid/']:
            with self.assertRaises(ValueError):self.run_cmd(cmd)
        self.fetch.assert_not_called()
    def test_virtual_firewall_changes_scan(self):
        self.run_cmd('winget install Insecure.Nmap');self.run_cmd('firewall block 8080')
        self.assertIn('filtered',self.run_cmd('nmap -p 8080 '+TARGET))
        self.assertIn('Connection refused',self.run_cmd('curl http://'+TARGET+':8080/'))
        self.fetch.assert_not_called()
        self.run_cmd('firewall allow 8080');self.assertIn('open',self.run_cmd('nmap -p 8080 '+TARGET))
    def test_quota(self):
        for i in range(63):self.run_cmd(f'echo x > f{i}.txt')
        with self.assertRaises(ValueError):self.run_cmd('echo x > extra.txt')
    def test_shared_drive(self):
        self.run_cmd('net use Z: \\\\'+TARGET+'\\publico')
        self.assertIn('Voce conseguiu',base64.b64decode(self.run_cmd('type Z:\\projetos\\secreto\\V1.md')).decode())
    def test_toolkit(self):
        for tool in ['code','wireshark','python','git','gobuster','nikto','sqlmap','hydra']:
            self.assertIn('Instalado',self.run_cmd('winget install '+tool))
            self.assertNotIn('não é reconhecido',self.run_cmd(tool+' --version'))
    def test_powershell_port_and_hash(self):
        self.assertIn('TcpTestSucceeded : True',self.run_cmd('Test-NetConnection '+TARGET+' -Port 8080'))
        self.run_cmd('echo teste > nota.txt')
        self.assertIn('SHA256',self.run_cmd('Get-FileHash nota.txt'))

    def test_reset_is_local(self):
        self.run_cmd('winget install Insecure.Nmap');self.run_cmd('resetar')
        self.assertNotIn('nmap',self.state['installed']);self.assertEqual(self.state['etapas'],[])
    def test_no_simulation_messages_for_student(self):
        text=self.run_cmd('ajuda')+self.run_cmd('ipconfig')+self.run_cmd('winget install nmap')+self.run_cmd('nmap '+TARGET)
        self.assertNotRegex(text.lower(),r'simulad|simulaç|fictíci|virtual')

class HttpMissionTests(unittest.TestCase):
    def test_real_http_read_is_fixed_and_mission_completes(self):
        import threading
        import app as site
        from unittest.mock import patch
        from werkzeug.serving import make_server, WSGIRequestHandler
        class QuietHandler(WSGIRequestHandler):
            def log_request(self,*args,**kwargs): pass
        server=make_server('127.0.0.1',0,site.app,request_handler=QuietHandler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with patch.object(terminal,'LAB_PORTA',server.server_port),patch.object(terminal,'ALVO',TARGET):
                state={}
                def cmd(value):return execute(value,state,TARGET,server.server_port,terminal.ler_url)
                root='http://'+TARGET+':'+str(server.server_port)
                self.assertIn('/robots.txt',cmd('curl '+root+'/'))
                self.assertIn('/arquivos/',cmd('curl '+root+'/robots.txt'))
                self.assertIn('projetos',cmd('curl '+root+'/arquivos/'))
                cmd('curl '+root+'/arquivos/projetos/secreto/V1.md -o v1.txt')
                cmd('certutil -decode v1.txt saida.txt')
                self.assertIn('Voce conseguiu',cmd('type saida.txt'))
        finally:
            server.shutdown();thread.join(timeout=3);server.server_close()

class ScriptsParser(HTMLParser):
    def __init__(self):super().__init__();self.inside=False;self.scripts=[]
    def handle_starttag(self,tag,attrs):
        if tag=='script':self.inside=True;self.scripts.append('')
    def handle_endtag(self,tag):
        if tag=='script':self.inside=False
    def handle_data(self,data):
        if self.inside:self.scripts[-1]+=data

class FrontendTests(unittest.TestCase):
    def test_scripts_parse_and_student_text(self):
        import app as site
        for service in [terminal,site]:
            c=service.app.test_client();r=c.get('/')
            parser=ScriptsParser();parser.feed(r.get_data(as_text=True))
            for script in parser.scripts:
                result=subprocess.run(['node','--check'],input=script,text=True,capture_output=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stderr)
            self.assertNotRegex(r.get_data(as_text=True).lower(),r'simulad|simulaç|fictíci|virtual')
        result=subprocess.run(['node','--check','static/contra_ataque.js'],capture_output=True,text=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)

if __name__=='__main__':unittest.main(verbosity=2)
