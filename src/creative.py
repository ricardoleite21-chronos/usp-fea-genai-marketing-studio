"""Create approved PNG/SVG assets using a local, bounded SVG renderer."""

import base64
from html import escape
from pathlib import Path
from textwrap import wrap

from resvg_py import svg_to_bytes

ROOT = Path(__file__).resolve().parents[1]
PHOTO = ROOT / "docs" / "assets" / "creative-background.png"


def _wrap(text, size, width):
    # Conservative width estimation: break long tokens and keep margins.
    return wrap(
        text,
        width=max(1, int(width / (size * 0.69))),
        break_long_words=True,
        break_on_hyphens=False,
    )


def render_svg(record):
    if record["status"] != "APPROVED":
        raise ValueError("A exportação de peças exige aprovação humana.")
    channel = record["brief"]["channel"]
    width, height = (1080, 1080) if channel == "Instagram" else (1200, 675)
    margin = 68
    background = ""
    if PHOTO.is_file():
        encoded = base64.b64encode(PHOTO.read_bytes()).decode("ascii")
        background = (
            f'<image href="data:image/png;base64,{encoded}" width="{width}" height="{height}" '
            'preserveAspectRatio="xMidYMid slice"/>'
        )
    headline = record["content"]["headline"]
    size = 58 if height == 675 else 65
    max_width = width - 2 * margin if height == 1080 else int(width * 0.72)
    lines = _wrap(headline, size, max_width)
    while len(lines) * (size + 12) > height - 315 and size > 24:
        size -= 3
        lines = _wrap(headline, size, max_width)
    headings = "".join(
        f'<text x="{margin}" y="{160 + size + i * (size + 12)}" font-size="{size}" '
        f'font-weight="700" fill="#ffffff">{escape(line)}</text>'
        for i, line in enumerate(lines)
    )
    cta = record["content"]["cta"]
    cta_size = 31
    while len(cta) * cta_size * 0.69 > width - 2 * margin - 54 and cta_size > 12:
        cta_size -= 1
    return f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<title>Trilha Dados — campanha fictícia</title>
<defs><linearGradient id="shade" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="#071b2a" stop-opacity=".91"/><stop offset="1" stop-color="#071b2a" stop-opacity=".42"/></linearGradient></defs>
<rect width="{width}" height="{height}" fill="#102b3c"/>{background}
<rect width="{width}" height="{height}" fill="url(#shade)"/>
<g font-family="DejaVu Sans, sans-serif">
<rect x="{margin}" y="{margin}" width="16" height="42" fill="#65D9C7"/>
<text x="{margin + 31}" y="{margin + 30}" font-size="27" fill="#C5F1EA">TRILHA DADOS</text>
{headings}
<rect x="{margin}" y="{height - 148}" width="{width - 2 * margin}" height="83" rx="18" fill="#EDF9F5"/>
<text x="{margin + 25}" y="{height - 100}" font-size="{cta_size}" fill="#123545">{escape(cta)}</text>
<text x="{margin}" y="{height - 27}" font-size="18" fill="#D1E8E5">CAMPANHA FICTÍCIA • PORTFÓLIO EDUCACIONAL</text>
</g></svg>'''


def render_card(record):
    # SVG is assembled only from bounded escaped text and a checked-in background.
    # No user-supplied SVG or external resource URLs are accepted.
    return svg_to_bytes(
        svg_string=render_svg(record), font_family="DejaVu Sans", max_depth=32
    )
