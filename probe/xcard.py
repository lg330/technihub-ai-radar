"""rAIdar by TechniHub - share card images for X posts (1200x675, PNG). Needs Pillow (installed in the workflow).

Same look as the site's "Image" buttons on the front page: dark background, a coloured bar, the label in capitals,
one big number, a short line and the source, with the rAIdar name and address at the bottom.
card = {"k": label, "big": big number or word, "l": line, "s": source, "red": bool}"""
import datetime as dt, io
from pathlib import Path

W, H = 1200, 675
FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
FONTS_REG = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"]


def _font(size, bold=True):
    from PIL import ImageFont
    for p in (FONTS if bold else FONTS_REG):
        if Path(p).exists(): return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _wrap(draw, text, font, width, max_lines):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= width: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]; lines[-1] = lines[-1].rstrip(".,;") + "…"
    return lines


def render(card, now=None):
    """PNG bytes for one card."""
    from PIL import Image, ImageDraw
    now = now or dt.datetime.now(dt.timezone.utc)
    red = card.get("red")
    acc = (255, 107, 107) if red else (125, 211, 252)
    im = Image.new("RGB", (W, H), (15, 17, 21)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 14, H], fill=acc)
    d.text((70, 70), str(card.get("k", "")).upper(), font=_font(32), fill=(163, 163, 163))
    big = str(card.get("big", ""))
    size = 190
    while size > 60 and d.textlength(big, font=_font(size)) > W - 140: size -= 10
    d.text((64, 120), big, font=_font(size), fill=acc if red else (245, 245, 242))
    y = 120 + size + 40
    for ln in _wrap(d, card.get("l", ""), _font(42, False), W - 140, 3):
        d.text((70, y), ln, font=_font(42, False), fill=(245, 245, 242)); y += 54
    d.text((70, H - 105), f"{card.get('s', '')} · {now.day} {now.strftime('%b %Y')}", font=_font(26, False), fill=(163, 163, 163))
    d.text((70, H - 62), "rAIdar · the state of AI, live · radar.technihub.net", font=_font(30), fill=(125, 211, 252))
    buf = io.BytesIO(); im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import xhighlights
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/cards"); out.mkdir(exist_ok=True)
    for k in xhighlights.ORDER:
        b = xhighlights.build(k)
        if b: (out / f"{k}.png").write_bytes(render(b[1])); print("wrote", out / f"{k}.png")
