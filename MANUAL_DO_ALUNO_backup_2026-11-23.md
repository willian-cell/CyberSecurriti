# Manual do aluno: Missão V1

## Acessar a estação

Abra `http://IP_DO_PROFESSOR:8081` no navegador e informe o código da aula. Não é necessário instalar programas nem ter senha de administrador no computador da escola. Os botões laterais preenchem o terminal; pressione Enter para executar.

## 1. Preparar ferramentas

```powershell
winget --version
winget search nmap
winget install -e --id Insecure.Nmap --source winget
nmap --version
Get-Service npcap
winget install -e --id Microsoft.VisualStudioCode --source winget
code --version
```

Outra opção para instalar o Nmap:

```powershell
curl.exe -L https://nmap.org/dist/nmap-7.95-setup.exe -o nmap-setup.exe
.\nmap-setup.exe
```

## 2. Reconhecer a rede

```powershell
ipconfig
arp -a
ping 11.0.65.110
nmap -sn 11.0.64.0/21
```

Se o professor configurar outro alvo, use o endereço mostrado em ESCOPO AUTORIZADO.

## 3. Investigar portas e serviços

```powershell
nmap 11.0.65.110
nmap -sV -p 8080 11.0.65.110
```

Quais serviços aparecem? Qual deles permite ler um site?

## 4. Explorar as pistas

```powershell
curl.exe http://11.0.65.110:8080/
curl.exe http://11.0.65.110:8080/robots.txt
curl.exe http://11.0.65.110:8080/arquivos/
```

Leia os comentários e siga as pastas. Existem iscas. Encontre V1.md. O link lateral também permite abrir o serviço diretamente no navegador.

## 5. Recuperar e decodificar

Troque URL_DO_ARQUIVO pela URL completa que você encontrou. Não digite esse nome literalmente.

```powershell
curl.exe -i URL_DO_ARQUIVO
base64 -d
```

Com arquivos da estação:

```cmd
curl.exe -s URL_DO_ARQUIVO -o v1.txt
certutil -decode v1.txt saida.txt
type saida.txt
```

Ou pelo formato PowerShell:

```powershell
$t = (curl.exe -s URL_DO_ARQUIVO).Trim()
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($t))
```

## 6. Explorar outros comandos

```powershell
mkdir evidencias
cd evidencias
echo observacao > nota.txt
dir
type nota.txt
hostname
whoami
systeminfo
netstat -an
route print
nslookup 11.0.65.110
tracert 11.0.65.110
ajuda
```

Use `ajuda` para consultar pipelines, arquivos, pacotes, compartilhamentos e ferramentas de investigação. Comandos desconhecidos retornam o erro correspondente do terminal.

## 7. Defender

```powershell
logs
firewall status
firewall block 8080
nmap -p 8080 11.0.65.110
firewall allow 8080
```

O que mudou na consulta? Quais rastros ficaram? Por que Base64 não protege um segredo? Por que robots.txt não é um controle de acesso?

## Sua sessão

Setas para cima/baixo recuperam comandos; Tab completa nomes conhecidos; Ctrl+L ou cls limpa a tela. `resetar` apaga arquivos, ferramentas e progresso da sua estação. O acesso expira após quatro horas. Recarregue e entre novamente se necessário.

## Caminho pelo VS Code

O roteiro do PDF pode ser realizado no terminal integrado do VS Code quando as ferramentas estiverem disponíveis no computador autorizado. Nesse caminho use o IP real informado pelo professor. O endereço mostrado na estação não identifica necessariamente uma máquina da rede física. Não faça varreduras de outros computadores da escola.
