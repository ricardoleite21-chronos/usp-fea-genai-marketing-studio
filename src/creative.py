"""Compose an original downloadable PNG; no publication or external network."""
import io
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
PHOTO = ROOT / "docs" / "assets" / "creative-background.png"


def _font(size):
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def _wrap(draw, text, font, max_width):
    lines, line = [], ""
    for word in text.split():
        # Hard-wrap unusually long words, keeping layout within the card.
        while draw.textlength(word, font=font) > max_width:
            cut = 1
            while cut < len(word) and draw.textlength(word[:cut+1], font=font) <= max_width:
                cut += 1
            if line:
                lines.append(line)
                line = ""
            lines.append(word[:cut])
            word = word[cut:]
        candidate = (line + " " + word).strip()
        if draw.textlength(candidate, font=font) > max_width and line:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines


def render_card(record):
    if record["status"] != "APPROVED":
        raise ValueError("A exportação de peças exige aprovação humana.")
    channel = record["brief"]["channel"]
    width, height = (1080, 1080) if channel == "Instagram" else (1200, 675)
    img = Image.new("RGB", (width, height), "#102B3C")
    if PHOTO.is_file():
        bg = ImageOps.fit(Image.open(PHOTO).convert("RGB"), (width, height))
        overlay = Image.new("RGBA", (width, height), (7, 27, 42, 0))
        od = ImageDraw.Draw(overlay)
        for x in range(width):
            opacity = int(230 - 150*x/width)
            od.line((x, 0, x, height), fill=(7,27,42,opacity))
        img = Image.alpha_composite(bg.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)
    margin = 68
    draw.rectangle((margin, margin, margin+16, margin+42), fill="#65D9C7")
    draw.text((margin+31, margin+2), "TRILHA DADOS", font=_font(27), fill="#C5F1EA")
    headline = record["content"]["headline"]
    fs = 58 if height == 675 else 65
    max_width = width - 2*margin if height == 1080 else int(width*.72)
    while fs >= 24:
        font = _font(fs)
        lines = _wrap(draw, headline, font, max_width)
        if len(lines)*(fs+12) <= height-315:
            break
        fs -= 3
    y = 160
    for line in lines:
        draw.text((margin,y),line,font=font,fill="white")
        y += fs+12
    # CTA in footer on solid dark field.
    draw.rounded_rectangle((margin,height-148,width-margin,height-65), radius=18, fill="#EDF9F5")
    cta = record["content"]["cta"]
    sz=31
    while draw.textlength(cta,font=_font(sz)) > width-2*margin-54 and sz>12:
        sz-=1
    draw.text((margin+25,height-122),cta,font=_font(sz),fill="#123545")
    draw.text((margin,height-47),"CAMPANHA FICTÍCIA • PORTFÓLIO EDUCACIONAL",font=_font(18),fill="#D1E8E5")
    stream = io.BytesIO()
    img.save(stream,format="PNG")
    return stream.getvalue()
