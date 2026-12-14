"""Interface web do Espelho: uma sala de espelhos.

Três molduras ovais douradas (dev, staging, prod) penduradas numa parede
verde-escura com lambril, sobre um piso de tábuas com o reflexo do título.
Sem CDN, sem fontes externas: CSS e JS embutidos, tudo servido de
127.0.0.1. Os valores colados nos espelhos só vão para a API local e a
resposta nunca os devolve — só nomes, estados e hashes curtos.
"""

from __future__ import annotations

import html

from .core import ESPERADAS_EXEMPLO, EXEMPLO

_MODELO = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ARA 457 · Espelho — sala de espelhos dos ambientes</title>
<style>
  :root{
    --parede:#14302d; --parede2:#0e2422; --lambril:#1b3d39;
    --ouro:#c9a45c; --ouro-claro:#e9d29a; --ouro-escuro:#8a6d35;
    --vidro:#274b47; --vidro-claro:#3a6a63;
    --creme:#efe4c8; --creme-suave:#cfc3a4; --tinta:#10201f;
    --bom:#7fb98e; --ruim:#e07856; --alerta:#e3b959; --grave:#d96a7e;
  }
  *{box-sizing:border-box}
  body{margin:0;font-family:Georgia,'Times New Roman',serif;color:var(--creme);
    background:
      radial-gradient(ellipse 90% 55% at 50% -5%, #2a554e 0%, transparent 60%),
      repeating-linear-gradient(90deg, rgba(233,210,154,.045) 0 2px, transparent 2px 64px),
      repeating-linear-gradient(0deg, rgba(0,0,0,.14) 0 2px, transparent 2px 64px),
      linear-gradient(180deg, var(--parede) 0%, var(--parede2) 78%);}
  .sala{max-width:1180px;margin:0 auto;padding:26px 20px 0}
  header{text-align:center}
  .lustre{color:var(--ouro-claro);letter-spacing:14px;font-size:15px;
    text-shadow:0 0 14px rgba(233,210,154,.85)}
  h1{margin:6px 0 2px;font-size:44px;font-weight:normal;letter-spacing:3px}
  h1 .num{color:var(--ouro-claro)}
  .slogan{font-style:italic;color:var(--creme-suave);margin:0 0 4px;font-size:18px}
  .aviso-local{font-family:Verdana,sans-serif;font-size:12px;color:#9db8ab;margin:0}
  .espelhos{display:grid;grid-template-columns:repeat(3,1fr);gap:34px;
    margin:34px 6px 8px}
  .espelho{text-align:center}
  .moldura{position:relative;border-radius:50%/42%;padding:14px;
    background:radial-gradient(ellipse at 32% 22%, var(--ouro-claro),
      var(--ouro) 42%, var(--ouro-escuro) 78%, #6d5427 100%);
    box-shadow:0 18px 34px rgba(0,0,0,.55), inset 0 2px 6px rgba(255,246,214,.8),
      inset 0 -8px 16px rgba(0,0,0,.45)}
  .moldura::before{content:"✦";position:absolute;top:-24px;left:50%;
    transform:translateX(-50%);color:var(--ouro-claro);font-size:22px;
    text-shadow:0 0 10px rgba(233,210,154,.9)}
  .vidro{position:relative;border-radius:50%/42%;overflow:hidden;
    background:linear-gradient(160deg, var(--vidro-claro) 0%, var(--vidro) 45%,
      #1a3532 100%);
    box-shadow:inset 0 0 0 3px rgba(233,210,154,.35),
      inset 0 18px 34px rgba(255,255,255,.14), inset 0 -26px 40px rgba(0,0,0,.5);
    padding:44px 34px 52px;min-height:392px}
  .vidro::after{content:"";position:absolute;inset:-30% -10%;pointer-events:none;
    background:linear-gradient(112deg, transparent 42%,
      rgba(255,252,238,.20) 50%, transparent 58%);
    transform:translateX(-46%);transition:transform 1.1s ease}
  .espelho:hover .vidro::after{transform:translateX(46%)}
  .placa{display:inline-block;font-family:Verdana,sans-serif;font-size:13px;
    letter-spacing:3px;text-transform:uppercase;color:var(--tinta);
    background:linear-gradient(180deg,var(--ouro-claro),var(--ouro));
    border:1px solid var(--ouro-escuro);border-radius:999px;
    padding:4px 18px 5px;margin-bottom:12px;
    box-shadow:0 2px 6px rgba(0,0,0,.4)}
  .vidro label{display:block;font-family:Verdana,sans-serif;font-size:11px;
    color:#b9cec0;margin-bottom:6px}
  textarea{width:100%;height:252px;resize:vertical;border:none;outline:none;
    background:rgba(8,22,20,.55);color:#dcead9;border-radius:16px;
    padding:12px 14px;font-family:'DejaVu Sans Mono',Consolas,monospace;
    font-size:12px;line-height:1.55;
    box-shadow:inset 0 2px 10px rgba(0,0,0,.6)}
  textarea:focus{box-shadow:inset 0 2px 10px rgba(0,0,0,.6),
    0 0 0 2px var(--ouro-claro)}
  .selo{font-family:Verdana,sans-serif;font-size:12px;color:var(--creme-suave);
    margin-top:10px;min-height:16px}
  .selo b{color:var(--ouro-claro)}
  .controles{text-align:center;margin:26px 0 6px}
  .controles label{font-family:Verdana,sans-serif;font-size:12px;
    color:#b9cec0;display:block;margin-bottom:6px}
  .controles input{width:min(560px,92%);padding:9px 14px;border-radius:999px;
    border:1px solid var(--ouro-escuro);background:rgba(8,22,20,.6);
    color:var(--creme);font-family:'DejaVu Sans Mono',monospace;font-size:13px;
    text-align:center}
  .botoes{margin-top:16px;display:flex;gap:12px;justify-content:center;flex-wrap:wrap}
  button{font-family:Georgia,serif;font-size:16px;cursor:pointer;
    border-radius:999px;padding:10px 26px;border:1px solid var(--ouro-escuro);
    background:linear-gradient(180deg,var(--ouro-claro),var(--ouro));
    color:var(--tinta);box-shadow:0 4px 12px rgba(0,0,0,.45)}
  button:hover{filter:brightness(1.07)}
  button.secundario{background:transparent;color:var(--ouro-claro)}
  .resultado{margin:30px auto 0;max-width:980px}
  .resumo{text-align:center;font-size:19px}
  .resumo .indice{font-size:34px;color:var(--ouro-claro)}
  .contagens{display:flex;gap:10px;flex-wrap:wrap;justify-content:center;
    margin:14px 0 4px;font-family:Verdana,sans-serif;font-size:12px}
  .contagens span{border:1px solid rgba(233,210,154,.4);border-radius:999px;
    padding:5px 13px;background:rgba(8,22,20,.45)}
  table{width:100%;border-collapse:collapse;margin:20px 0 8px;
    font-family:Verdana,sans-serif;font-size:13px;
    background:rgba(8,22,20,.5);border:1px solid rgba(233,210,154,.35);
    border-radius:14px;overflow:hidden}
  th,td{padding:9px 12px;text-align:left;border-bottom:1px solid rgba(233,210,154,.14)}
  th{color:var(--ouro-claro);letter-spacing:1px;font-size:11px;text-transform:uppercase}
  td.chave{font-family:'DejaVu Sans Mono',monospace;color:var(--creme)}
  td.hash{font-family:'DejaVu Sans Mono',monospace;color:#b9cec0}
  .ausente{color:var(--grave);font-style:italic}
  .vazia{color:var(--alerta);font-style:italic}
  .situacao{white-space:nowrap}
  .st-alinhada{color:var(--bom)} .st-esperada{color:#a9c6a4}
  .st-divergente{color:var(--ruim)} .st-faltando{color:var(--grave)}
  .st-vazia,.st-placeholder{color:var(--alerta)}
  .st-segredo_repetido{color:#e79ac2}
  .erro{color:var(--grave);text-align:center;font-family:Verdana,sans-serif}
  .nota{font-family:Verdana,sans-serif;font-size:12px;color:#9db8ab;
    text-align:center;margin:10px 0 0}
  .piso{margin-top:44px;padding:6px 0 34px;text-align:center;
    background:
      repeating-linear-gradient(90deg, rgba(0,0,0,.35) 0 2px, transparent 2px 118px),
      linear-gradient(180deg,#3a2a1c 0%,#241a11 100%);
    border-top:6px solid var(--lambril);
    box-shadow:0 -3px 0 rgba(233,210,154,.25)}
  .reflexo-titulo{font-size:40px;letter-spacing:3px;color:rgba(239,228,200,.30);
    transform:scaleY(-1);line-height:1.05;user-select:none}
  .piso p{font-family:Verdana,sans-serif;font-size:12px;color:#a68f6d;margin:10px 0 0}
  @media (max-width:900px){.espelhos{grid-template-columns:1fr;max-width:440px;
    margin-left:auto;margin-right:auto} h1{font-size:34px}}
  @media (prefers-reduced-motion:reduce){.vidro::after{transition:none}}
</style>
</head>
<body>
<div class="sala">
  <header>
    <div class="lustre" aria-hidden="true">✦ ✦ ✦</div>
    <h1><span class="num">ARA 457</span> · Espelho</h1>
    <p class="slogan">Três ambientes, um só reflexo.</p>
    <p class="aviso-local">100% local, em 127.0.0.1 — os valores colados aqui
      nunca são exibidos de volta: só nomes, estados e hashes curtos.</p>
  </header>

  <main>
    <section class="espelhos" aria-label="Configurações dos três ambientes">
      <div class="espelho">
        <div class="moldura"><div class="vidro">
          <span class="placa">dev</span>
          <label for="cfg-dev">configuração de desenvolvimento (.env, JSON, INI ou YAML)</label>
          <textarea id="cfg-dev" spellcheck="false">__DEV__</textarea>
        </div></div>
        <p class="selo" id="selo-dev"></p>
      </div>
      <div class="espelho">
        <div class="moldura"><div class="vidro">
          <span class="placa">staging</span>
          <label for="cfg-staging">configuração de homologação</label>
          <textarea id="cfg-staging" spellcheck="false">__STAGING__</textarea>
        </div></div>
        <p class="selo" id="selo-staging"></p>
      </div>
      <div class="espelho">
        <div class="moldura"><div class="vidro">
          <span class="placa">prod</span>
          <label for="cfg-prod">configuração de produção</label>
          <textarea id="cfg-prod" spellcheck="false">__PROD__</textarea>
        </div></div>
        <p class="selo" id="selo-prod"></p>
      </div>
    </section>

    <section class="controles">
      <label for="esperadas">diferenças esperadas (chaves separadas por vírgula —
        URL, host e afins que devem mesmo mudar)</label>
      <input id="esperadas" type="text" value="__ESPERADAS__" spellcheck="false">
      <div class="botoes">
        <button id="comparar" type="button">Olhar os reflexos</button>
        <button id="restaurar" type="button" class="secundario">Restaurar o exemplo</button>
        <button id="limpar" type="button" class="secundario">Limpar os espelhos</button>
      </div>
    </section>

    <section class="resultado" id="resultado" aria-live="polite"></section>
  </main>
</div>

<footer class="piso">
  <div class="reflexo-titulo" aria-hidden="true">ARA 457 · Espelho</div>
  <p>ARA 457 Espelho · detector local de ambientes divergentes ·
     nenhum valor sai desta máquina</p>
</footer>

<script>
"use strict";
const NOMES = ["dev", "staging", "prod"];
const EXEMPLO = {
  dev: document.getElementById("cfg-dev").value,
  staging: document.getElementById("cfg-staging").value,
  prod: document.getElementById("cfg-prod").value,
  esperadas: document.getElementById("esperadas").value
};
const ROTULOS = {
  alinhada: "alinhada", esperada: "diferença esperada",
  divergente: "divergente", faltando: "faltando",
  vazia: "vazia", placeholder: "placeholder",
  segredo_repetido: "segredo repetido"
};
function el(tag, texto, classe) {
  const n = document.createElement(tag);
  if (texto !== undefined) n.textContent = texto;
  if (classe) n.className = classe;
  return n;
}
async function comparar() {
  const caixa = document.getElementById("resultado");
  caixa.replaceChildren(el("p", "Polindo os espelhos…", "nota"));
  const ambientes = {};
  for (const nome of NOMES) {
    ambientes[nome] = document.getElementById("cfg-" + nome).value;
  }
  const esperadas = document.getElementById("esperadas").value
    .split(",").map(s => s.trim()).filter(Boolean);
  let resposta, dados;
  try {
    resposta = await fetch("/api/comparar", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ambientes: ambientes, esperadas: esperadas})
    });
    dados = await resposta.json();
  } catch (e) {
    caixa.replaceChildren(el("p", "Não consegui falar com a API local.", "erro"));
    return;
  }
  if (!resposta.ok) {
    caixa.replaceChildren(el("p", dados.erro || "Entrada inválida.", "erro"));
    return;
  }
  mostrar(dados);
}
function mostrar(dados) {
  const caixa = document.getElementById("resultado");
  caixa.replaceChildren();
  const r = dados.resumo;
  const resumo = el("p", "", "resumo");
  resumo.append("Índice de reflexo ");
  resumo.append(el("span", String(r.indice_reflexo).replace(".", ",") + "%", "indice"));
  resumo.append(" · " + r.total_chaves + " chaves · " +
    r.problemas + " problema(s)");
  caixa.append(resumo);
  const contagens = el("div", "", "contagens");
  for (const status of Object.keys(ROTULOS)) {
    const n = r.por_status[status];
    if (n) contagens.append(el("span", ROTULOS[status] + ": " + n));
  }
  caixa.append(contagens);
  for (const nome of NOMES) {
    const selo = document.getElementById("selo-" + nome);
    selo.replaceChildren();
    selo.append(el("b", String(r.chaves_por_ambiente[nome] || 0)));
    selo.append(" chaves neste espelho");
  }
  const tabela = el("table");
  const cab = el("tr");
  cab.append(el("th", "chave"));
  for (const nome of dados.ambientes) cab.append(el("th", nome));
  cab.append(el("th", "situação"));
  tabela.append(cab);
  for (const reflexo of dados.reflexos) {
    const linha = el("tr");
    linha.append(el("td", reflexo.chave, "chave"));
    for (const nome of dados.ambientes) {
      const info = reflexo.ambientes[nome];
      if (info.estado === "ausente") linha.append(el("td", "ausente", "ausente"));
      else if (info.estado === "vazia") linha.append(el("td", "vazia", "vazia"));
      else linha.append(el("td", "#" + info.hash, "hash"));
    }
    let rotulo = ROTULOS[reflexo.status] || reflexo.status;
    if (reflexo.tipos_diferentes) rotulo += " · tipos diferentes";
    linha.append(el("td", rotulo, "situacao st-" + reflexo.status));
    tabela.append(linha);
  }
  caixa.append(tabela);
  caixa.append(el("p",
    "Hashes iguais = mesmo valor. Nenhum valor é exibido, nem aqui nem na API.",
    "nota"));
}
document.getElementById("comparar").addEventListener("click", comparar);
document.getElementById("restaurar").addEventListener("click", () => {
  for (const nome of NOMES) {
    document.getElementById("cfg-" + nome).value = EXEMPLO[nome];
  }
  document.getElementById("esperadas").value = EXEMPLO.esperadas;
  comparar();
});
document.getElementById("limpar").addEventListener("click", () => {
  for (const nome of NOMES) {
    document.getElementById("cfg-" + nome).value = "";
    document.getElementById("selo-" + nome).replaceChildren();
  }
  document.getElementById("resultado").replaceChildren();
});
comparar();
</script>
</body>
</html>
"""

PAGINA = (
    _MODELO
    .replace("__DEV__", html.escape(EXEMPLO["dev"]))
    .replace("__STAGING__", html.escape(EXEMPLO["staging"]))
    .replace("__PROD__", html.escape(EXEMPLO["prod"]))
    .replace("__ESPERADAS__", html.escape(", ".join(ESPERADAS_EXEMPLO)))
)
