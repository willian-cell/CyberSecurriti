"""Controles compartilhados dos dois serviços do laboratório (um processo por serviço)."""
import hmac
import hashlib
import logging
import os
import secrets
import socket
import ipaddress
import re
import threading
import time
from collections import OrderedDict
from logging.handlers import RotatingFileHandler
from flask import jsonify, request, session, g

class Limiter:
    def __init__(self, capacity=1024):
        self.capacity = capacity
        self.entries = OrderedDict()
        self.lock = threading.Lock()

    def allow(self, key, limit, period=60):
        now = time.monotonic()
        with self.lock:
            # A janela não é renovada pelo atacante; entradas expiram mesmo sob carga.
            for old, (_, expires) in list(self.entries.items()):
                if expires <= now:
                    del self.entries[old]
            if key not in self.entries:
                if len(self.entries) >= self.capacity:
                    return False
                self.entries[key] = (0, now + period)
            count, expires = self.entries[key]
            if count >= limit:
                return False
            self.entries[key] = (count + 1, expires)
            return True

class LabSecurity:
    def __init__(self, app, protected, cookie_name):
        app.secret_key = secrets.token_hex(32)
        app.config.update(SESSION_COOKIE_NAME=cookie_name, SESSION_COOKIE_HTTPONLY=True,
                          SESSION_COOKIE_SAMESITE='Strict', MAX_CONTENT_LENGTH=32768)
        self.code = os.environ.get('LAB_ACCESS_CODE') or secrets.token_urlsafe(12)
        if not 8 <= len(self.code) <= 128:
            raise ValueError('LAB_ACCESS_CODE deve ter de 8 a 128 caracteres.')
        hosts = {'localhost', '127.0.0.1', '::1', socket.gethostname().lower()}
        try:
            hosts.update(info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None))
        except OSError:
            pass
        configured = os.environ.get('LAB_TRUSTED_HOSTS', '').split(',') + [os.environ.get('LAB_ALVO', '')]
        for host in configured:
            host = host.strip().lower()
            if not host:
                continue
            try:
                ipaddress.ip_address(host)
            except ValueError:
                if not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?', host):
                    raise ValueError('LAB_TRUSTED_HOSTS/LAB_ALVO deve conter somente IPs ou nomes exatos.')
            hosts.add(host)
        app.config['TRUSTED_HOSTS'] = sorted(hosts)
        app.context_processor(lambda: {'csp_nonce': getattr(g, 'nonce', '')})
        self.limiter = Limiter()
        self.protected = protected
        app.before_request(self.guard)
        app.add_url_rule('/api/acesso', 'lab_access', self.login, methods=['POST'])
        app.after_request(self.headers)
        app.register_error_handler(413, lambda e: (jsonify(saida='Requisição muito grande.', resposta='Requisição muito grande.'), 413))

    def token(self):
        session.setdefault('token', secrets.token_urlsafe(24))
        return session['token']

    def authorized(self):
        issued = session.get('authorized_at', 0)
        return isinstance(issued, (int, float)) and issued > 0 and 0 <= time.time() - issued < 4 * 3600

    def error(self, message, status):
        response = jsonify(saida=message, resposta=message)
        response.status_code = status
        if status == 429:
            response.headers['Retry-After'] = '60'
        return response

    def guard(self):
        g.nonce = secrets.token_urlsafe(24)
        endpoint = request.endpoint
        if endpoint != 'lab_access' and endpoint not in self.protected:
            return None
        # Não confiar em X-Forwarded-For: ambos os serviços são acessados diretamente.
        ip = request.remote_addr or 'unknown'
        kind = 'login' if endpoint == 'lab_access' else endpoint
        limit = 10 if kind == 'login' else (6 if kind == 'chat' else 120)
        global_limit = 100 if kind == 'login' else (30 if kind == 'chat' else 600)
        if not self.limiter.allow(('ip', kind, ip), limit) or not self.limiter.allow(('global', kind), global_limit):
            return self.error('Limite de requisições atingido. Aguarde um minuto.', 429)
        token = request.headers.get('X-Lab-Token', '')
        expected = session.get('token', '')
        if not expected or not hmac.compare_digest(token.encode(), expected.encode()):
            return self.error('Reabra a página e entre com o código da aula.', 403)
        # O token protege clientes sem Origin também; navegador com Origin externo é recusado.
        origin = request.headers.get('Origin')
        if origin and origin.rstrip('/') != request.host_url.rstrip('/'):
            return self.error('Origem da requisição não autorizada.', 403)
        if endpoint in self.protected and not self.authorized():
            return self.error('Informe o código da aula antes de continuar.', 401)

    def login(self):
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not isinstance(data.get('codigo'), str):
            return self.error('Informe o código da aula.', 400)
        code = data['codigo']
        if len(code) > 128 or not hmac.compare_digest(code.encode(), self.code.encode()):
            return self.error('Código da aula inválido.', 401)
        session.clear()
        session['authorized_at'] = time.time()
        self.token()  # Rotação após autenticar; a interface recarrega a página.
        return jsonify(ok=True)

    @staticmethod
    def headers(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        nonce = getattr(g, 'nonce', '')
        response.headers['Content-Security-Policy'] = (
            f"default-src 'self'; script-src 'self' 'nonce-{nonce}'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        return response

def configure_log(logger, filename):
    if any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
        return
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    handler = RotatingFileHandler(filename, maxBytes=1048576, backupCount=3, encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s | %(message)s'))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


EXPOSED_KEY_SHA256 = frozenset(['8771a97231b4c560387028ace9952c68dd0604ce4520f877f6554736db2f17cf'])

def key_is_exposed(value):
    return bool(value) and hashlib.sha256(value.encode()).hexdigest() in EXPOSED_KEY_SHA256
