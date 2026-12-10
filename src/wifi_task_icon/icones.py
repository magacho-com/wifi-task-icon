"""Gera os ícones SVG (barras de sinal x cor de qualidade) usados na bandeja."""

from pathlib import Path

CORES = {"verde": "#2ecc71", "amarelo": "#f1c40f", "vermelho": "#e74c3c", "cinza": "#95a5a6"}


def gera_icones(destino: Path):
    destino.mkdir(parents=True, exist_ok=True)
    for cor, hexa in CORES.items():
        for n in range(5):
            rects = []
            for i in range(4):
                h = 5 + i * 4
                fill, op = (hexa, "1") if i < n else ("#7f8c8d", "0.35")
                rects.append(
                    f'<rect x="{2 + i * 5}" y="{20 - h}" width="4" height="{h}" '
                    f'rx="1" fill="{fill}" fill-opacity="{op}"/>'
                )
            svg = (
                '<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" '
                f'viewBox="0 0 22 22">{"".join(rects)}</svg>'
            )
            (destino / f"wti-{cor}-{n}.svg").write_text(svg)


def icone(destino: Path, cor: str, n: int) -> str:
    return str(destino / f"wti-{cor}-{n}.svg")
