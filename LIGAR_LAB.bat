@echo off
cd /d "%~dp0"
title Laboratorio Cybersecurity - Ctrl+C encerra os dois servicos
echo Site: http://SEU_IP:8080 - Terminal: http://SEU_IP:8081
echo A rede deve estar liberada pelo administrador da escola.
".venv\Scripts\python.exe" iniciar_lab.py
pause
