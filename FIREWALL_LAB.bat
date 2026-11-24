@echo off
:: Rode com botao direito > "Executar como administrador".
:: Libera as portas 8080 (site do lab) e 8081 (terminal da turma) SOMENTE para a
:: rede local (mesma sub-rede) e so em rede Privada.
:: Para remover as regras no fim da aula: FIREWALL_LAB.bat remover
net session >nul 2>&1 || (echo Precisa executar como ADMINISTRADOR. & pause & exit /b 1)
netsh advfirewall firewall delete rule name="LabAula 8080" >nul 2>&1
netsh advfirewall firewall delete rule name="LabAula 8081" >nul 2>&1
if /i "%~1"=="remover" (echo Regras "LabAula 8080" e "LabAula 8081" removidas. & pause & exit /b 0)
netsh advfirewall firewall add rule name="LabAula 8080" dir=in action=allow protocol=TCP localport=8080 remoteip=localsubnet profile=private
netsh advfirewall firewall add rule name="LabAula 8081" dir=in action=allow protocol=TCP localport=8081 remoteip=localsubnet profile=private
echo Regras criadas: portas 8080 e 8081 liberadas so para a rede local (perfil Privado).
pause
