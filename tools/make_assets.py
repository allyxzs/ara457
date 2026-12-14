#!/usr/bin/env python3
"""Gera assets/print.png e assets/demo.gif (820×460) com PIL.

Desenha a sala de espelhos da interface: parede verde-escura, três
molduras ovais douradas (dev, staging, prod) com linhas de chaves e
hashes, rachadura onde o reflexo diverge e piso de tábuas com o título
refletido. No GIF o brilho atravessa os vidros e a rachadura aparece.
Determinístico: mesmos bytes a cada execução.
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
LARGURA, ALTURA = 820, 460

PAREDE = (20, 48, 45)
PAREDE2 = (14, 36, 34)
LAMBRIL = (27, 61, 57)
OURO = (201, 164, 92)
OURO_CLARO = (233, 210, 154)
OURO_ESCURO = (138, 109, 53)
VIDRO = (39, 75, 71)
VIDRO_CLARO = (58, 106, 99)
CREME = (239, 228, 200)
CREME_SUAVE = (207, 195, 164)
TINTA = (16, 32, 31)
BOM = (127, 185, 142)
RUIM = (224, 120, 86)
ALERTA = (227, 185, 89)
GRAVE = (217, 106, 126)
PISO = (46, 34, 22)
PISO2 = (30, 22, 15)

SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
SERIF_I = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONO_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"


def fonte(caminho, tamanho):
    return ImageFont.truetype(caminho, tamanho)


# (chave, cor do ponto em dev/staging/prod) — resumo visual do exemplo
LINHAS = [
    ("APP_NAME", (BOM, BOM, BOM)),
    ("PORT", (RUIM, RUIM, RUIM)),
    ("DEBUG", (RUIM, RUIM, RUIM)),
    ("API_KEY", (RUIM, RUIM, RUIM)),
    ("SMTP_HOST", (BOM, BOM, GRAVE)),
    ("SENTRY_DSN", (BOM, ALERTA, BOM)),
    ("SESSION_SECRET", (GRAVE, GRAVE, GRAVE)),
]
ESPELHOS = [(168, "dev", "16 chaves"), (410, "staging", "14 chaves"),
            (652, "prod", "14 chaves")]
CY, RX, RY = 246, 118, 142


def _espelho(img, cx, rotulo, selo, indice, brilho_x, rachadura, destaque):
    d = ImageDraw.Draw(img, "RGBA")
    # sombra e moldura dourada em camadas
    d.ellipse([cx - RX - 4, CY - RY + 10, cx + RX + 8, CY + RY + 16],
              fill=(0, 0, 0, 110))
    d.ellipse([cx - RX, CY - RY, cx + RX, CY + RY], fill=OURO_ESCURO)
    d.ellipse([cx - RX + 5, CY - RY + 5, cx + RX - 5, CY + RY - 5],
              fill=OURO)
    d.ellipse([cx - RX + 11, CY - RY + 9, cx + RX - 13, CY + RY - 15],
              fill=OURO_CLARO)
    # vidro com degradê vertical
    vidro = Image.new("RGB", (2 * RX - 24, 2 * RY - 24), VIDRO)
    dv = ImageDraw.Draw(vidro)
    for y in range(vidro.height):
        t = y / vidro.height
        cor = tuple(int(VIDRO_CLARO[i] + (26 - VIDRO_CLARO[i]) * t)
                    if i == 0 else int(VIDRO_CLARO[i] + (40 - VIDRO_CLARO[i]) * t)
                    for i in range(3))
        dv.line([(0, y), (vidro.width, y)], fill=cor)
    # brilho diagonal que atravessa o vidro
    for k in range(46):
        x = brilho_x + k
        dv.line([(x, vidro.height), (x + 90, 0)],
                fill=(255, 252, 238, max(0, 60 - abs(k - 23) * 3)))
    mascara = Image.new("L", vidro.size, 0)
    ImageDraw.Draw(mascara).ellipse([0, 0, vidro.width - 1, vidro.height - 1],
                                    fill=255)
    img.paste(vidro, (cx - RX + 12, CY - RY + 12), mascara)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([cx - RX + 12, CY - RY + 12, cx + RX - 12, CY + RY - 12],
              outline=(233, 210, 154, 120), width=2)
    # estrela de quatro pontas no topo da moldura (desenhada, sem glifo)
    sx, sy = cx, CY - RY - 18
    d.polygon([(sx, sy - 11), (sx + 3, sy - 3), (sx + 11, sy),
               (sx + 3, sy + 3), (sx, sy + 11), (sx - 3, sy + 3),
               (sx - 11, sy), (sx - 3, sy - 3)], fill=OURO_CLARO)
    # placa com o nome do ambiente
    f_placa = fonte(MONO_B, 15)
    largura_placa = d.textlength(rotulo.upper(), font=f_placa) + 34
    d.rounded_rectangle([cx - largura_placa / 2, CY - RY + 30,
                         cx + largura_placa / 2, CY - RY + 58],
                        radius=14, fill=OURO_CLARO, outline=OURO_ESCURO)
    d.text((cx, CY - RY + 44), rotulo.upper(), font=f_placa, fill=TINTA,
           anchor="mm")
    # linhas de chaves com ponto de situação e hash fingido (só bolinhas)
    f_chave = fonte(MONO, 11)
    y = CY - 58
    for i, (chave, cores) in enumerate(LINHAS):
        if i == destaque:
            d.rounded_rectangle([cx - 88, y - 9, cx + 88, y + 9], radius=8,
                                fill=(255, 252, 238, 42))
        d.ellipse([cx - 84, y - 4, cx - 76, y + 4], fill=cores[indice])
        d.text((cx - 70, y), chave, font=f_chave, fill=CREME, anchor="lm")
        d.text((cx + 84, y), "#••••", font=f_chave,
               fill=(185, 206, 192), anchor="rm")
        y += 24
    d.text((cx, CY + RY - 34), selo, font=fonte(SERIF_I, 14),
           fill=CREME_SUAVE, anchor="mm")
    # rachadura: polilinha a partir do canto superior do vidro
    if rachadura > 0:
        pontos = [(cx + 52, CY - RY + 40), (cx + 34, CY - 70),
                  (cx + 58, CY - 28), (cx + 30, CY + 22),
                  (cx + 52, CY + 70), (cx + 36, CY + 108)]
        visiveis = pontos[:1 + rachadura]
        if len(visiveis) > 1:
            d.line(visiveis, fill=(240, 248, 244, 210), width=2)
            for px, py in visiveis[1:]:
                d.line([(px, py), (px + 22, py + 12)],
                       fill=(240, 248, 244, 140), width=1)


def cena(quadro: int, total: int) -> Image.Image:
    img = Image.new("RGB", (LARGURA, ALTURA), PAREDE)
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(ALTURA):
        t = y / ALTURA
        cor = tuple(int(PAREDE[i] + (PAREDE2[i] - PAREDE[i]) * t)
                    for i in range(3))
        d.line([(0, y), (LARGURA, y)], fill=cor)
    # papel de parede: losangos discretos
    for gx in range(0, LARGURA + 64, 64):
        for gy in range(0, 400, 64):
            d.polygon([(gx, gy + 18), (gx + 18, gy + 36), (gx, gy + 54),
                       (gx - 18, gy + 36)], outline=(233, 210, 154, 26))
    # lustre e título
    for sx in (356, 410, 464):
        d.polygon([(sx, 17), (sx + 2.5, 23.5), (sx + 9, 26),
                   (sx + 2.5, 28.5), (sx, 35), (sx - 2.5, 28.5),
                   (sx - 9, 26), (sx - 2.5, 23.5)], fill=OURO_CLARO)
    d.text((410, 56), "ARA 457 · Espelho", font=fonte(SERIF_B, 34),
           fill=CREME, anchor="mm")
    d.text((410, 86), "Três ambientes, um só reflexo.",
           font=fonte(SERIF_I, 16), fill=CREME_SUAVE, anchor="mm")
    # lambril e piso de tábuas
    d.rectangle([0, 398, LARGURA, 406], fill=LAMBRIL)
    d.line([(0, 398), (LARGURA, 398)], fill=(233, 210, 154, 90), width=2)
    for y in range(406, ALTURA):
        t = (y - 406) / (ALTURA - 406)
        cor = tuple(int(PISO[i] + (PISO2[i] - PISO[i]) * t) for i in range(3))
        d.line([(0, y), (LARGURA, y)], fill=cor)
    for x in range(-80, LARGURA + 80, 118):
        d.line([(x, 406), (x - 26, ALTURA)], fill=(0, 0, 0, 120), width=2)
    # reflexo do título no piso (invertido e apagado)
    reflexo = Image.new("RGBA", (420, 44), (0, 0, 0, 0))
    ImageDraw.Draw(reflexo).text((210, 22), "ARA 457 · Espelho",
                                 font=fonte(SERIF_B, 30),
                                 fill=(239, 228, 200, 74), anchor="mm")
    img.paste(reflexo.transpose(Image.FLIP_TOP_BOTTOM), (200, 408), reflexo)
    # espelhos: brilho anda, rachadura surge no staging/prod, destaque desce
    progresso = quadro / max(total - 1, 1)
    brilho_x = int(-160 + progresso * 420)
    rachadura = 0 if progresso < 0.35 else min(
        5, 1 + int((progresso - 0.35) / 0.13))
    destaque = min(len(LINHAS) - 1, int(progresso * len(LINHAS)))
    for indice, (cx, rotulo, selo) in enumerate(ESPELHOS):
        _espelho(img, cx, rotulo, selo, indice,
                 brilho_x - indice * 26,
                 rachadura if indice > 0 else 0, destaque)
    # faixa de resumo sobre o piso
    d = ImageDraw.Draw(img, "RGBA")
    if progresso >= 0.55:
        texto_resumo = ("16 chaves · 11 problemas · índice de reflexo 31,2% · "
                        "só nomes e hashes, nenhum valor")
        f = fonte(MONO, 13)
        largura = d.textlength(texto_resumo, font=f) + 36
        d.rounded_rectangle([(LARGURA - largura) / 2, 420,
                             (LARGURA + largura) / 2, 448], radius=14,
                            fill=(8, 22, 20, 215),
                            outline=(201, 164, 92, 200))
        d.text((410, 434), texto_resumo, font=f, fill=CREME, anchor="mm")
    return img


def main() -> None:
    total = 16
    quadros = [cena(i, total) for i in range(total)]
    quadros[-1].save(RAIZ / "assets" / "print.png")
    quadros[0].save(
        RAIZ / "assets" / "demo.gif", save_all=True,
        append_images=quadros[1:], duration=150, loop=0, optimize=True)
    print("assets/print.png e assets/demo.gif gerados (820×460)")


if __name__ == "__main__":
    main()
