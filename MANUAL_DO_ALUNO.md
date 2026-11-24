# Manual do aluno: Missão V1

**Sua missão:** você é um invasor que acabou de entrar na rede da escola. Você **não sabe** quais computadores existem, quais serviços estão ligados nem como as pastas do servidor estão organizadas. Vai descobrir tudo isso aos poucos, com comandos, até encontrar o arquivo secreto **V1.md** e ler a mensagem escondida nele.

No fim, você troca de lado: vira o defensor e descobre como essa invasão poderia ter sido evitada.

> **Atenção:** tudo isso só é permitido **dentro do laboratório da aula**, no alvo autorizado. Fazer isso em computadores de outras pessoas sem autorização é crime (Lei 12.737/2012).

---

## Antes de começar: 4 regras de ouro

> **1. UM comando por vez.** Na Estação, digite (ou cole) **uma linha**, clique em **Executar** (ou Enter) e espere a resposta. Só então digite a próxima linha.
>
> Errado (tudo numa linha só):
> `curl.exe -s http://11.0.65.110:8080/arquivos/projetos/secreto/V1.md -o v1.txt certutil -decode v1.txt saida.txt type saida.txt`
> Resultado: `curl: opção não permitida nesta estação: certutil`
>
> Certo: três comandos, um em cada linha, executados um de cada vez.

> **2. Troque as palavras em MAIÚSCULAS.** Quando o manual escrever `ALVO`, `IP` ou `PORTA`, troque pelo valor real. Na Estação o alvo é **11.0.65.110** e a porta do site é **8080**. Se você digitar `http://IP:8080/` literalmente, aparece `Falha na conexão: destino fora do escopo da estação.`

> **3. Pasta não é arquivo.** Um endereço que termina em `/` (ex.: `.../secreto/`) é uma **pasta**: ele mostra uma lista. Para ler o conteúdo você precisa apontar para o **arquivo** (ex.: `.../secreto/V1.md`).

> **4. Anote tudo.** Cada descoberta (IP, porta, pasta, arquivo) é a pista para o próximo passo. Use o arquivo de registro do passo 9.

---

## Passo 0. Entrar na Estação de Operações

1. No navegador, abra `http://IP_DO_PROFESSOR:8081` (o professor escreve o IP no quadro).
2. Digite o **código da aula** que o professor informar e clique em **Entrar na aula**.
3. Pronto: a tela preta é o seu terminal. À direita fica o **Registro da operação**, que marca ✓ em cada etapa que você concluir.

Você não precisa instalar nada no computador da escola. Tudo acontece dentro da Estação.

---

## Passo 1. Preparar as ferramentas

**O que quero descobrir:** tenho as ferramentas de um invasor? A principal é o **nmap**, o "radar" que encontra computadores e portas abertas.

Execute um por vez:

```
nmap --version
```

**O que aparece:** `nmap : O termo não é reconhecido...`. Ou seja, o nmap ainda não está instalado.

```
winget search nmap
```

**O que aparece:** uma lista de programas disponíveis com o ID de cada um (`Insecure.Nmap`, `Gobuster`, `Nikto`...).

```
winget install -e --id Insecure.Nmap --source winget
```

**O que aparece:** barra de download até 100% e `Instalado com êxito.`

```
nmap --version
```

**O que aparece:** `nmap version 7.95`.

**O que isso me diz:** agora tenho o radar. ✓ **Preparar ferramentas**

> **Se travou:** confira se digitou `Insecure.Nmap` com I maiúsculo e ponto no meio. Se aparecer "O pacote já está instalado", tudo certo: siga em frente.

---

## Passo 2. Reconhecer a rede: onde eu estou?

**O que quero descobrir:** qual é o meu endereço e em qual rede estou.

```
ipconfig
```

**O que aparece (resumo):**

```
Endereço IPv4. . . . . . . . . : 11.0.65.120
Máscara de Sub-rede . . . . . : 255.255.248.0
Gateway Padrão. . . . . . . . : 11.0.64.1
Servidor da missão . . . . . : 11.0.65.110
```

**O que isso me diz:** eu sou o `11.0.65.120`. A máscara `255.255.248.0` quer dizer que a rede vai de `11.0.64.0` até `11.0.71.255`, o que se escreve `11.0.64.0/21`. ✓ **Reconhecer a rede**

Agora vamos procurar **quem mais está ligado** nessa rede:

```
nmap -sn 11.0.64.0/21
```

**O que aparece:** `Nmap scan report for servidor-aula.lab (11.0.65.110)` e `Host is up`.

**O que isso me diz:** existe um computador chamado **servidor-aula** no endereço **11.0.65.110**. Esse é o nosso **alvo**.

> **Se travou:** o `-sn` tem **s minúsculo e n minúsculo**. A rede termina em `/21` (barra 21).

---

## Passo 3. Quais portas estão abertas?

**O que quero descobrir:** quais "portas" (serviços) estão ligadas no alvo. Cada porta aberta é uma possível entrada.

```
nmap 11.0.65.110
```

**O que aparece:**

```
PORT      STATE     SERVICE
135/tcp   open      msrpc
139/tcp   open      netbios-ssn
445/tcp   open      microsoft-ds
8080/tcp  open      http
```

**O que isso me diz:** a porta **8080** é **http**, ou seja, um **site**. Sites a gente consegue ler. Vamos ver qual programa está por trás:

```
nmap -sV -p 8080 11.0.65.110
```

**O que aparece:** `8080/tcp  open  http  Werkzeug httpd (Python)`

**O que isso me diz:** é um site feito em Python, rodando na porta 8080. Nosso próximo alvo é `http://11.0.65.110:8080/`. ✓ **Identificar serviços**

> **Se travou:** se aparecer "O termo não é reconhecido", você pulou o passo 1. Instale o nmap.

---

## Passo 4. Olhar a página inicial e o código-fonte

**O que quero descobrir:** o que tem no site e se o programador deixou alguma pista escondida.

```
curl.exe -I http://11.0.65.110:8080/
```

**O que aparece:** `HTTP 200` e linhas como `Server: LabAula/1.0 (servidor da turma)`. O **200** quer dizer "existe e respondeu OK".

```
curl.exe http://11.0.65.110:8080/
```

**O que aparece:** o código HTML da página. Procure as linhas que começam com `<!--`: são **comentários**, que o navegador não mostra mas qualquer um pode ler. Você vai achar:

```
<!-- TODO (prof): tirar do ar o servidor de arquivos da turma em /arquivos/ antes da prova. Ver tambem /robots.txt -->
```

**O que isso me diz:** duas pistas de ouro: existe uma pasta **/arquivos/** e um arquivo **/robots.txt**. ✓ **Investigar as pistas**

> **Outro jeito:** clique em "Abrir serviço no navegador" (na lateral da Estação) e aperte **Ctrl+U**. Isso mostra o código-fonte da página, com o mesmo comentário.

> **Se travou:** a resposta é longa. Role a tela para cima e procure `<!--`.

---

## Passo 5. Ler o robots.txt

**O que quero descobrir:** o `robots.txt` é um arquivo que diz ao Google o que **não** mostrar nas buscas. Muitas vezes ele entrega justamente o que o dono queria esconder.

```
curl.exe http://11.0.65.110:8080/robots.txt
```

**O que aparece:**

```
User-agent: *
Disallow: /arquivos/projetos/secreto/
```

**O que isso me diz:** "não olhe em `/arquivos/projetos/secreto/`" é, para um invasor, "**olhe aqui!**". Anote esse caminho.

---

## Passo 6. Enumeração "às cegas": e se não houvesse pistas?

Um invasor de verdade nem sempre acha comentários ou robots.txt. Aí ele **testa nomes de pastas comuns** e observa a resposta do servidor.

### 6a. Ferramentas automáticas

Instale e rode o **gobuster** (ele tenta uma lista de nomes de pastas):

```
winget install -e --id Gobuster --source winget
```

```
gobuster dir -u http://11.0.65.110:8080/ -w comum.txt
```

**O que aparece:**

```
/robots.txt           (Status: 200)
/arquivos/            (Status: 200)
/arquivos/projetos/   (Status: 200)
```

Agora o **nikto**, que procura falhas de configuração:

```
winget install -e --id Nikto --source winget
```

```
nikto -h http://11.0.65.110:8080/
```

**O que aparece:**

```
+ /robots.txt: entries found.
+ /arquivos/: Directory indexing found.
```

**O que isso me diz:** "Directory indexing" significa que o servidor **lista o conteúdo das pastas** para qualquer um. É uma falha grave, e é por ela que vamos entrar.

### 6b. Tentativa e erro com o curl

Teste um caminho que não existe, usando `-i` para ver o código de resposta:

```
curl.exe -i http://11.0.65.110:8080/arquivos/naoexiste/
```

**O que aparece:** `HTTP 404` e `404 Not Found`. **404** = não existe. **200** = existe.

> **Nesta Estação** só é permitido consultar `/`, `/robots.txt` e caminhos que começam com `/arquivos/`. Se você tentar outro caminho (ex.: `/admin/`), aparece `Neste exercício consulte /, /robots.txt ou /arquivos/.` Isso é uma regra do laboratório, não uma resposta do servidor.

---

## Passo 7. Listar as pastas até achar o arquivo

Agora você vai andar pelas pastas **uma por vez**, como quem abre gavetas. Toda pasta mostra uma lista `Index of ...` com links (`<a href="...">`). Os nomes que terminam em `/` são **pastas**; os outros são **arquivos**.

### 7.1 A pasta principal

```
curl.exe http://11.0.65.110:8080/arquivos/
```

**O que aparece:** `Index of /arquivos/` com: `arquivos/`, `aula/`, `projetos/` e `LEIA-ME.txt`.

Leia o arquivo que apareceu:

```
curl.exe http://11.0.65.110:8080/arquivos/LEIA-ME.txt
```

**O que aparece:** `Procure o arquivo V1.md. Ele nao esta nesta pasta.` Então é preciso entrar nas subpastas.

### 7.2 Pasta aula (isca)

```
curl.exe http://11.0.65.110:8080/arquivos/aula/
```

Aparece `slides/`. Entre nela:

```
curl.exe http://11.0.65.110:8080/arquivos/aula/slides/
```

Aparece `aula1.txt`. Leia:

```
curl.exe http://11.0.65.110:8080/arquivos/aula/slides/aula1.txt
```

**O que aparece:** `Nada de secreto aqui.` Isca! Volte e tente outra pasta.

### 7.3 Pasta arquivos (isca)

```
curl.exe http://11.0.65.110:8080/arquivos/arquivos/
```

Aparece `2025/`. Entre:

```
curl.exe http://11.0.65.110:8080/arquivos/arquivos/2025/
```

Aparece `backup.txt`. Leia:

```
curl.exe http://11.0.65.110:8080/arquivos/arquivos/2025/backup.txt
```

**O que aparece:** `UXVhc2UuLi4gbWFzIGFxdWkgbmFvIHRlbSBuYWRhLiBDb250aW51ZSBwcm9jdXJhbmRvIQ==`. Parece código secreto! Na verdade é **Base64**, um jeito de "embaralhar" texto que qualquer um desfaz:

```
base64 -d UXVhc2UuLi4gbWFzIGFxdWkgbmFvIHRlbSBuYWRhLiBDb250aW51ZSBwcm9jdXJhbmRvIQ==
```

**O que aparece:** `Quase... mas aqui nao tem nada. Continue procurando!` Outra isca.

### 7.4 Pasta projetos

```
curl.exe http://11.0.65.110:8080/arquivos/projetos/
```

**O que aparece:** `rascunhos/` e `secreto/`. Lembra do robots.txt? 😉

Primeiro os rascunhos:

```
curl.exe http://11.0.65.110:8080/arquivos/projetos/rascunhos/
```

Aparece `V0.md`. Leia e decodifique numa linha só (o `|` passa a resposta do primeiro comando para o segundo):

```
curl.exe -s http://11.0.65.110:8080/arquivos/projetos/rascunhos/V0.md | base64 -d
```

**O que aparece:** `Quase... mas aqui nao tem nada. Continue procurando!`. Isca: V**0** não é V**1**.

### 7.5 A pasta secreta

```
curl.exe http://11.0.65.110:8080/arquivos/projetos/secreto/
```

**O que aparece:** `Index of /arquivos/projetos/secreto/` com o link `V1.md`. ACHAMOS!

> **Se travou:** cada nova pasta é o endereço anterior **mais** o nome que apareceu na lista. Ex.: `/arquivos/` + `projetos/` = `/arquivos/projetos/`. Não esqueça a `/` no final das pastas.

---

## Passo 8. Recuperar e decodificar o V1.md

### 8.1 Ler o arquivo com os cabeçalhos

```
curl.exe -i http://11.0.65.110:8080/arquivos/projetos/secreto/V1.md
```

**O que aparece:** `HTTP 200`, vários cabeçalhos e, entre eles:

```
X-Dica: Copie o texto e descubra o que ele diz. Fique atento a contra-ataques...
```

No fim aparece o conteúdo: `Vm9jZSBjb25zZWd1aXUsIHBhcmFiZW5zISBOaXZlbCAxIGNvbmNsdWlkby4=` (Base64). ✓ **Recuperar o arquivo**

### 8.2 Decodificar: escolha UM dos três jeitos

Os três dão **o mesmo resultado**. Faça só um.

**Jeito A: o mais rápido (uma linha só):**

```
curl.exe -s http://11.0.65.110:8080/arquivos/projetos/secreto/V1.md | base64 -d
```

**Jeito B: salvando em arquivo (três comandos, UM POR VEZ):**

1. Baixa o arquivo e salva como v1.txt:
```
curl.exe -s http://11.0.65.110:8080/arquivos/projetos/secreto/V1.md -o v1.txt
```
Deve aparecer `Arquivo salvo: v1.txt`.

2. Decodifica v1.txt e salva o resultado em saida.txt:
```
certutil -decode v1.txt saida.txt
```
Deve aparecer `CertUtil: -decode : comando concluído com êxito.`

3. Mostra o resultado:
```
type saida.txt
```

**Jeito C: estilo PowerShell (dois comandos, UM POR VEZ):**

```
$t = (curl.exe -s http://11.0.65.110:8080/arquivos/projetos/secreto/V1.md).Trim()
```

```
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($t))
```

**Em qualquer um dos jeitos aparece:**

```
Voce conseguiu, parabens! Nivel 1 concluido.
```

✓ **Decodificar a mensagem**

> **Fique atento:** lembra do aviso `X-Dica`? Logo depois de decodificar, o servidor "percebe" a invasão e reage na sua tela. Faz parte da missão: observe o que acontece e anote.

> **Se travou:**
> - `Os dados de entrada não são Base64 UTF-8 válido.` → você baixou uma **pasta** ou a página inicial, não o arquivo. Ex.: `curl.exe -s http://11.0.65.110:8080 -o v1.txt` salva a página do chat, e `.../secreto/ -o v1.txt` salva a **lista** da pasta. O endereço precisa terminar em `/secreto/V1.md`.
> - `curl: opção não permitida nesta estação: certutil` → você colou dois comandos na mesma linha. Execute um por vez.
> - `Use somente a porta 8080 do laboratório.` → faltou o `:8080` depois do IP.
> - `O sistema não pode encontrar o arquivo especificado: v1.txt` → o passo 1 do Jeito B não foi feito (ou deu erro).

> **E no Windows de verdade?** O comando `base64 -d` **não existe** no Windows real; é um comando do Linux que a Estação também aceita. No terminal do VS Code / PowerShell use o **Jeito B** (`certutil`) ou o **Jeito C**.

---

## Passo 9. Registrar as evidências

Todo profissional de segurança documenta o que fez. Crie uma pasta e um arquivo de registro:

```
mkdir evidencias
```

```
cd evidencias
```

```
echo Alvo 11.0.65.110 porta 8080 > missao-v1.md
```

```
type missao-v1.md
```

**O que aparece:** `Alvo 11.0.65.110 porta 8080`. Para voltar à pasta anterior: `cd ..`

No seu caderno (ou no arquivo `missao-v1.md` do VS Code), registre: IP do alvo, portas abertas, pistas encontradas (comentário e robots.txt), caminho completo do V1.md, mensagem decodificada.

---

## Passo 10. Virar o defensor

Agora você é o administrador do servidor. Veja os **rastros** que o invasor (você!) deixou:

```
logs
```

**O que aparece:** uma lista com horário de cada ação: pacote instalado, portas reconhecidas, cada pasta consultada, `Arquivo V1.md acessado`, `Conteúdo de V1.md decodificado`.

Feche a porta do site:

```
firewall block 8080
```

```
nmap -p 8080 11.0.65.110
```

**O que aparece:** `8080/tcp  filtered  http`. A porta agora está **filtrada** (bloqueada).

```
curl.exe http://11.0.65.110:8080/
```

**O que aparece:** `curl: (7) Failed to connect to 11.0.65.110 port 8080: Connection refused`. O invasor não entra mais.

Reabra para a turma continuar:

```
firewall allow 8080
```

✓ **Analisar e defender**

**Perguntas para responder:**

1. O que mudou no resultado do nmap depois do `firewall block 8080`?
2. Que rastros ficaram nos `logs`? Um administrador conseguiria saber o que o invasor fez?
3. Por que **Base64 não protege** um segredo?
4. Por que o **robots.txt não é** um controle de acesso?
5. Qual foi a falha principal do servidor? (Dica: "Directory indexing" e um comentário esquecido no HTML.) Como corrigir?

---

## Caminho extra: o compartilhamento de rede (porta 445)

O nmap mostrou também a porta **445** (compartilhamento de arquivos do Windows). Outro caminho para as mesmas pastas:

```
net view \\11.0.65.110
```

Aparece o compartilhamento **publico**. Conecte-o como unidade Z:

```
net use Z: \\11.0.65.110\publico
```

```
dir Z:\
```

Aparecem `projetos`, `aula`, `arquivos` e `LEIA-ME.txt`. Leia arquivos indicando o caminho completo:

```
type Z:\projetos\secreto\V1.md
```

```
type Z:\projetos\secreto\V1.md | base64 -d
```

> **Atenção:** nesta Estação, para entrar na unidade use `cd Z:\` (digitar só `Z:` não funciona), e o `dir` sempre mostra a raiz de Z:. Por isso, prefira `type Z:\caminho\completo\arquivo`. A etapa "Recuperar o arquivo" só é marcada pelo caminho do site (passo 8.1).

---

## Checklist da missão

| Etapa no Registro da operação | Comando que marca |
|---|---|
| Preparar ferramentas | `winget install ...` ou `nmap --version` |
| Reconhecer a rede | `ipconfig` |
| Identificar serviços | `nmap 11.0.65.110` (ou `nmap -sn` / `nmap -sV`) |
| Investigar as pistas | `curl.exe` em `/`, `/robots.txt` ou `/arquivos/...` |
| Recuperar o arquivo | `curl.exe` em `.../secreto/V1.md` |
| Decodificar a mensagem | `base64 -d`, `certutil -decode` ou a linha do PowerShell, com o conteúdo do V1.md |
| Analisar e defender | `logs` ou `firewall block/allow` |

---

## Sua sessão na Estação

- Setas **↑ / ↓** trazem de volta comandos anteriores; **Tab** completa nomes; **Ctrl+L** ou `cls` limpa a tela.
- `ajuda` mostra todos os comandos aceitos. `historico` mostra o que você já digitou.
- `resetar` apaga seus arquivos, ferramentas e progresso e recomeça do zero.
- O acesso dura 4 horas. Se a Estação pedir o código de novo, recarregue a página e entre com o código da aula.

## No VS Code (computador real)

Se o professor liberar, o mesmo roteiro pode ser feito no terminal do VS Code. Lá:

- Use o **IP real do professor** (escrito no quadro) no lugar de `11.0.65.110`. O endereço 11.0.65.110 só existe dentro da Estação.
- Use `curl.exe` (com `.exe`) e decodifique com `certutil` ou com o Jeito C do PowerShell. `base64 -d`, `gobuster`, `nikto` e `firewall` são simulados apenas na Estação.
- **Nunca** faça varreduras em outros computadores da escola.

---

## Glossário de comandos

**ipconfig**: mostra o endereço IP do seu computador, a máscara e o gateway da rede. É o "onde estou?".

**arp -a**: lista os computadores com quem o seu PC conversou recentemente na rede local.

**ping ALVO**: manda um "oi" para o alvo e mede se ele responde. Serve para saber se está ligado.

**nmap ALVO**: o "radar". Testa as portas mais comuns do alvo e diz quais estão abertas (`open`), fechadas (`closed`) ou bloqueadas (`filtered`).

**nmap -sn REDE/CIDR**: *scan* sem portas (*no port scan*). Só descobre quais computadores estão ligados numa rede inteira. Ex.: `11.0.64.0/21`.

**nmap -sV**: *version detection*. Além de dizer que a porta está aberta, tenta descobrir qual programa e versão estão rodando nela.

**nmap -p PORTA**: testa só a porta indicada (ex.: `-p 8080`) em vez da lista padrão.

**Porta**: número que identifica um serviço num computador. 8080 costuma ser site (http), 445 compartilhamento de arquivos.

**winget search / winget install**: o "loja de programas" do Windows pela linha de comando. `-e --id` instala exatamente o programa com aquele ID; `--source winget` diz de qual loja baixar.

**curl.exe URL**: baixa o conteúdo de um endereço web e mostra na tela. No Windows, escreva `curl.exe` (com .exe) para usar o curl de verdade.

**curl.exe -i**: mostra também os **cabeçalhos** da resposta (código HTTP, `Server`, `X-Dica`...) antes do conteúdo.

**curl.exe -I**: mostra **só** os cabeçalhos, sem o conteúdo.

**curl.exe -s**: modo silencioso. Mostra só o conteúdo, sem mensagens extras. Bom para passar o resultado para outro comando.

**curl.exe URL -o ARQUIVO**: salva o conteúdo num arquivo (*output*) em vez de mostrar na tela.

**| (barra vertical, pipe)**: liga dois comandos: a saída do primeiro vira a entrada do segundo. Ex.: `curl.exe -s URL | base64 -d`.

**Comentário HTML `<!-- ... -->`**: texto dentro do código da página que o navegador não mostra, mas qualquer um lê com `curl.exe` ou **Ctrl+U**.

**robots.txt**: arquivo que pede aos buscadores para não indexar certas pastas. Não bloqueia ninguém: só "pede". Por isso acaba revelando caminhos.

**Directory indexing (listagem de diretório)**: quando o servidor mostra a lista de arquivos de uma pasta (`Index of ...`). Facilita muito a vida do invasor.

**gobuster dir -u URL -w LISTA**: testa automaticamente vários nomes de pastas (de uma lista de palavras, `-w`) no site (`-u`) e mostra quais existem.

**nikto -h URL**: verifica o site (`-h` = host) em busca de falhas de configuração conhecidas.

**base64 -d TEXTO**: decodifica (*decode*) um texto em Base64. Existe no Linux e na Estação; **não existe** no Windows real.

**certutil -decode ENTRADA SAIDA**: ferramenta do Windows que decodifica um arquivo Base64 (ENTRADA) e salva o texto normal em outro arquivo (SAIDA).

**type ARQUIVO**: mostra na tela o conteúdo de um arquivo de texto (no Linux: `cat`).

**dir**: lista os arquivos e pastas da pasta atual (no Linux: `ls`).

**cd PASTA / cd ..**: entra numa pasta / volta uma pasta.

**mkdir PASTA**: cria uma pasta nova.

**echo TEXTO > ARQUIVO**: escreve o texto dentro de um arquivo (cria ou substitui).

**$t = (curl.exe -s URL).Trim()**: PowerShell. Guarda o conteúdo baixado na variável `$t`, tirando espaços e quebras de linha das pontas (`Trim`).

**[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($t))**: PowerShell. Converte o Base64 guardado em `$t` de volta para bytes (`FromBase64String`) e depois para texto legível (`UTF8.GetString`).

**net view \\ALVO**: mostra as pastas compartilhadas de um computador da rede.

**net use Z: \\ALVO\pasta**: conecta uma pasta compartilhada como se fosse a unidade Z: do seu computador.

**logs**: (Estação) mostra o registro de tudo que foi feito: os rastros do ataque.

**firewall block PORTA / firewall allow PORTA**: (Estação) bloqueia / libera uma porta, como faria o administrador.

**Base64**: forma de escrever qualquer dado usando só letras, números, `+`, `/` e `=`. **Não é criptografia**: não tem senha, qualquer pessoa desfaz.

### Códigos de resposta HTTP

| Código | Significado | O que pensar como invasor |
|---|---|---|
| **200** OK | Existe e foi entregue. | Achei algo: leia! |
| **301** / **302** Redirecionamento | O conteúdo mudou de endereço. | Siga o novo endereço indicado em `Location:`. |
| **403** Proibido | Existe, mas o acesso foi negado. | Tem algo aí, mas está protegido. |
| **404** Não encontrado | Não existe. | Caminho errado: tente outro nome. |
