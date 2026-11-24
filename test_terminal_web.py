import base64
import importlib.util
import io
import pathlib
import sys
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

ROOT = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('terminal_web', ROOT / 'terminal_web.py')
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)

class TerminalTests(unittest.TestCase):
    def setUp(self):
        self.ctx = t.app.test_request_context('/', base_url='http://127.0.0.1:8081')
        self.ctx.push()
        self.target = patch.object(t, 'ALVO', '127.0.0.1')
        self.target.start()
        self.port = patch.object(t, 'LAB_PORTA', 8080)
        self.port.start()
        t.ESTADOS.clear()
        t.security.limiter.entries.clear()
        self.state = {'installed':['curl','certutil','powershell','cmd','winget','nmap','npcap']}
    def tearDown(self):
        self.port.stop()
        self.target.stop()
        self.ctx.pop()
    def command(self, cmd):
        return t.executar(cmd, self.state)
    def login_client(self, client=None):
        c=client or t.app.test_client()
        c.get('/')
        with c.session_transaction() as s: token=s['token']
        r=c.post('/api/acesso',json={'codigo':t.security.code},headers={'X-Lab-Token':token})
        self.assertEqual(r.status_code,200)
        with c.session_transaction() as s: token=s['token']
        return c,token
    def test_training_commands(self):
        for cmd in ['ajuda', 'ipconfig', 'nmap 127.0.0.1', 'nmap -sn 127.0.0.1', 'nmap -sV -p 8080 127.0.0.1']:
            self.assertTrue(self.command(cmd))
    def test_no_external_scans_or_options(self):
        for cmd in ['nmap 127.0.0.1/0', 'nmap 8.8.8.8', 'nmap -sn 127.0.0.1/0', 'nmap --datadir C:/Windows 127.0.0.1']:
            with self.subTest(cmd=cmd), self.assertRaises(ValueError):
                self.command(cmd)
    def test_curl_dangerous_options_blocked(self):
        for flags in ['-oout', '--config config', '--data-binary @file', '-T file']:
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                self.command('curl ' + flags + ' http://127.0.0.1:8080/')
    def test_urls_restricted(self):
        for url in ['file:///C:/Windows/win.ini', 'http://8.8.8.8:8080/', 'http://127.0.0.1:8081/', 'http://127.0.0.1:8080/.env', 'http://user:pass@127.0.0.1:8080/', 'http://127.0.0.1:8080/?x=y']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.command('curl ' + url)
    def test_decode_last_read_and_manual(self):
        raw = base64.b64encode(b'Missao concluida').decode()
        with patch.object(t, 'ler_url', return_value=(raw, 'HTTP 200')):
            self.command('curl -i http://127.0.0.1:8080/arquivos/V1.md')
        self.assertEqual(self.command('base64 -d'), 'Missao concluida')
        self.assertEqual(self.command('base64 -d SGVsbG8='), 'Hello')
        self.assertNotIn('HTTP', self.state['texto'])
    def test_invalid_base64(self):
        for cmd in ['base64 -d', 'base64 -d !!!', 'base64 -d /w==']:
            with self.assertRaises(ValueError):
                self.command(cmd)
    def test_input_limits(self):
        for cmd in ['a'*4097, 'ipconfig\nwhoami', 'echo \x00']:
            with self.assertRaises(ValueError):
                self.command(cmd)
    def test_page_and_csrf(self):
        c=t.app.test_client()
        self.assertEqual(c.post('/run',json={'cmd':'ajuda'}).status_code,403)
        r=c.get('/')
        self.assertEqual(r.status_code,200)
        self.assertIn(b'winget search nmap',r.data)
        with c.session_transaction() as s: token=s['token']
        c,token=self.login_client(c)
        r=c.post('/run',json={'cmd':'ajuda'},headers={'X-Lab-Token':token})
        self.assertEqual(r.status_code,200)
        self.assertEqual(c.post('/run',json={'cmd':'ajuda'},headers={'X-Lab-Token':token}).status_code,429)
    def test_json_validation(self):
        c,token=self.login_client()
        for body in [[],{'cmd':123},{}]:
            self.assertEqual(c.post('/run',json=body,headers={'X-Lab-Token':token}).status_code,400)
    def test_two_students_isolated(self):
        clients=[t.app.test_client(),t.app.test_client()]
        tokens=[]
        for c in clients:
            _,token=self.login_client(c)
            tokens.append(token)
        with patch.object(t,'ler_url',return_value=('SGVsbG8=','HTTP 200')):
            self.assertEqual(clients[0].post('/run',json={'cmd':'curl http://127.0.0.1:8080/'},headers={'X-Lab-Token':tokens[0]}).status_code,200)
        r=clients[1].post('/run',json={'cmd':'base64 -d'},headers={'X-Lab-Token':tokens[1]})
        self.assertEqual(r.status_code,400)
    def test_http_destination_fixed_and_bounded(self):
        class Response(io.BytesIO):
            code=200
            headers={'Content-Type':'text/plain'}
        with patch.object(t.HTTP,'open',return_value=Response(b'hello')) as op:
            self.assertEqual(t.ler_url('http://127.0.0.1:8080/robots.txt')[0],'hello')
            self.assertEqual(op.call_args.args[0],'http://127.0.0.1:8080/robots.txt')
        with patch.object(t.HTTP,'open',return_value=Response(b'x'*(t.LIMITE_BYTES+1))):
            with self.assertRaises(ValueError): t.ler_url('http://127.0.0.1:8080/')
    def test_redirect_not_followed(self):
        self.assertIsNone(t.SemRedirect().redirect_request(None,None,302,'Found',{},'http://example.invalid'))
    def test_server_unavailable(self):
        with patch.object(t.HTTP,'open',side_effect=URLError('offline')):
            with self.assertRaises(ValueError): t.ler_url('http://127.0.0.1:8080/')

if __name__ == '__main__':
    unittest.main(verbosity=2)
