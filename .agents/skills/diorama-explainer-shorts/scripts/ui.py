"""Text overlays: cream label chip, karaoke word captions, clock chip."""
import glob
import math
import os
import subprocess
from PIL import Image, ImageDraw, ImageFont

NAVY = (18, 22, 58)
YELLOW = (255, 214, 48)
WHITE = (255, 255, 255)
CREAM = (252, 240, 204)
DARK = (38, 30, 26)

_FONT_PATH = None
_font_cache = {}


def find_font(user_path=None):
    """Montserrat if we can find it (variable or static), else DejaVu Sans Bold."""
    global _FONT_PATH
    if user_path:
        _FONT_PATH = user_path
        return _FONT_PATH
    if _FONT_PATH:
        return _FONT_PATH
    cands = []
    if os.environ.get("DIORAMA_FONT"):
        cands.append(os.environ["DIORAMA_FONT"])
    here = os.path.dirname(os.path.abspath(__file__))
    cands += sorted(glob.glob(os.path.join(here, "..", "assets", "fonts", "*.ttf")))
    try:
        out = subprocess.run(["fc-match", "-f", "%{file}", "Montserrat:weight=800"], capture_output=True, text=True).stdout
        if out and "ontserrat" in out:
            cands.append(out)
    except Exception:
        pass
    cands += glob.glob("/usr/share/fonts/**/Montserrat*.ttf", recursive=True)
    cands += ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
    for c in cands:
        if c and os.path.exists(c) and "Italic" not in os.path.basename(c):
            _FONT_PATH = c
            return c
    _FONT_PATH = ""
    return _FONT_PATH


def load_font(size, weight=800):
    key = (size, weight)
    if key in _font_cache:
        return _font_cache[key]
    path = find_font()
    try:
        f = ImageFont.truetype(path, size)
    except Exception:
        f = ImageFont.load_default()
        _font_cache[key] = f
        return f
    try:
        f.set_variation_by_axes([weight])      # variable fonts only
    except Exception:
        pass
    _font_cache[key] = f
    return f


_cap_cache = {}


def caption_image(text, W, hl=False):
    """Crisp uppercase bold word with deep outline + soft shadow, baseline-aligned like ref2."""
    txt = str(text or "").strip().upper()
    key = (txt, W, hl)
    if key in _cap_cache:
        return _cap_cache[key]
    size = int(0.086 * W)
    while True:
        font = load_font(size, 800)
        sw = max(2, int(size * 0.12))
        tw = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(txt, font=font)
        if tw + 2 * sw <= 0.92 * W or size < 12:
            break
        size -= 2
    asc, desc = font.getmetrics()
    pad = sw + 5
    img = Image.new("RGBA", (int(tw) + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((pad + sw * 0.35, pad + asc + sw * 0.55), txt, font=font, anchor="ls", fill=(0, 0, 0, 125),
           stroke_width=sw, stroke_fill=(0, 0, 0, 125))
    d.text((pad, pad + asc), txt, font=font, anchor="ls", fill=(255, 208, 48) if hl else WHITE,
           stroke_width=sw, stroke_fill=(14, 16, 30))
    _cap_cache[key] = img
    return img


_chip_cache = {}


def _wrap_two_lines(text: str) -> list[str]:
    words = text.split()
    if len(words) < 2:
        return [text]
    best_split = 1
    best_diff = 10**9
    for k in range(1, len(words)):
        a = " ".join(words[:k])
        b = " ".join(words[k:])
        d = abs(len(a) - len(b))
        if d < best_diff:
            best_diff = d
            best_split = k
    return [" ".join(words[:best_split]), " ".join(words[best_split:])]


def chip_layout_metrics(text, W, small=False):
    """Compute exact cream chip geometry ensuring zero truncation, >=24px total pad (>=12px/side), min 14px font, and 2-line wrap if needed."""
    s = W / 480.0
    base_size = int((13 if small else 18.5) * s)
    min_size = max(10 if small else 14, int((10 if small else 14) * (W / 1080.0)))
    max_box_w = int(0.88 * W)
    padx = max(12, int(14 * s))
    pady = max(8, int(8 * s))
    draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    txt = str(text).strip().upper()
    lines = [txt]
    size = base_size

    while size >= min_size:
        font = load_font(size, 800)
        lw = max((int(math.ceil(draw.textlength(ln, font=font))) for ln in lines), default=0)
        if lw + 2 * padx <= max_box_w:
            break
        size -= 1

    font = load_font(max(min_size, size), 800)
    lw = max((int(math.ceil(draw.textlength(ln, font=font))) for ln in lines), default=0)
    if lw + 2 * padx > max_box_w and len(txt.split()) >= 2:
        lines = _wrap_two_lines(txt)
        size = base_size
        while size >= min_size:
            font = load_font(size, 800)
            lw = max((int(math.ceil(draw.textlength(ln, font=font))) for ln in lines), default=0)
            if lw + 2 * padx <= max_box_w:
                break
            size -= 1
        font = load_font(max(min_size, size), 800)
        lw = max((int(math.ceil(draw.textlength(ln, font=font))) for ln in lines), default=0)

    asc, desc = font.getmetrics()
    line_gap = max(2, int(3 * s))
    line_h = asc + desc
    box_w = min(max_box_w, lw + 2 * padx)
    box_h = len(lines) * line_h + max(0, len(lines) - 1) * line_gap + 2 * pady
    return {
        "lines": lines,
        "font_size": max(min_size, size),
        "font": font,
        "asc": asc,
        "desc": desc,
        "line_h": line_h,
        "line_gap": line_gap,
        "pad_x": padx,
        "pad_y": pady,
        "box_w": box_w,
        "box_h": box_h,
        "text_left": (box_w - lw) // 2,
        "text_right": (box_w + lw) // 2,
        "truncated": False,
    }


def chip_image(text, W, small=False):
    """Cream rounded chip with dark border + hard drop shadow, auto-shrinking (min 14px) and 2-line wrapping without truncation."""
    key = (text, W, small)
    if key in _chip_cache:
        return _chip_cache[key]
    import math
    s = W / 480.0
    m = chip_layout_metrics(text, W, small=small)
    sh = max(2, int(2.5 * s))
    w, h = m["box_w"], m["box_h"]
    img = Image.new("RGBA", (w + sh + 4, h + sh + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([sh, sh, sh + w, sh + h], radius=int(7 * s), fill=(14, 14, 22, 145))
    d.rounded_rectangle([0, 0, w, h], radius=int(7 * s), fill=CREAM, outline=DARK, width=max(2, int(2.0 * s)))
    font = m["font"]
    y_cur = m["pad_y"] + m["asc"]
    for ln in m["lines"]:
        tw = d.textlength(ln, font=font)
        d.text((int((w - tw) / 2), y_cur), ln, font=font, anchor="ls", fill=DARK)
        y_cur += m["line_h"] + m["line_gap"]
    _chip_cache[key] = img
    return img


def scaled(img, f):
    if abs(f - 1.0) < 0.01:
        return img
    return img.resize((max(1, int(img.width * f)), max(1, int(img.height * f))), Image.BILINEAR)


DEFAULT_WATERMARK = "Doyanbelajar1"
_wm_cache = {}


def watermark_image(text=DEFAULT_WATERMARK, W=1080):
    """Subtle small top-right corner channel watermark readable over bright or dark skies."""
    key = (text, W)
    if key in _wm_cache:
        return _wm_cache[key]
    s = W / 480.0
    size = max(10, int(11.5 * s))
    font = load_font(size, 700)
    tw = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(text, font=font)
    asc, desc = font.getmetrics()
    padx, pady = int(9 * s), int(4 * s)
    w, h = int(tw) + 2 * padx, asc + desc + 2 * pady
    img = Image.new("RGBA", (w + 4, h + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w, h], radius=int(5 * s), fill=(14, 16, 28, 115), outline=(255, 255, 255, 55), width=max(1, int(1.0 * s)))
    d.text((padx + 1, pady + asc + 1), text, font=font, anchor="ls", fill=(0, 0, 0, 140))
    d.text((padx, pady + asc), text, font=font, anchor="ls", fill=(252, 245, 224, 210))
    _wm_cache[key] = img
    return img


_cta_cache = {}


def outro_cta_image(channel=DEFAULT_WATERMARK, W=1080):
    """Compact animated end-of-video Like & Subscribe pill CTA sized safely for bottom-right safe zone (B-013)."""
    key = (channel, W)
    if key in _cta_cache:
        return _cta_cache[key]
    s = W / 480.0
    f_sub = load_font(max(10, int(9.8 * s)), 800)
    f_ch = load_font(max(8, int(8.2 * s)), 700)
    draw_tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    ch_label = f"@{channel}" if not str(channel).startswith("@") else str(channel)
    w_like = int(draw_tmp.textlength("LIKE", font=f_sub))
    w_sub = int(draw_tmp.textlength("SUBSCRIBE", font=f_sub))
    w_ch = int(draw_tmp.textlength(ch_label, font=f_ch))

    pad_x = int(9 * s)
    gap = int(7 * s)
    icon_sz = int(13 * s)
    btn_h = int(24 * s)
    top_row_w = (icon_sz + int(4 * s) + w_like + int(12 * s)) + gap + (w_sub + int(15 * s) + icon_sz)
    pill_w = max(top_row_w, w_ch + int(20 * s)) + 2 * pad_x
    pill_h = btn_h + int(20 * s)
    sh = int(4 * s)

    img = Image.new("RGBA", (pill_w + sh + 4, pill_h + sh + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([sh, sh, sh + pill_w, sh + pill_h], radius=int(9 * s), fill=(10, 12, 22, 195))
    d.rounded_rectangle([0, 0, pill_w, pill_h], radius=int(9 * s), fill=(24, 28, 52, 240), outline=CREAM, width=max(2, int(1.6 * s)))

    bx0, by0 = pad_x, int(6 * s)
    like_w = icon_sz + int(4 * s) + w_like + int(12 * s)
    d.rounded_rectangle([bx0, by0, bx0 + like_w, by0 + btn_h], radius=int(6 * s), fill=CREAM)
    tx, ty = bx0 + int(7 * s), by0 + int(6 * s)
    d.rectangle([tx, ty + int(4 * s), tx + int(3 * s), ty + int(11 * s)], fill=NAVY)
    d.polygon([
        (tx + int(4 * s), ty + int(4 * s)),
        (tx + int(7 * s), ty),
        (tx + int(9 * s), ty),
        (tx + int(8 * s), ty + int(4 * s)),
        (tx + int(12 * s), ty + int(4 * s)),
        (tx + int(11 * s), ty + int(11 * s)),
        (tx + int(4 * s), ty + int(11 * s)),
    ], fill=NAVY)
    d.text((tx + icon_sz + int(3 * s), by0 + int(17 * s)), "LIKE", font=f_sub, anchor="ls", fill=NAVY)

    sx0 = bx0 + like_w + gap
    sub_w = w_sub + int(15 * s) + icon_sz
    d.rounded_rectangle([sx0, by0, sx0 + sub_w, by0 + btn_h], radius=int(6 * s), fill=(224, 38, 38, 255))
    d.text((sx0 + int(8 * s), by0 + int(17 * s)), "SUBSCRIBE", font=f_sub, anchor="ls", fill=WHITE)
    bell_cx = sx0 + sub_w - int(10 * s)
    bell_cy = by0 + int(6 * s)
    d.polygon([
        (bell_cx, bell_cy),
        (bell_cx - int(4.5 * s), bell_cy + int(9 * s)),
        (bell_cx + int(4.5 * s), bell_cy + int(9 * s)),
    ], fill=YELLOW)
    d.ellipse([bell_cx - int(2 * s), bell_cy + int(8 * s), bell_cx + int(2 * s), bell_cy + int(12 * s)], fill=YELLOW)

    d.text((pill_w // 2, pill_h - int(4 * s)), ch_label, font=f_ch, anchor="ms", fill=YELLOW)
    _cta_cache[key] = img
    return img
