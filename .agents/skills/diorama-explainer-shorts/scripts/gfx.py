"""Small drawing helpers shared by scenes.py and characters.py (Pillow only)."""
import numpy as np
from PIL import Image, ImageDraw


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(min(len(a), len(b))))


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c[:3])


class Local:
    """Draw in a local coordinate system: origin (ox, oy) in pixels, unit u pixels.
    +x right, +y DOWN (so things above the anchor have negative y)."""

    def __init__(self, draw, ox, oy, u):
        self.d, self.ox, self.oy, self.u = draw, ox, oy, u

    def P(self, x, y):
        return (self.ox + x * self.u, self.oy + y * self.u)

    def poly(self, pts, fill=None, outline=None, w=0.0):
        pp = [self.P(x, y) for x, y in pts]
        self.d.polygon(pp, fill=fill)
        if outline and w:
            self.d.line(pp + [pp[0]], fill=outline, width=max(1, int(w * self.u)), joint="curve")

    def rect(self, x0, y0, x1, y1, fill=None, outline=None, w=0.0, r=0.0):
        a, b = self.P(x0, y0), self.P(x1, y1)
        bb = [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]
        ww = max(1, int(w * self.u)) if (outline and w) else 0
        if r > 0:
            self.d.rounded_rectangle(bb, radius=r * self.u, fill=fill, outline=outline if ww else None, width=ww)
        else:
            self.d.rectangle(bb, fill=fill, outline=outline if ww else None, width=ww)

    def ellipse(self, cx, cy, rx, ry, fill=None, outline=None, w=0.0):
        a, b = self.P(cx - rx, cy - ry), self.P(cx + rx, cy + ry)
        ww = max(1, int(w * self.u)) if (outline and w) else 0
        self.d.ellipse([a[0], a[1], b[0], b[1]], fill=fill, outline=outline if ww else None, width=ww)

    def chord(self, cx, cy, rx, ry, start, end, fill):
        a, b = self.P(cx - rx, cy - ry), self.P(cx + rx, cy + ry)
        self.d.chord([a[0], a[1], b[0], b[1]], start, end, fill=fill)

    def pie(self, cx, cy, rx, ry, start, end, fill):
        a, b = self.P(cx - rx, cy - ry), self.P(cx + rx, cy + ry)
        self.d.pieslice([a[0], a[1], b[0], b[1]], start, end, fill=fill)

    def arc(self, cx, cy, rx, ry, start, end, fill, w):
        a, b = self.P(cx - rx, cy - ry), self.P(cx + rx, cy + ry)
        self.d.arc([a[0], a[1], b[0], b[1]], start, end, fill=fill, width=max(1, int(w * self.u)))

    def line(self, pts, fill, w):
        pp = [self.P(x, y) for x, y in pts]
        ww = max(1, int(w * self.u))
        self.d.line(pp, fill=fill, width=ww, joint="curve")
        r = ww / 2.0
        for (x, y) in (pp[0], pp[-1]):  # round caps
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


class Layer:
    """A big RGBA canvas. Stage coords: (0,0)-(1,1) is the visible frame at zoom 1;
    the canvas extends 15% beyond each edge so the camera can pan/zoom."""

    def __init__(self, W, H, Q, SS):
        self.W, self.H, self.Q, self.SS = W, H, Q, SS
        self.px = W * Q * SS          # pixels per stage-width
        self.py = H * Q * SS          # pixels per stage-height
        self.ar = W / H
        self.size = (int(round(1.3 * self.px)), int(round(1.3 * self.py)))
        self.img = Image.new("RGBA", self.size, (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def X(self, sx):
        return (sx + 0.15) * self.px

    def Y(self, sy):
        return (sy + 0.15) * self.py

    def pts(self, pts):
        return [(self.X(x), self.Y(y)) for x, y in pts]

    # --- stage-coordinate primitives -------------------------------------
    def poly(self, pts, fill, outline=None, w=0.0):
        pp = self.pts(pts)
        self.d.polygon(pp, fill=fill)
        if outline and w:
            self.d.line(pp + [pp[0]], fill=outline, width=max(1, int(w * self.px)), joint="curve")

    def rect(self, x0, y0, x1, y1, fill, outline=None, w=0.0, r=0.0):
        bb = [self.X(x0), self.Y(y0), self.X(x1), self.Y(y1)]
        ww = max(1, int(w * self.px)) if (outline and w) else 0
        if r > 0:
            self.d.rounded_rectangle(bb, radius=r * self.px, fill=fill, outline=outline if ww else None, width=ww)
        else:
            self.d.rectangle(bb, fill=fill, outline=outline if ww else None, width=ww)

    def circle(self, cx, cy, r_h, fill, outline=None, w=0.0):
        """Circle with radius given in stage-HEIGHT units."""
        rx = r_h / self.ar
        ww = max(1, int(w * self.px)) if (outline and w) else 0
        self.d.ellipse([self.X(cx - rx), self.Y(cy - r_h), self.X(cx + rx), self.Y(cy + r_h)],
                       fill=fill, outline=outline if ww else None, width=ww)

    def line(self, pts, fill, w):
        pp = self.pts(pts)
        ww = max(1, int(w * self.px))
        self.d.line(pp, fill=fill, width=ww, joint="curve")

    def local(self, x, y, w):
        """Local drawing space anchored at stage (x, y); unit = w stage-widths."""
        return Local(self.d, self.X(x), self.Y(y), w * self.px)

    def vgrad(self, y0, y1, c0, c1):
        top, bot = int(self.Y(y0)), int(self.Y(y1))
        n = max(1, bot - top)
        t = np.linspace(0, 1, n)
        arr = np.zeros((n, 1, 4), dtype=np.uint8)
        for i in range(3):
            arr[:, 0, i] = (c0[i] + (c1[i] - c0[i]) * t).astype(np.uint8)
        arr[:, 0, 3] = 255
        strip = Image.fromarray(arr, "RGBA").resize((self.size[0], n), Image.NEAREST)
        self.img.paste(strip, (0, top))

    def translucent_poly(self, pts, rgba):
        pp = self.pts(pts)
        xs, ys = [p[0] for p in pp], [p[1] for p in pp]
        x0, y0 = int(max(0, min(xs))), int(max(0, min(ys)))
        x1, y1 = int(min(self.size[0], max(xs))) + 1, int(min(self.size[1], max(ys))) + 1
        if x1 <= x0 or y1 <= y0:
            return
        ov = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        ImageDraw.Draw(ov).polygon([(x - x0, y - y0) for x, y in pp], fill=rgba)
        region = self.img.crop((x0, y0, x1, y1))
        self.img.paste(Image.alpha_composite(region, ov), (x0, y0))

    def translucent_circle(self, cx, cy, r_h, rgba):
        rx = r_h / self.ar
        x0, y0 = int(max(0, self.X(cx - rx))), int(max(0, self.Y(cy - r_h)))
        x1, y1 = int(min(self.size[0], self.X(cx + rx))) + 1, int(min(self.size[1], self.Y(cy + r_h))) + 1
        if x1 <= x0 or y1 <= y0:
            return
        ov = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
        ImageDraw.Draw(ov).ellipse([self.X(cx - rx) - x0, self.Y(cy - r_h) - y0,
                                    self.X(cx + rx) - x0, self.Y(cy + r_h) - y0], fill=rgba)
        region = self.img.crop((x0, y0, x1, y1))
        self.img.paste(Image.alpha_composite(region, ov), (x0, y0))

    def finish(self):
        w = int(round(1.3 * self.W * self.Q))
        h = int(round(1.3 * self.H * self.Q))
        return self.img.resize((w, h), Image.LANCZOS)
