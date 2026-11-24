"""Inicia os dois serviços com o mesmo código temporário de aula."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
from dotenv import load_dotenv
from lab_control import StopEvent

ROOT = Path(__file__).resolve().parent

def main():
    load_dotenv(ROOT / '.env')
    env = os.environ.copy()
    env.setdefault('LAB_ACCESS_CODE', secrets.token_urlsafe(12))
    print('Código da aula (informe somente à turma):', env['LAB_ACCESS_CODE'], flush=True)
    print('Ctrl+C nesta janela encerra os dois serviços.', flush=True)
    control=StopEvent(create=True,namespace=os.environ.get("LAB_CONTROL_NAMESPACE", ""))
    children = []
    try:
        for script in ('terminal_web.py', 'app.py'):
            children.append(subprocess.Popen([sys.executable, str(ROOT / script)], cwd=ROOT, env=env))
        while not control.stopped() and all(p.poll() is None for p in children):
            time.sleep(.5)
        print('Um serviço encerrou; desligando o laboratório.', flush=True)
    except KeyboardInterrupt:
        print('Encerrando laboratório...', flush=True)
    finally:
        for p in children:
            if p.poll() is None:
                p.terminate()
        for p in children:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        control.close()

if __name__ == '__main__':
    main()
