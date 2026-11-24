# Guia do professor: Missão V1

## Funcionamento e limites

O terminal web implementa um cenário fictício em memória por sessão. Downloads, instalações, arquivos, varreduras, ferramentas, processos e regras de firewall são simulados. Nenhum comando do aluno é executado em subprocesso, shell ou eval. Comandos não implementados retornam erro de comando desconhecido; não há emulação completa de Windows/Linux. A explicação fica neste guia, não na interface dos alunos.

A leitura HTTP da missão é real, mas o destino é fixo: 127.0.0.1:LAB_PORTA e rotas permitidas. Não segue redirects nem proxies. Downloads produzem marcadores de instalador nos arquivos da sessão, sem buscar executáveis. A estação usa o cenário padrão dos slides; o link lateral abre o site no endereço físico pelo qual o aluno acessou a página.

## Iniciar e encerrar

Use a .venv existente. Para preparar outra máquina do professor, execute `python -m venv .venv` e `.venv\Scripts\python.exe -m pip install -r requirements.txt`.

Execute LIGAR_LAB.bat. A janela mostra um código temporário compartilhado pelos dois serviços. Informe aos alunos o IP real do professor e a porta 8081. Os alunos precisam somente de navegador e código da aula.

Ctrl+C na janela inicial ou DESLIGAR_LAB.bat encerra somente os processos criados pelo launcher. O controle Windows impede duas instâncias da mesma pasta. Serviços iniciados manualmente devem ser encerrados nas próprias janelas. Nenhum processo é encerrado só por ocupar 8080/8081.

## Configuração

O .env real foi preservado. Consulte .env.example:

- LAB_PORTA e LAB_TERM_PORTA: portas reais 8080/8081.
- LAB_SCENARIO_IP: alvo fictício 11.0.65.110; o ipconfig da estação segue a rede didática 11.0.64.0/21.
- LAB_ALVO: substituição opcional do alvo exibido, sem alterar o destino fixo da leitura HTTP.
- LAB_ACCESS_CODE: código opcional de 8 a 128 caracteres. Se ausente, o launcher gera um novo a cada início. Serviços iniciados separadamente geram códigos próprios.
- LAB_TRUSTED_HOSTS: IPs/nomes EXATOS adicionais autorizados. Endereços locais são descobertos no início; reinicie se mudar de rede.
- LAB_AI_ENABLED: false por padrão. O desafio e a decodificação não precisam de IA externa.
- LAB_AI_MAX_REQUESTS: limite por processo/aula; padrão 100, máximo 500.

Se mudar a topologia do cenário ou as portas, ajuste também material e firewall. Os endereços fictícios da atividade não devem ser usados para varrer a rede física da escola.

## Proteções aplicadas

Código de turma, sessão assinada de quatro horas, cookies separados entre os serviços, token antirrequisição entre sites rotacionado ao entrar, validação de origem e de Host. O código compartilhado não identifica individualmente uma pessoa.

Limites por IP e globais persistem ao trocar cookies. X-Forwarded-For não é confiado. Até 128 estações, sem expulsar sessões ocupadas; até 64 arquivos e 256 KiB de conteúdo por estação. Histórico, registros, requisição e resposta têm limites. Até quatro comandos/leitura HTTP simultâneos.

IA opcional: até duas chamadas simultâneas, timeout de 15s, nenhum retry, limite de tokens e teto total por aula. Erros internos não são enviados aos alunos. Texto Base64 do aluno não vira mensagem de sistema da IA.

A pasta publicada rejeita traversal, arquivos ocultos, caminhos Windows, nomes reservados e ADS. CSP com nonce, proteção contra enquadramento, cookies HttpOnly/SameSite, respostas sem cache e logs com rotação. O alerta visual não pisca, aceita Escape e gerencia foco.

O terminal registra o IP real do aluno. As consultas HTTP feitas pelo terminal aparecem como 127.0.0.1 no log do site. A navegação direta registra o IP do navegador. Não confunda IP com identidade.

## Credenciais

A revisão detectou chaves da Groq no histórico local do Git e bloqueou os resumos conhecidos no código. O professor informou que a chave foi revogada. A integração continua desligada por padrão; para reativar, use uma chave nova e LAB_AI_ENABLED=true. Não publique o histórico antigo sem saneá-lo. O .env atual não foi editado, exibido nem removido; commits não foram reescritos.

## Rede e sala de aula

FIREWALL_LAB.bat contém regras apenas para a sub-rede local, perfil Privado, portas padrão 8080/8081. Alterações no firewall exigem autorização da TI. A estação não contorna bloqueios da escola. Confira de outro PC antes da aula; isolamento Wi-Fi pode impedir acesso mesmo com o código correto.

O acesso é HTTP local e o servidor é destinado à rede controlada da aula. Não publique na internet. O roteiro original pelo VS Code continua possível com ferramentas locais e apenas o alvo autorizado; não oriente varredura da rede escolar inteira.

## Testes

`.venv\Scripts\python.exe -B -m unittest discover -v`

A suíte testa autenticação, limites, origens, Hosts, caminhos Windows, credenciais, IA com mocks, estações separadas, comandos, downloads, instalações e missão. Node.js é usado somente para validar sintaxe de JavaScript no desenvolvimento. Não é necessário no computador do aluno nem para executar a aplicação.

Testes locais não substituem ensaio no navegador e em outro computador da escola.
