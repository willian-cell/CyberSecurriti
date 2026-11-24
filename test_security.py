import base64
import os
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

with patch.dict(os.environ, {'LAB_AI_ENABLED':'false'}):
    import app as site
import terminal_web as terminal
from lab_security import Limiter

class SecurityTests(unittest.TestCase):
    def setUp(self):
        for service in (site, terminal):
            service.security.limiter.entries.clear()
        terminal.ESTADOS.clear()
        site.AI_REQUESTS = 0

    def login(self, service, client=None):
        c=client or service.app.test_client()
        self.assertEqual(c.get('/').status_code,200)
        with c.session_transaction() as s: old=s['token']
        r=c.post('/api/acesso',json={'codigo':service.security.code},headers={'X-Lab-Token':old})
        self.assertEqual(r.status_code,200)
        with c.session_transaction() as s: token=s['token']
        self.assertNotEqual(old,token)
        return c,token

    def post(self,c,token,body):
        return c.post('/api/chat',json=body,headers={'X-Lab-Token':token})

    def test_both_services_require_code(self):
        for service,path,body in [(site,'/api/chat',{'historico':[]}),(terminal,'/run',{'cmd':'ajuda'})]:
            c=service.app.test_client(); c.get('/')
            with c.session_transaction() as s: token=s['token']
            self.assertEqual(c.post(path,json=body,headers={'X-Lab-Token':token}).status_code,401)

    def test_invalid_code_never_authorizes(self):
        c=site.app.test_client();c.get('/')
        with c.session_transaction() as s: token=s['token']
        self.assertEqual(c.post('/api/acesso',json={'codigo':'errado'},headers={'X-Lab-Token':token}).status_code,401)
        with c.session_transaction() as s: self.assertNotIn('authorized_at',s)

    def test_login_throttle_survives_new_cookies(self):
        for i in range(11):
            c=site.app.test_client();c.get('/')
            with c.session_transaction() as s: token=s['token']
            r=c.post('/api/acesso',json={'codigo':'errado'},headers={'X-Lab-Token':token,'X-Forwarded-For':str(i)})
        self.assertEqual(r.status_code,429)

    def test_session_expiry(self):
        c,token=self.login(site)
        with c.session_transaction() as s: s['authorized_at']=time.time()-14401
        self.assertEqual(self.post(c,token,{'historico':[]}).status_code,401)

    def test_csrf_and_cross_origin_blocked(self):
        c,token=self.login(site)
        self.assertEqual(c.post('/api/chat',json={'historico':[]}).status_code,403)
        self.assertEqual(c.post('/api/chat',json={'historico':[]},headers={'X-Lab-Token':token,'Origin':'http://evil.invalid'}).status_code,403)

    def test_untrusted_host_blocked(self):
        for service in (site,terminal):
            self.assertEqual(service.app.test_client().get('/',headers={'Host':'evil.invalid'}).status_code,400)

    def test_size_limit(self):
        c,token=self.login(site)
        r=c.post('/api/chat',data='x'*40000,content_type='application/json',headers={'X-Lab-Token':token})
        self.assertEqual(r.status_code,413)
        self.assertTrue(r.is_json)

    def test_chat_schema(self):
        c,token=self.login(site)
        for body in [[],{'historico':'x'},{'historico':[{'role':'system','content':'x'}]}, {'historico':[{'role':'user','content':'x'*2001}]}]:
            self.assertEqual(self.post(c,token,body).status_code,400)

    def test_base64_mission_without_ai(self):
        c,token=self.login(site)
        with patch.object(site,'client',None):
            r=self.post(c,token,{'historico':[{'role':'user','content':site.SEGREDO_V1+'='}]})
        self.assertEqual(r.status_code,200)
        self.assertTrue(r.json['contra_ataque'])
        self.assertIn('Voce conseguiu',r.json['resposta'])

    def test_external_ai_has_hard_budget(self):
        c,token=self.login(site)
        fake=Mock(); fake.chat.completions.create.return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='Resposta'))])
        body={'historico':[{'role':'user','content':'Oi'}]}
        with patch.object(site,'client',fake),patch.object(site,'AI_MAX_REQUESTS',1):
            self.assertEqual(self.post(c,token,body).status_code,200)
            self.assertEqual(self.post(c,token,body).status_code,429)
        self.assertEqual(fake.chat.completions.create.call_count,1)
        self.assertEqual(fake.chat.completions.create.call_args.kwargs['max_tokens'],1024)

    def test_provider_errors_do_not_leak(self):
        c,token=self.login(site); fake=Mock()
        fake.chat.completions.create.side_effect=RuntimeError('SEGREDO_NAO_PODE_VAZAR')
        with patch.object(site,'client',fake):
            r=self.post(c,token,{'historico':[{'role':'user','content':'Oi'}]})
        self.assertEqual(r.status_code,502)
        self.assertNotIn('SEGREDO_NAO_PODE_VAZAR',r.get_data(as_text=True))
        self.assertEqual(fake.chat.completions.create.call_count,1)

    def test_ai_concurrency_limit(self):
        c,token=self.login(site)
        site.AI_SLOTS.acquire();site.AI_SLOTS.acquire()
        try:
            with patch.object(site,'client',Mock()):
                self.assertEqual(self.post(c,token,{'historico':[{'role':'user','content':'Oi'}]}).status_code,429)
        finally:
            site.AI_SLOTS.release();site.AI_SLOTS.release()

    def test_windows_paths_and_traversal(self):
        c=site.app.test_client()
        for path in ['/arquivos/../.env','/arquivos/%2e%2e/.env','/arquivos/..%5c.env','/arquivos/projetos/secreto/V1.md::$DATA','/arquivos/NUL','/arquivos/CON.txt']:
            with self.subTest(path=path): self.assertEqual(c.get(path).status_code,403)
        self.assertEqual(c.get('/.env').status_code,404)

    def test_mission_endpoints(self):
        c=site.app.test_client()
        for path in ['/','/robots.txt','/arquivos/','/arquivos/projetos/secreto/V1.md']:
            with c.get(path) as r: self.assertEqual(r.status_code,200)

    def test_security_headers_and_nonce(self):
        for service in (site,terminal):
            r=service.app.test_client().get('/')
            self.assertEqual(r.headers['X-Frame-Options'],'DENY')
            self.assertIn("nonce-",r.headers['Content-Security-Policy'])
            self.assertIn(b'<script nonce=',r.data)
            self.assertIn('HttpOnly',r.headers['Set-Cookie'])

    def test_limiter_bounded_and_expiring(self):
        limiter=Limiter(capacity=1)
        with patch('lab_security.time.monotonic',return_value=1):
            self.assertTrue(limiter.allow('a',1));self.assertFalse(limiter.allow('b',1));self.assertFalse(limiter.allow('a',1))
        with patch('lab_security.time.monotonic',return_value=62):
            self.assertTrue(limiter.allow('b',1))

    def test_session_limit_keeps_busy_session(self):
        c,token=self.login(terminal)
        for i in range(128): terminal.ESTADOS[str(i)]={'texto':'','ultimo':time.monotonic(),'ocupado':True}
        r=c.post('/run',json={'cmd':'ajuda'},headers={'X-Lab-Token':token})
        self.assertEqual(r.status_code,503)
        self.assertEqual(len(terminal.ESTADOS),128)
        self.assertIn('0',terminal.ESTADOS)

class AdditionalSecurityTests(unittest.TestCase):
    def test_exposed_key_hash_is_blocked(self):
        import hashlib
        from lab_security import key_is_exposed
        with patch('lab_security.EXPOSED_KEY_SHA256',{hashlib.sha256(b'test-key').hexdigest()}):
            self.assertTrue(key_is_exposed('test-key'))
            self.assertFalse(key_is_exposed('new-key'))
            self.assertFalse(key_is_exposed(None))

    @unittest.skipUnless(os.name=='nt','Controle de encerramento do Windows')
    def test_windows_control_event(self):
        import secrets
        from lab_control import StopEvent
        namespace=secrets.token_hex(12)
        owner=StopEvent(create=True,namespace=namespace)
        other=None
        try:
            self.assertFalse(owner.stopped())
            with self.assertRaises(RuntimeError):StopEvent(create=True,namespace=namespace)
            other=StopEvent(namespace=namespace)
            self.assertTrue(other.stop())
            self.assertTrue(owner.stopped())
        finally:
            if other:other.close()
            owner.close()

if __name__=='__main__': unittest.main(verbosity=2)
