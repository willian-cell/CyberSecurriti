// "Contra-ataque" de brincadeira: SÓ EFEITO VISUAL na tela, não faz nada no computador.
// Uso: contraAtaque("ip do aluno")
(function () {
  const css = `
    .ca-tela { position:fixed; inset:0; z-index:9999; display:flex; flex-direction:column;
      align-items:center; justify-content:center; text-align:center; font-family:Consolas, monospace; color:#fff; }
    .ca-parabens { background:#04310a; }
    .ca-parabens h1 { font-size:6.5vw; margin:0; color:#39ff14; }
    .ca-parabens h2 { font-size:3vw; }
    .ca-ataque { background:#480f16; }
    .ca-ataque h1 { font-size:8vw; margin:0; text-shadow:4px 4px #000; }
    .ca-ataque h2 { font-size:4vw; margin:10px 0; }
    .ca-ataque p { font-size:2.2vw; }
    .ca-ataque small { position:absolute; bottom:12px; font-size:14px; opacity:.85; }
    .ca-caveira { font-size:12vw; line-height:1; }
    .ca-fechar { margin-top:20px; font-size:18px; padding:8px 20px; cursor:pointer; }
    @keyframes ca-pisca { 0%,49% { background:#c00000; color:#fff; } 50%,100% { background:#000; color:#ff2a2a; } }
  `;
  let jaDisparou = false;

  window.contraAtaque = function (ip) {
    if (jaDisparou) return;
    jaDisparou = true;
    const estilo = document.createElement("style");
    estilo.textContent = css;
    document.head.appendChild(estilo);

    const parabens = document.createElement("div");
    parabens.className = "ca-tela ca-parabens";
    parabens.innerHTML = "<h1>PARABÉNS,<br>VOCÊ CONSEGUIU! 🎉</h1><h2>Nível 1 concluído</h2>";
    document.body.appendChild(parabens);

    setTimeout(function () {
      parabens.remove();
      const ataque = document.createElement("div");
      ataque.className = "ca-tela ca-ataque";
      ataque.innerHTML =
        '<div class="ca-caveira">☠️</div>' +
        "<h1>ATIVIDADE DETECTADA<br>NO SERVIDOR</h1>" +
        "<h2>Sua conexão deixou rastros.</h2>" +
        "<p>IP registrado: <b></b></p>" +
        '<button class="ca-fechar">Retornar à estação</button>' +
        "<small>Registro de segurança da missão. " +
        "Analise os registros com o professor e revise a exposição dos serviços.</small>";
      ataque.querySelector("b").textContent = ip || "desconhecido";
      ataque.querySelector("button").onclick = function () { ataque.remove(); };
      ataque.setAttribute('role','dialog');
      ataque.setAttribute('aria-modal','true');
      ataque.setAttribute('aria-label','Atividade detectada no servidor');
      const anterior = document.activeElement;
      function fechar() { ataque.remove(); document.removeEventListener('keydown',teclas); anterior?.focus(); }
      function teclas(e) { if(e.key==='Escape')fechar(); if(e.key==='Tab'){e.preventDefault();ataque.querySelector('button').focus();} }
      ataque.querySelector('button').onclick = fechar;
      document.addEventListener('keydown',teclas);
      document.body.appendChild(ataque);
      ataque.querySelector('button').focus();
    }, 2500);
  };
})();
