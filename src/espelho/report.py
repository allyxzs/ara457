"""Relatório em texto e gráfico SVG do Espelho (sem valores, só hashes)."""

from __future__ import annotations

import html

from .core import ORDEM_STATUS, STATUS_ROTULOS, Relatorio

SIMBOLOS = {
    "alinhada": "=",
    "esperada": "~",
    "divergente": "!",
    "faltando": "∅",
    "vazia": "○",
    "placeholder": "?",
    "segredo_repetido": "⚠",
}

CORES = {
    "alinhada": "#3f7d5c",
    "esperada": "#7a9e7e",
    "divergente": "#c2502e",
    "faltando": "#8e2f3c",
    "vazia": "#d9a441",
    "placeholder": "#b07d2b",
    "segredo_repetido": "#6d2e5a",
}


def _celula(info: dict) -> str:
    if info["estado"] == "ausente":
        return "ausente"
    if info["estado"] == "vazia":
        return "vazia"
    return "#" + info["hash"]


def texto(rel: Relatorio) -> str:
    r = rel.resumo
    linhas = []
    linhas.append("ARA 457 · Espelho — reflexos de " + " × ".join(rel.ambientes))
    linhas.append("=" * 72)
    linhas.append(
        f"{r['total_chaves']} chaves · {r['problemas']} problema(s) · "
        f"índice de reflexo {r['indice_reflexo']:.1f}%".replace(".", ","))
    por_amb = " · ".join(f"{n}: {r['chaves_por_ambiente'][n]} chaves"
                         for n in rel.ambientes)
    linhas.append(por_amb)
    linhas.append("")
    largura_chave = max([len(x.chave) for x in rel.reflexos] + [5])
    cabecalho = "  " + "CHAVE".ljust(largura_chave) + "  " + "  ".join(
        n.ljust(10) for n in rel.ambientes) + "  SITUAÇÃO"
    linhas.append(cabecalho)
    linhas.append("  " + "-" * (len(cabecalho) - 2))
    for reflexo in rel.reflexos:
        celulas = "  ".join(_celula(reflexo.por_ambiente[n]).ljust(10)
                            for n in rel.ambientes)
        marca = SIMBOLOS[reflexo.status]
        extra = " · tipos diferentes" if reflexo.tipos_diferentes else ""
        linhas.append(f"{marca} {reflexo.chave.ljust(largura_chave)}  "
                      f"{celulas}  {STATUS_ROTULOS[reflexo.status]}{extra}")
    linhas.append("")
    contagem = r["por_status"]
    partes = [f"{STATUS_ROTULOS[s]}: {contagem[s]}"
              for s in ORDEM_STATUS if contagem[s]]
    linhas.append("Resumo — " + " · ".join(partes))
    if rel.ignoradas:
        linhas.append("Ignoradas a pedido: " + ", ".join(rel.ignoradas))
    for nome, avisos in rel.avisos.items():
        for aviso in avisos:
            linhas.append(f"Aviso ({nome}): {aviso}")
    linhas.append("")
    linhas.append("Nenhum valor é exibido: só nomes, estados e hashes "
                  "curtos (#xxxxxxxx).")
    return "\n".join(linhas) + "\n"


def grafico_svg(rel: Relatorio) -> str:
    """Barras por situação, geradas do relatório (determinístico)."""
    contagem = rel.resumo["por_status"]
    itens = [(s, contagem[s]) for s in ORDEM_STATUS]
    maior = max([n for _, n in itens] + [1])
    largura, altura = 820, 460
    x0, largura_max = 300, 420
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" '
        f'height="{altura}" viewBox="0 0 {largura} {altura}" '
        f'role="img" aria-label="Gráfico do Espelho: chaves por situação">',
        "<title>ARA 457 Espelho — chaves por situação</title>",
        f'<rect width="{largura}" height="{altura}" fill="#10201f"/>',
        # molduras ovais decorativas dos três espelhos
    ]
    for cx, rotulo in ((150, "dev"), (410, "staging"), (670, "prod")):
        partes.append(
            f'<ellipse cx="{cx}" cy="86" rx="86" ry="58" fill="#1d3735" '
            f'stroke="#c9a45c" stroke-width="5"/>')
        partes.append(
            f'<ellipse cx="{cx}" cy="86" rx="72" ry="45" fill="#274b47" '
            f'stroke="#8a6d35" stroke-width="2"/>')
        partes.append(
            f'<text x="{cx}" y="94" text-anchor="middle" '
            f'font-family="Georgia, serif" font-size="22" fill="#e9dcc0">'
            f'{html.escape(rotulo)}</text>')
    indice = f"{rel.resumo['indice_reflexo']:.1f}".replace(".", ",")
    partes.append(
        f'<text x="410" y="182" text-anchor="middle" '
        f'font-family="Georgia, serif" font-size="24" fill="#e9dcc0">'
        f'Índice de reflexo: {indice}% · {rel.resumo["total_chaves"]} chaves'
        f'</text>')
    y = 214
    for status, n in itens:
        rotulo = STATUS_ROTULOS[status]
        barra = int(largura_max * n / maior) if n else 0
        partes.append(
            f'<text x="{x0 - 14}" y="{y + 16}" text-anchor="end" '
            f'font-family="Verdana, sans-serif" font-size="14" '
            f'fill="#cfd8cf">{html.escape(rotulo)}</text>')
        if barra:
            partes.append(
                f'<rect x="{x0}" y="{y}" width="{barra}" height="20" '
                f'rx="10" fill="{CORES[status]}"/>')
        partes.append(
            f'<text x="{x0 + barra + 10}" y="{y + 16}" '
            f'font-family="Verdana, sans-serif" font-size="14" '
            f'fill="#e9dcc0">{n}</text>')
        y += 33
    partes.append(
        '<text x="410" y="448" text-anchor="middle" '
        'font-family="Verdana, sans-serif" font-size="12" fill="#8fa89f">'
        'ARA 457 Espelho · só nomes e hashes curtos, nenhum valor'
        '</text>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"
