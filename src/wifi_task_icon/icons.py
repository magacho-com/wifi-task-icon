"""Generates the SVG tray icons (signal bars x quality colour)."""

from pathlib import Path

COLORS = {"green": "#2ecc71", "yellow": "#f1c40f", "red": "#e74c3c", "gray": "#95a5a6"}


def generate_icons(dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    for color, hexa in COLORS.items():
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
            (dest / f"wti-{color}-{n}.svg").write_text(svg)


def icon(dest: Path, color: str, n: int) -> str:
    return str(dest / f"wti-{color}-{n}.svg")
