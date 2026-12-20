"""Ver um segmento (ou uma rota) como no VeloViewer (ronda 57).

O ecrã `SegmentViewer` tem a lista à esquerda (o que se mostra, o **troço** escolhido e os
números dele) e, à direita:

* **Mapa** — o traçado visto de cima, colorido pela inclinação, com o início (verde), o fim
  (vermelho), as marcas de km, a escala e o norte. O troço escolhido fica forte; o resto
  esbatido. «Mapa enquadra: o troço» aproxima o mapa ao troço.
* **3D** — o relevo em perspetiva (uma «cortina» colorida pela inclinação, com a sombra do
  traçado no chão). Arrasta-se com o rato para rodar e inclinar; a lista também roda.
* **Altimetria** — o perfil colorido pela inclinação, com a inclinação média de cada km (ou
  de cada 100 m… 10 km, conforme cabe) por cima. **Arrastar o rato no perfil corta um troço**:
  o troço fica marcado no perfil, no mapa e no 3D, e a lista mostra os números dele
  (distância, subida e descida, inclinação média e máxima em 100 m / 500 m / 1 km, altitudes,
  índice Fiets, categoria, a distribuição das inclinações e as subidas). Também se escolhe com
  as listas «Início» e «Fim». Passar o rato pelo perfil mostra o ponto no mapa e no 3D.

«Aproximar ao troço» faz do troço a vista toda; «Ver tudo» volta atrás. «Guardar o troço
como segmento» cria um segmento da Perennia (abre o editor com o início e o fim já postos).

Acordo da API do Strava: uma vista de um segmento do Strava não vai para a IA (sem F1/F2 e
sem imagem nem texto nos pedidos ao Claude).
"""
from __future__ import annotations

import math

import pyglet
import pyglet.shapes

from perennia.core import options as opt_mod
from perennia.core import segment_view as sv
from perennia.core.i18n import tr
from perennia.gfx.compat import label as make_label
from perennia.gfx.compat import line as make_line
from perennia.ui.app import Screen
from perennia.ui.widgets import (ACCENT, BORDER, BUTTON_H, BUTTON_Y, DIM, PANEL, TEXT, Dropdown,
                                 Item, fit_text)

START_C = (40, 170, 90)
END_C = (214, 48, 49)
SEL_C = (255, 255, 255)
GAP = 12
PAD_T = 22               # a faixa do título de cada painel
MAX_MAP_LINES = 600
MAX_3D = 360
MAX_BARS = 520
MIN_SEL_M = 20.0         # um arrasto mais curto do que isto não muda o troço

# a escala de cores pela inclinação (%), de onde saem as cores de cada faixa
_SCALE = ((-10.0, (36, 78, 160)), (-3.0, (96, 140, 190)), (1.5, (88, 170, 110)),
          (4.5, (214, 190, 80)), (7.5, (230, 140, 60)), (10.5, (210, 70, 60)),
          (14.0, (150, 40, 110)))


def grade_rgb(g: float) -> tuple[int, int, int]:
    if g <= _SCALE[0][0]:
        return _SCALE[0][1]
    for (g0, c0), (g1, c1) in zip(_SCALE, _SCALE[1:]):
        if g <= g1:
            f = (g - g0) / (g1 - g0)
            return tuple(int(round(a + (b - a) * f)) for a, b in zip(c0, c1))
    return _SCALE[-1][1]


def band_colors(edges: list[float]) -> list[tuple[int, int, int]]:
    """A cor de cada faixa (a do meio da faixa; as pontas abertas usam o limite ± 2 %)."""
    lims = [None, *edges, None]
    out = []
    for lo, hi in zip(lims, lims[1:]):
        if lo is None:
            mid = (hi if hi is not None else 0.0) - 2.0
        elif hi is None:
            mid = lo + 2.0
        else:
            mid = (lo + hi) / 2.0
        out.append(grade_rgb(mid))
    return out


def band_name(lo, hi) -> str:
    if lo is None:
        return f"< {hi:g} %"
    if hi is None:
        return f"≥ {lo:g} %"
    return f"{lo:g} a {hi:g} %"


def km_text(m: float) -> str:
    return f"{m / 1000:.2f} km" if m < 100_000 else f"{m / 1000:.0f} km"


def nice_len(m: float) -> float:
    """Um comprimento «redondo» (1, 2 ou 5 × 10ⁿ) até `m`: a barra de escala."""
    if m <= 0:
        return 0.0
    p = 10 ** math.floor(math.log10(m))
    for k in (5, 2, 1):
        if k * p <= m:
            return k * p
    return p


def _mix(c, d, f: float) -> tuple[int, int, int]:
    """A cor `c` puxada `f` (0–1) para a cor `d` (o resto esbatido, sem transparência)."""
    return tuple(int(round(a + (b - a) * f)) for a, b in zip(c[:3], d[:3]))


def _rect(x, y, w, h, color, batch, opacity=255):
    r = pyglet.shapes.Rectangle(x, y, max(0.0, w), max(0.0, h), color=color, batch=batch)
    r.opacity = opacity
    return r


class _Panel:
    """A base dos três painéis: fundo, título, informação e as formas a apagar."""

    def __init__(self, title: str):
        self.batch = pyglet.graphics.Batch()
        self.rect = (0.0, 0.0, 0.0, 0.0)
        self.bg = _rect(0, 0, 0, 0, PANEL, self.batch)
        self.title = make_label(title, font_size=10, bold=True, color=TEXT, batch=self.batch)
        self.info = make_label("", font_size=10, color=DIM, anchor_x="right", batch=self.batch)
        self.note = make_label("", font_size=11, color=DIM, anchor_x="center",
                               anchor_y="center", batch=self.batch)
        self.shapes: list = []
        self.visible = True

    def place(self, x, y, w, h) -> None:
        self.rect = (x, y, w, h)
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = x, y, max(0, w), max(0, h)
        self.title.x, self.title.y = x + 10, y + h - 16
        self.info.x, self.info.y = x + w - 10, y + h - 16
        self.note.x, self.note.y = x + w / 2, y + (h - PAD_T) / 2

    def set_info(self, text: str) -> None:
        w = self.rect[2]
        room = max(30.0, w - 30 - (len(self.title.text) * 8))
        self.info.text = fit_text(text, room, 10)

    def clear(self) -> None:
        for s in self.shapes:
            try:
                s.delete()
            except Exception:
                pass
        self.shapes = []

    def hit(self, x, y) -> bool:
        rx, ry, rw, rh = self.rect
        return self.visible and rx <= x <= rx + rw and ry <= y <= ry + rh

    def draw(self) -> None:
        if self.visible and self.rect[2] > 0:
            self.batch.draw()


# ================================================================== a altimetria


class ProfileView(_Panel):
    """O perfil colorido pela inclinação, com a inclinação de cada pedaço por cima."""

    PAD_L, PAD_B = 46, 18

    def __init__(self):
        super().__init__(tr("Altimetria", "Profile"))
        self.samples: list = []
        self.bars: list = []                 # (barra, de m, até m)
        self.edge = [make_line(-99, -99, -99, -99, thickness=2, color=ACCENT[:3],
                               batch=self.batch)
                     for _ in range(2)]
        self.cursor = make_line(-99, -99, -99, -99, thickness=1, color=TEXT, batch=self.batch)
        self.dot = pyglet.shapes.Circle(-99, -99, 4, color=TEXT, batch=self.batch)
        self.plot = (0.0, 0.0, 1.0, 1.0)
        self.lo = self.hi = 0.0
        self.fa = self.fb = 0.0

    def x_of(self, d: float) -> float:
        px, _py, pw, _ph = self.plot
        return px + (d - self.fa) / max(1e-6, self.fb - self.fa) * pw

    def d_of(self, x: float) -> float:
        px, _py, pw, _ph = self.plot
        f = max(0.0, min(1.0, (x - px) / max(1.0, pw)))
        return self.fa + f * (self.fb - self.fa)

    def y_of(self, e: float) -> float:
        _px, py, _pw, ph = self.plot
        return py + (e - self.lo) / max(1e-6, self.hi - self.lo) * ph

    def in_plot(self, x, y) -> bool:
        px, py, pw, ph = self.plot
        return self.visible and px - 4 <= x <= px + pw + 4 and py - 4 <= y <= py + ph + 24

    def build(self, samples, edges, colors, fa, fb, segment, label_px, seg_color) -> None:
        """`segment`: (de m, até m) do segmento numa vista da rota inteira (ou None)."""
        self.clear()
        self.bars = []
        self.samples = samples
        self.fa, self.fb = fa, fb
        x, y, w, h = self.rect
        px, py = x + self.PAD_L, y + self.PAD_B
        pw, ph = max(10.0, w - self.PAD_L - 10), max(10.0, h - self.PAD_B - PAD_T - 22)
        self.plot = (px, py, pw, ph)
        if len(samples) < 2 or any(s.e is None for s in samples):
            self.note.text = tr("sem altitude: liga o segmento a uma rota (.gpx)",
                                "no altitude: link the segment to a route (.gpx)") \
                if samples else tr("sem traçado", "no trace")
            return
        self.note.text = ""
        es = [s.e for s in samples]
        lo, hi = min(es), max(es)
        span = max(10.0, hi - lo)
        self.lo, self.hi = lo - span * 0.08, lo + span * 1.02
        n = int(min(MAX_BARS, max(2, pw // 2), len(samples) - 1))
        step = (len(samples) - 1) / n
        for k in range(n):
            i0, i1 = int(k * step), max(int(k * step) + 1, int((k + 1) * step))
            i1 = min(i1, len(samples) - 1)
            a, b = samples[i0], samples[i1]
            g = (b.e - a.e) / max(1e-6, b.d - a.d) * 100.0
            x0, x1 = round(self.x_of(a.d)), round(self.x_of(b.d))     # sem buracos nem sobras
            top = self.y_of(max(a.e, b.e))
            col = colors[sv.band_index(g, edges)]
            bar = _rect(x0, py, max(1, x1 - x0), max(1.0, top - py), col, self.batch)
            self.bars.append((bar, a.d, b.d, col))
            self.shapes.append(bar)
        # o segmento (numa vista da rota inteira): uma faixa em cima
        if segment is not None:
            sa, sb = segment
            r = _rect(self.x_of(max(fa, sa)), py + ph + 2, self.x_of(min(fb, sb)) -
                      self.x_of(max(fa, sa)), 4, seg_color, self.batch)
            self.shapes.append(r)
        # a inclinação de cada pedaço, por cima
        every = sv.auto_every(fb - fa, pw, label_px)
        for c0, c1, g in sv.chunk_grades(samples, every):
            xa, xb = self.x_of(c0), self.x_of(c1)
            if c0 > fa:
                ln = make_line(xa, py, xa, py + ph, thickness=1, color=BORDER, batch=self.batch)
                ln.opacity = 110
                self.shapes.append(ln)
            lab = make_label(f"{g:.1f}", font_size=9, bold=True,
                             color=tuple(colors[sv.band_index(g, edges)]) + (255,),
                             anchor_x="center", batch=self.batch)
            lab.x, lab.y = (xa + xb) / 2, py + ph + 9
            if xb - xa < 26:
                lab.text = ""
            self.shapes.append(lab)
        # os eixos: altitudes e km
        for e in (lo, hi):
            lab = make_label(f"{e:.0f} m", font_size=9, color=DIM, anchor_x="right",
                             anchor_y="center", batch=self.batch)
            lab.x, lab.y = px - 4, self.y_of(e)
            self.shapes.append(lab)
        for k in range(5):
            d = fa + (fb - fa) * k / 4
            lab = make_label(km_text(d), font_size=9, color=DIM,
                             anchor_x="left" if k == 0 else "right" if k == 4 else "center",
                             anchor_y="top", batch=self.batch)
            lab.x, lab.y = self.x_of(d), py - 3
            self.shapes.append(lab)

    def set_selection(self, sa: float, sb: float, full: bool) -> None:
        for bar, a, b, col in self.bars:
            inside = full or (b > sa + 1e-6 and a < sb - 1e-6)
            bar.color = col if inside else _mix(col, PANEL, 0.72)
        _px, py, _pw, ph = self.plot
        for ln, d in zip(self.edge, (sa, sb)):
            if full or not self.bars:
                ln.x = ln.x2 = -99
                ln.y = ln.y2 = -99
            else:
                ln.x = ln.x2 = self.x_of(d)
                ln.y, ln.y2 = py, py + ph

    def set_hover(self, s) -> None:
        if s is None or s.e is None or not self.bars:
            self.cursor.x = self.cursor.x2 = -99
            self.dot.x = self.dot.y = -99
            return
        _px, py, _pw, ph = self.plot
        x = self.x_of(s.d)
        self.cursor.x = self.cursor.x2 = x
        self.cursor.y, self.cursor.y2 = py, py + ph
        self.dot.x, self.dot.y = x, self.y_of(s.e)


# ================================================================== o mapa


class MapView(_Panel):
    """O traçado visto de cima (o norte para cima), colorido pela inclinação."""

    def __init__(self):
        super().__init__(tr("Mapa", "Map"))
        self.lines: list = []                # (linha, halo, de m, até m, cor)
        self.dot = None
        self.fit = None
        self._xy = None

    def _to(self, sx: float, sy: float) -> tuple[float, float]:
        ox, oy, scale, x0, y0 = self.fit
        return ox + (sx - x0) * scale, oy + (sy - y0) * scale

    def build(self, samples, edges, colors, fit_samples, marks: str) -> None:
        self.clear()
        self.lines = []
        self.dot = None
        x, y, w, h = self.rect
        if len(samples) < 2:
            self.note.text = tr("sem traçado", "no trace")
            self.fit = None
            return
        self.note.text = ""
        box = fit_samples if len(fit_samples) >= 2 else samples
        xs, ys = [s.x for s in box], [s.y for s in box]
        x0, y0 = min(xs), min(ys)
        dx, dy = max(max(xs) - x0, 1.0), max(max(ys) - y0, 1.0)
        pad = 18.0
        aw, ah = max(10.0, w - 2 * pad), max(10.0, h - 2 * pad - PAD_T)
        scale = min(aw / dx, ah / dy)
        ox, oy = x + pad + (aw - dx * scale) / 2, y + pad + (ah - dy * scale) / 2
        self.fit = (ox, oy, scale, x0, y0)
        step = max(1, (len(samples) - 1) // MAX_MAP_LINES)
        idx = list(range(0, len(samples) - 1, step)) + [len(samples) - 1]
        gs = sv.grades(samples)
        for i, j in zip(idx, idx[1:]):
            a, b = samples[i], samples[j]
            if a.e is not None and b.e is not None:
                g = (b.e - a.e) / max(1e-6, b.d - a.d) * 100.0
                col = colors[sv.band_index(g, edges)]
            else:
                col = ACCENT[:3] if len(gs) else ACCENT[:3]
            (xa, ya), (xb, yb) = self._to(a.x, a.y), self._to(b.x, b.y)
            if not self._inside(xa, ya) and not self._inside(xb, yb):
                continue
            halo = make_line(xa, ya, xb, yb, thickness=7, color=SEL_C, batch=self.batch)
            halo.opacity = 0
            ln = make_line(xa, ya, xb, yb, thickness=3, color=col, batch=self.batch)
            self.lines.append((ln, halo, a.d, b.d, col))
            self.shapes += [halo, ln]
        # as marcas de km
        total = samples[-1].d - samples[0].d
        every = {"off": 0, "1": 1000, "5": 5000, "10": 10000}.get(marks)
        if every is None:
            every = next((m for m in (1000, 2000, 5000, 10000, 20000, 50000)
                          if total / m <= 12), 100000)
        if every:
            d = (math.floor(samples[0].d / every) + 1) * every
            while d < samples[-1].d - every * 0.3:
                s = sv.sample_at(samples, d)
                px, py = self._to(s.x, s.y)
                if self._inside(px, py):
                    c = pyglet.shapes.Circle(px, py, 3, color=TEXT[:3], batch=self.batch)
                    lab = make_label(f"{d / 1000:.0f}", font_size=8, color=DIM,
                                     batch=self.batch)
                    lab.x, lab.y = px + 5, py + 3
                    self.shapes += [c, lab]
                d += every
        # início e fim
        for s, col in ((samples[0], START_C), (samples[-1], END_C)):
            px, py = self._to(s.x, s.y)
            if self._inside(px, py):
                self.shapes.append(pyglet.shapes.Circle(px, py, 6, color=col, batch=self.batch))
        # a escala e o norte
        target = nice_len(min(w * 0.3, 160) / scale)
        bar_w = target * scale
        bx, by = x + 12, y + 10
        self.shapes.append(_rect(bx, by, bar_w, 3, TEXT[:3], self.batch))
        lab = make_label(f"{target:g} m" if target < 1000 else f"{target / 1000:g} km",
                         font_size=8, color=DIM, batch=self.batch)
        lab.x, lab.y = bx, by + 6
        self.shapes.append(lab)
        nx, ny = x + w - 16, y + h - PAD_T - 26
        self.shapes.append(make_line(nx, ny, nx, ny + 16, thickness=2, color=TEXT[:3],
                                     batch=self.batch))
        self.shapes.append(make_line(nx - 4, ny + 10, nx, ny + 16, thickness=2, color=TEXT[:3],
                                     batch=self.batch))
        self.shapes.append(make_line(nx + 4, ny + 10, nx, ny + 16, thickness=2, color=TEXT[:3],
                                     batch=self.batch))
        lab = make_label("N", font_size=8, bold=True, color=TEXT, anchor_x="center",
                         batch=self.batch)
        lab.x, lab.y = nx, ny - 12
        self.shapes.append(lab)
        self.dot = pyglet.shapes.Circle(-99, -99, 5, color=TEXT[:3], batch=self.batch)
        self.shapes.append(self.dot)

    def _inside(self, px, py) -> bool:
        x, y, w, h = self.rect
        return x - 1 <= px <= x + w + 1 and y - 1 <= py <= y + h - PAD_T + 1

    def set_selection(self, sa: float, sb: float, full: bool) -> None:
        for ln, halo, a, b, col in self.lines:
            inside = full or (b > sa + 1e-6 and a < sb - 1e-6)
            ln.color = col if inside else (110, 110, 110)
            ln.opacity = 255 if inside else 120
            halo.opacity = 0 if full or not inside else 90

    def set_hover(self, s) -> None:
        if self.dot is None:
            return
        if s is None or self.fit is None:
            self.dot.x = self.dot.y = -99
            return
        px, py = self._to(s.x, s.y)
        if self._inside(px, py):
            self.dot.x, self.dot.y = px, py
        else:
            self.dot.x = self.dot.y = -99


# ==================================================================== o 3D


class ReliefView(_Panel):
    """O relevo em perspetiva: uma cortina colorida pela inclinação, por cima da sombra do
    traçado no chão. `yaw` roda à volta da vertical; `pitch` inclina a câmara."""

    def __init__(self):
        super().__init__("3D")
        self.cols: list = []                 # (cortina, topo, de m, até m, cor)
        self.dot = None
        self.proj = None
        self.exag_used = 1.0
        self._floor: list = []
        self._pairs: list = []
        self._pool_key = None

    def _project(self, samples, yaw, pitch, exag):
        cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        sp, cp = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
        mx = sum(s.x for s in samples) / len(samples)
        my = sum(s.y for s in samples) / len(samples)
        floor = min(s.e for s in samples)
        out = []
        for s in samples:
            x, y = s.x - mx, s.y - my
            xr, yr = x * cy - y * sy, x * sy + y * cy
            out.append((xr, yr * sp, (s.e - floor) * cp * exag, yr))
        return out

    def _pools(self, n: int, colw: float) -> None:
        """As linhas do 3D criam-se uma vez (o chão, e a cortina e o topo de cada pedaço, pela
        ordem de desenho) e, ao rodar, só se mexem — refazê-las todas era lento."""
        key = (n, round(colw, 2))
        if key == self._pool_key:
            return
        for ln in self._floor + [x for pair in self._pairs for x in pair]:
            try:
                ln.delete()
            except Exception:
                pass
        if self.dot is not None:
            try:
                self.dot.delete()
            except Exception:
                pass
        self._floor = []
        for _ in range(n):
            ln = make_line(-99, -99, -99, -99, thickness=2, color=(70, 70, 70), batch=self.batch)
            ln.opacity = 160
            self._floor.append(ln)
        self._pairs = []
        for _ in range(n):
            cur = make_line(-99, -99, -99, -99, thickness=colw, color=(0, 0, 0), batch=self.batch)
            top = make_line(-99, -99, -99, -99, thickness=2.5, color=(0, 0, 0), batch=self.batch)
            self._pairs.append((cur, top))
        self.dot = pyglet.shapes.Circle(-99, -99, 5, color=TEXT[:3], batch=self.batch)
        self._pool_key = key

    def _hide(self) -> None:
        for ln in self._floor + [x for pair in self._pairs for x in pair]:
            ln.x = ln.y = ln.x2 = ln.y2 = -99
        if self.dot is not None:
            self.dot.x = self.dot.y = -99

    def build(self, samples, edges, colors, yaw, pitch, exag) -> None:
        self.clear()
        self.cols = []
        self.proj = None
        x, y, w, h = self.rect
        if len(samples) < 2 or any(s.e is None for s in samples):
            self.note.text = tr("sem altitude", "no altitude") if samples else \
                tr("sem traçado", "no trace")
            self._hide()
            return
        self.note.text = ""
        step = max(1, (len(samples) - 1) // MAX_3D)
        pts = samples[::step]
        if pts[-1] is not samples[-1]:
            pts.append(samples[-1])
        base = self._project(pts, yaw, pitch, 1.0)
        width = max(1.0, max(p[0] for p in base) - min(p[0] for p in base))
        depth = max(1.0, max(p[1] for p in base) - min(p[1] for p in base))
        relief = max(1e-6, max(p[2] for p in base))
        if exag == "auto":
            ex = max(1.0, min(60.0, 0.33 * max(width, depth * 1.4) / relief))
        else:
            ex = float(exag)
        self.exag_used = ex
        proj = [(px, py, pz * ex, d) for (px, py, pz, d) in base]
        lo_x = min(p[0] for p in proj)
        hi_x = max(p[0] for p in proj)
        lo_y = min(p[1] for p in proj)
        hi_y = max(p[1] + p[2] for p in proj)
        pad = 16.0
        aw, ah = max(10.0, w - 2 * pad), max(10.0, h - 2 * pad - PAD_T)
        scale = min(aw / max(1.0, hi_x - lo_x), ah / max(1.0, hi_y - lo_y))
        ox = x + pad + (aw - (hi_x - lo_x) * scale) / 2
        oy = y + pad + (ah - (hi_y - lo_y) * scale) / 2

        def to(px, py, pz=0.0):
            return ox + (px - lo_x) * scale, oy + (py + pz - lo_y) * scale
        self.proj = (to, yaw, pitch, ex, pts)
        n = len(proj) - 1
        self._pools(n, max(2.0, min(8.0, aw / max(1, len(proj)) * 2.4)))
        # a sombra no chão
        for ln, p, q in zip(self._floor, proj, proj[1:]):
            (ln.x, ln.y), (ln.x2, ln.y2) = to(p[0], p[1]), to(q[0], q[1])
        # a cortina, de trás para a frente (o mais longe primeiro)
        order = sorted(range(n), key=lambda i: -(proj[i][3] + proj[i + 1][3]))
        for (cur, top), i in zip(self._pairs, order):
            p, q = proj[i], proj[i + 1]
            a, b = pts[i], pts[i + 1]
            g = (b.e - a.e) / max(1e-6, b.d - a.d) * 100.0
            col = colors[sv.band_index(g, edges)]
            xm, ym = to((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            _xt, yt = to((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2)
            cur.x, cur.y, cur.x2, cur.y2 = xm, ym, xm, yt
            (top.x, top.y), (top.x2, top.y2) = to(p[0], p[1], p[2]), to(q[0], q[1], q[2])
            cur.color = top.color = col
            cur.opacity, top.opacity = 200, 255
            self.cols.append((cur, top, a.d, b.d, col))

    def set_selection(self, sa: float, sb: float, full: bool) -> None:
        for cur, top, a, b, col in self.cols:
            inside = full or (b > sa + 1e-6 and a < sb - 1e-6)
            cur.color = col if inside else (95, 95, 95)
            top.color = col if inside else (120, 120, 120)
            cur.opacity = 210 if inside else 90
            top.opacity = 255 if inside else 120

    def set_hover(self, s) -> None:
        if self.dot is None:
            return
        if s is None or s.e is None or self.proj is None:
            self.dot.x = self.dot.y = -99
            return
        to, yaw, pitch, ex, pts = self.proj
        p = self._project(list(pts) + [s], yaw, pitch, 1.0)[-1]
        self.dot.x, self.dot.y = to(p[0], p[1], p[2] * ex)


# ================================================================== o ecrã


EXAG_KEYS = ("auto", "1", "2", "3", "5", "10", "20")
YAWS = tuple(range(0, 360, 15))
PITCHES = (15, 25, 35, 45, 60, 75)


class SegmentViewer(Screen):
    """Um segmento (ou uma rota) com o mapa, o 3D e a altimetria; arrastar no perfil corta
    um troço."""

    KEY_SCOPE = "routes"
    SEARCH = False

    def __init__(self, app, kind: str, ref):
        self.kind, self.ref = kind, str(ref)
        self.view = sv.load_view(app.db, kind, ref)
        strava = bool(self.view is not None and self.view.strava)
        # acordo da API do Strava: nada desta vista vai para IA
        self.SHOWS_STRAVA = strava
        self.AGENT = not strava
        super().__init__(app)
        db = app.db
        self.list.max_columns = 1
        self.yaw = float(opt_mod.get(db, "segview_yaw"))
        self.pitch = float(opt_mod.get(db, "segview_pitch"))
        self.exag = str(opt_mod.get(db, "segview_exag"))
        self.top = str(opt_mod.get(db, "segview_top"))
        self.map_fit = "view"
        v = self.view
        self.whole = bool(v is not None and v.kind != "route" and v.route_id and
                          opt_mod.get(db, "segview_frame") == "route")
        self.frame = self._default_frame()
        self.sel = (v.seg_a, v.seg_b) if v is not None else (0.0, 0.0)
        self.profile = ProfileView()
        self.map = MapView()
        self.relief = ReliefView()
        self.samples: list = []
        self.sel_samples: list = []
        self.stats: sv.Stats | None = None
        self._key = None
        self._sel_key = None
        self._drag: tuple | None = None
        self._hover_d: float | None = None

    # ------------------------------------------------------------- estado

    def _default_frame(self) -> tuple[float, float]:
        v = self.view
        if v is None:
            return (0.0, 0.0)
        if v.kind == "route" or self.whole:
            return (0.0, v.total_m)
        return (v.seg_a, v.seg_b)

    def _edges(self) -> list[float]:
        return sv.bands(self.app.db)

    def _resample(self, a: float, b: float) -> list:
        db = self.app.db
        return sv.resample(self.view.points, a, b, float(opt_mod.get(db, "segview_step_m")),
                           float(opt_mod.get(db, "segview_smooth_m")))

    def _full_sel(self) -> bool:
        fa, fb = self.frame
        sa, sb = self.sel
        return abs(sa - fa) < 1.0 and abs(sb - fb) < 1.0

    def set_selection(self, a: float, b: float, refresh: bool = True) -> None:
        fa, fb = self.frame
        a, b = sorted((max(fa, min(fb, a)), max(fa, min(fb, b))))
        self.sel = (a, b)
        self._sel_key = None
        if refresh:
            self.enter()

    def set_frame(self, a: float, b: float) -> None:
        self.frame = (a, b)
        sa, sb = self.sel
        if sb <= a or sa >= b:
            self.sel = (a, b)
        else:
            self.sel = (max(a, sa), min(b, sb))
        self._key = None
        self.enter()

    # ---------------------------------------------------------------- lista

    def enter(self) -> None:
        a = self.app
        v = self.view = sv.load_view(a.db, self.kind, self.ref) if self.view is None else \
            self.view
        if v is None:
            a.pop()
            return
        self.sel_samples = self._resample(*self.sel)
        self.stats = sv.range_stats(self.sel_samples, sv.windows(a.db))
        st = self.stats
        edges = self._edges()
        items: list[Item] = []
        items += self._cut_rows(v, st, edges)
        items += self._show_rows(v)
        can_save = bool(v.route_id) and st.dist_m >= 50
        items.append(Item(tr("Guardar como segmento", "Save as segment"),
                          button=True, primary=True, enabled=can_save, data="save",
                          action=self._save))
        if v.route_id and v.kind != "route":
            items.append(Item(tr("Abrir a rota", "Open the route"), button=True, data="route",
                              action=self._open_route))
        what = {"route": tr("Rota", "Route"), "perennia": "Perennia",
                "strava": "Strava", "library": tr("Biblioteca do Strava", "Strava library")}
        self.chrome.set(v.title, " · ".join(x for x in (
            what.get(v.kind, ""), km_text(v.seg_b - v.seg_a),
            tr("troço {a}–{b}", "cut {a}–{b}", a=km_text(self.sel[0]),
               b=km_text(self.sel[1])) if not self._full_sel() else "") if x),
            tr("arrastar no perfil: cortar · arrastar o 3D: rodar · Esc voltar",
               "drag on the profile: cut · drag the 3D: rotate · Esc back"))
        self.list.set_items(items, keep_index=True)
        self._sel_key = None

    def _cut_rows(self, v, st, edges) -> list[Item]:
        """O troço: o início e o fim e os números dele."""
        a = self.app
        fa, fb = self.frame
        items = [Item(tr("Troço", "Cut"), header=True,
                      value=tr("arrasta no perfil", "drag on the profile"))]
        step = float(opt_mod.get(a.db, "segview_pick_m"))
        choices = sv.km_choices(fa, fb, step)
        labs = [km_text(d) for d in choices]
        si = min(range(len(choices)), key=lambda i: abs(choices[i] - self.sel[0]))
        ei = min(range(len(choices)), key=lambda i: abs(choices[i] - self.sel[1]))
        items.append(Item(tr("Início", "Start"), value=km_text(self.sel[0]), data="start",
                          dropdown=Dropdown(labs, si, lambda i: self._pick_end(0, choices[i]),
                                            title=tr("Início do troço", "Start of the cut"))))
        items.append(Item(tr("Fim", "End"), value=km_text(self.sel[1]), data="end",
                          dropdown=Dropdown(labs, ei, lambda i: self._pick_end(1, choices[i]),
                                            title=tr("Fim do troço", "End of the cut"))))
        if not self._full_sel():
            items.append(Item(tr("Aproximar ao troço", "Zoom to the cut"), data="zoom",
                              tip=tr("o troço passa a ser a vista toda (perfil, mapa e 3D)",
                                     "the cut becomes the whole view (profile, map and 3D)"),
                              action=lambda: self.set_frame(*self.sel)))
            items.append(Item(tr("Troço = a vista toda", "Cut = the whole view"), data="reset",
                              action=lambda: self.set_selection(*self.frame)))
        if self.frame != self._base_frame():
            items.append(Item(tr("Ver tudo", "Show all"), data="all",
                              action=lambda: self.set_frame(*self._base_frame())))
        items.append(Item(tr("Distância", "Distance"), value=km_text(st.dist_m), enabled=False,
                          data="dist"))
        if st.ele_min is None:
            if v.note == "no_route":
                items.append(Item(tr("Sem altitude", "No altitude"),
                                  value=tr("liga a uma rota", "link to a route"),
                                  tip=tr("o Strava só dá o traçado; ligado a uma rota (.gpx) "
                                         "tens o perfil e o 3D", "Strava only gives the trace; "
                                         "linked to a route (.gpx) you get the profile and "
                                         "the 3D"), enabled=False, data="noele"))
            return items
        step_m = sv.step_for(st.dist_m, float(opt_mod.get(a.db, "segview_step_m")))
        items += [
            Item(tr("Subida · descida", "Ascent · descent"),
                 value=f"↑ {st.gain_m:.0f} m  ↓ {st.loss_m:.0f} m", enabled=False, data="gain",
                 tip=tr("líquida {n:+.0f} m", "net {n:+.0f} m", n=st.ele_b - st.ele_a)),
            Item(tr("Inclinação", "Gradient"),
                 value=tr("{a:.1f} % · máx. {m:.1f} %", "{a:.1f} % · max {m:.1f} %",
                          a=st.avg_grade, m=st.max_grade), enabled=False, data="grade",
                 tip=tr("média do troço · a mais alta a cada {s:g} m (mínima {b:.1f} %)",
                        "cut average · the highest every {s:g} m (minimum {b:.1f} %)",
                        s=step_m, b=st.min_grade))]
        for w, g in st.windows.items():
            wt = (f"{w / 1000:g} km" if w >= 1000 else f"{w} m")
            items.append(Item(tr("Máx. em {w}", "Max over {w}", w=wt),
                              value=f"{g:.1f} %" if g is not None else "—", enabled=False,
                              data=("window", w),
                              tip=tr("a inclinação média mais alta em {w} seguidos",
                                     "the highest average gradient over {w} in a row", w=wt)))
        items += [
            Item(tr("Altitude", "Altitude"), value=f"{st.ele_min:.0f}–{st.ele_max:.0f} m",
                 tip=tr("início {a:.0f} m · fim {b:.0f} m", "start {a:.0f} m · end {b:.0f} m",
                        a=st.ele_a, b=st.ele_b), enabled=False, data="ele"),
            Item(tr("Dificuldade", "Difficulty"),
                 value=f"Fiets {st.fiets:.1f}" + (tr(" · cat. {c}", " · cat. {c}",
                                                     c=st.category) if st.category else ""),
                 tip=tr("índice Fiets: H² / (D × 10) + (T − 1000) / 1000 · a categoria vem "
                        "da distância × inclinação", "Fiets index: H² / (D × 10) + "
                        "(T − 1000) / 1000 · the category comes from distance × gradient"),
                 enabled=False, data="fiets")]
        hist = sv.grade_hist(self.sel_samples, edges)
        total = max(1.0, sum(m for _lo, _hi, m in hist))
        items.append(Item(tr("Inclinações", "Gradients"), header=True))
        for lo, hi, m in reversed(hist):
            if m <= 0.5:
                continue
            items.append(Item(band_name(lo, hi), value=f"{km_text(m)} · {m / total * 100:.0f} %",
                              enabled=False, data=("band", lo, hi)))
        climbs = sv.climbs_in(a.db, v.route_id, *self.sel)
        if climbs:
            items.append(Item(tr("Subidas", "Climbs"), header=True))
            for c in climbs:
                items.append(Item(c.name, value=tr("cat. {c}", "cat. {c}", c=c.category),
                                  tip=f"km {c.start_m / 1000:.1f}–{c.end_m / 1000:.1f}",
                                  action=lambda c=c: self.set_selection(
                                      max(fa, c.start_m), min(fb, c.end_m)),
                                  data=("climb", c.seq)))
        return items

    def _show_rows(self, v) -> list[Item]:
        """O que se mostra: a vista, o painel de cima, o enquadramento do mapa e o 3D."""
        items = [Item(tr("Mostrar", "Show"), header=True)]
        if v.kind != "route" and v.route_id:
            opts = [tr("o segmento", "the segment"),
                    tr("a rota inteira", "the whole route")]
            items.append(Item(tr("Vista", "View"), value=opts[1 if self.whole else 0],
                              data="frame", dropdown=Dropdown(opts, 1 if self.whole else 0,
                                                              self._pick_frame)))
        if v.has_ele:
            tops = [("both", tr("mapa e 3D", "map and 3D")),
                    ("map", tr("só o mapa", "map only")), ("3d", tr("só o 3D", "3D only"))]
            cur = next((i for i, (k, _t) in enumerate(tops) if k == self.top), 0)
            items.append(Item(tr("Em cima", "Top"), value=tops[cur][1], data="top",
                              dropdown=Dropdown([t for _k, t in tops], cur,
                                                lambda i: self._set("top", tops[i][0]))))
        fits = [("view", tr("a vista toda", "the whole view")),
                ("sel", tr("o troço", "the cut"))]
        cur = 1 if self.map_fit == "sel" else 0
        items.append(Item(tr("Mapa enquadra", "Map frames"), value=fits[cur][1], data="mapfit",
                          dropdown=Dropdown([t for _k, t in fits], cur,
                                            lambda i: self._set("map_fit", fits[i][0]))))
        if v.has_ele:
            yi = min(range(len(YAWS)), key=lambda i: abs(YAWS[i] - self.yaw % 360))
            items.append(Item(tr("3D: rodar", "3D: rotate"), value=f"{YAWS[yi]}°", data="yaw",
                              tip=tr("ou arrasta o 3D com o rato",
                                     "or drag the 3D with the mouse"),
                              dropdown=Dropdown([f"{y}°" for y in YAWS], yi,
                                                lambda i: self._set("yaw", float(YAWS[i])))))
            pi = min(range(len(PITCHES)), key=lambda i: abs(PITCHES[i] - self.pitch))
            items.append(Item(tr("3D: inclinar", "3D: tilt"), value=f"{PITCHES[pi]}°",
                              data="pitch", tip=tr("ou arrasta o 3D para cima e para baixo",
                                                   "or drag the 3D up and down"),
                              dropdown=Dropdown([f"{p}°" for p in PITCHES], pi,
                                                lambda i: self._set("pitch",
                                                                    float(PITCHES[i])))))
            labels = [tr("automático", "automatic")] + [f"{k}×" for k in EXAG_KEYS[1:]]
            xi = EXAG_KEYS.index(self.exag) if self.exag in EXAG_KEYS else 0
            items.append(Item(tr("3D: exagero", "3D: exaggeration"), value=labels[xi],
                              data="exag", tip=tr("quanto a altitude é esticada no 3D",
                                                  "how much the altitude is stretched in 3D"),
                              dropdown=Dropdown(labels, xi,
                                                lambda i: self._set("exag", EXAG_KEYS[i]))))
        return items

    def _base_frame(self) -> tuple[float, float]:
        return self._default_frame()

    def _pick_frame(self, i: int) -> None:
        self.whole = i == 1
        self._key = None
        self.frame = self._default_frame()
        self.set_selection(*self.sel)

    def _pick_end(self, which: int, d: float) -> None:
        a, b = self.sel
        if which == 0:
            a = d
            if b - a < MIN_SEL_M:
                b = min(self.frame[1], a + max(MIN_SEL_M, b - self.sel[0]))
        else:
            b = d
            if b - a < MIN_SEL_M:
                a = max(self.frame[0], b - max(MIN_SEL_M, self.sel[1] - a))
        self.set_selection(a, b)

    def _set(self, name: str, value) -> None:
        setattr(self, name, value)
        if name not in ("yaw", "pitch", "exag"):
            self._key = None
        self.enter()

    def _save(self) -> None:
        v = self.view
        if v is None or not v.route_id:
            return
        from perennia.ui.segment_screens import SegmentEditor
        ed = SegmentEditor(self.app, None, route_id=v.route_id)
        ed.v["start_km"] = round(self.sel[0] / 1000, 3)
        ed.v["end_km"] = round(self.sel[1] / 1000, 3)
        ed.v["name"] = ""
        self.app.push(ed)

    def _open_route(self) -> None:
        from perennia.ui.route_screens import RouteOverview
        if self.view is not None and self.view.route_id:
            self.app.push(RouteOverview(self.app, self.view.route_id))

    # ------------------------------------------------------------- painéis

    def _list_width(self, w: int) -> int:
        pct = float(opt_mod.get(self.app.db, "segview_list_pct")) / 100.0
        return int((w - 96) * pct)

    def area(self) -> tuple[float, float, float, float]:
        w, h = self.app.window.width, self.app.window.height
        x = 48 + self._list_width(w) + 24
        y = BUTTON_Y + BUTTON_H + 16
        top = self.content_top(h) + 8
        return x, y, max(60.0, w - 48 - x), max(60.0, top - y)

    def _layout(self) -> None:
        x, y, w, h = self.area()
        has_ele = self.view is not None and self.view.has_ele
        ph = h * 0.44 if has_ele else 0.0
        self.profile.visible = has_ele
        if has_ele:
            self.profile.place(x, y, w, ph)
        ty, th = (y + ph + GAP, h - ph - GAP) if has_ele else (y, h)
        mode = self.top if has_ele else "map"
        self.map.visible = mode in ("both", "map")
        self.relief.visible = mode in ("both", "3d")
        if mode == "both":
            mw = (w - GAP) / 2
            self.map.place(x, ty, mw, th)
            self.relief.place(x + mw + GAP, ty, w - mw - GAP, th)
        elif mode == "map":
            self.map.place(x, ty, w, th)
            self.relief.place(x, ty, 0, 0)
        else:
            self.relief.place(x, ty, w, th)
            self.map.place(x, ty, 0, 0)

    def _sync(self) -> None:
        v = self.view
        if v is None:
            return
        db = self.app.db
        w, h = self.app.window.width, self.app.window.height
        key = (w, h, self.frame, self.top, self.whole, self.map_fit,
               self.map_fit == "sel" and self.sel)
        edges = self._edges()
        colors = band_colors(edges)
        if key != self._key:
            self._key = key
            self._layout()
            self.samples = self._resample(*self.frame)
            seg = None
            if self.whole and v.kind != "route":
                seg = (v.seg_a, v.seg_b)
            seg_c = (252, 82, 0) if v.strava else (40, 120, 220)
            if self.profile.visible:
                self.profile.build(self.samples, edges, colors, *self.frame, seg,
                                   float(opt_mod.get(db, "segview_label_px")), seg_c)
            if self.map.visible:
                fit = self.sel_samples if self.map_fit == "sel" else self.samples
                self.map.build(self.samples, edges, colors, fit,
                               str(opt_mod.get(db, "segview_map_marks")))
            self._relief_key = None
        # o 3D refaz-se sozinho ao rodar (o perfil e o mapa ficam)
        rkey = (self._key, self.yaw, self.pitch, self.exag)
        if rkey != getattr(self, "_relief_key", None):
            self._relief_key = rkey
            if self.relief.visible:
                self.relief.build(self.samples, edges, colors, self.yaw, self.pitch, self.exag)
            self._sel_key = None
        sk = (self.sel, self._key, rkey)
        if sk != self._sel_key:
            self._sel_key = sk
            full = self._full_sel()
            for p in (self.profile, self.map, self.relief):
                p.set_selection(*self.sel, full)
            st = self.stats
            if st is not None:
                bits = [km_text(st.dist_m)]
                if st.ele_min is not None:
                    bits += [f"↑ {st.gain_m:.0f} m", f"{st.avg_grade:.1f} %"]
                self.profile.set_info(" · ".join(bits))
            self.map.set_info(km_text(self.frame[1] - self.frame[0]))
            self.relief.set_info(f"{self.yaw % 360:.0f}° · {self.relief.exag_used:.1f}×")
        self._hover()

    def _hover(self) -> None:
        d = self._hover_d
        key = (d, id(self.samples), self._key)
        if key == getattr(self, "_hover_key", None):       # cada desenho: só se mexeu
            return
        self._hover_key = key
        s = sv.sample_at(self.samples, d) if d is not None and self.samples else None
        for p in (self.profile, self.map, self.relief):
            p.set_hover(s)

    def draw(self) -> None:
        super().draw()
        self._sync()
        for p in (self.map, self.relief, self.profile):
            p.draw()

    def on_resize(self, w: int, h: int) -> None:
        super().on_resize(w, h)
        self._key = None

    # ---------------------------------------------------------------- rato

    def on_mouse(self, x: int, y: int) -> bool:
        if self.profile.visible and self.profile.bars and self.profile.in_plot(x, y):
            d = self.profile.d_of(x)
            self._drag = ("cut", d, d)
            return True
        if self.relief.visible and self.relief.hit(x, y) and self.relief.cols:
            self._drag = ("rot",)
            return True
        return super().on_mouse(x, y)

    def on_drag(self, x: int, y: int, dx: int, dy: int) -> bool:
        if self._drag is None:
            return False
        if self._drag[0] == "cut":
            d0 = self._drag[1]
            d1 = self.profile.d_of(x)
            self._drag = ("cut", d0, d1)
            self._hover_d = d1
            if abs(d1 - d0) >= MIN_SEL_M:
                self.sel = tuple(sorted((d0, d1)))
                self.sel_samples = self._resample(*self.sel)
                self.stats = sv.range_stats(self.sel_samples, sv.windows(self.app.db))
                self._sel_key = None
            return True
        self.yaw = (self.yaw - dx * 0.6) % 360
        self.pitch = max(10.0, min(80.0, self.pitch - dy * 0.4))
        return True

    def on_release(self, x: int, y: int) -> bool:
        drag, self._drag = self._drag, None
        if drag is None:
            return False
        if drag[0] == "cut":
            d0, d1 = drag[1], drag[2]
            if abs(d1 - d0) >= MIN_SEL_M:
                self.set_selection(d0, d1)
            return True
        self.enter()
        return True

    def on_hover(self, x: float, y: float) -> None:
        if self.profile.visible and self.profile.bars and self.profile.in_plot(x, y):
            self._hover_d = self.profile.d_of(x)
        else:
            self._hover_d = None

    def tooltip_at(self, x: float, y: float) -> str:
        if self.profile.visible and self.profile.bars and self.profile.in_plot(x, y) \
                and self.samples:
            s = sv.sample_at(self.samples, self.profile.d_of(x))
            if s is not None and s.e is not None:
                near = sv.resample(self.view.points, max(self.frame[0], s.d - 50),
                                   min(self.frame[1], s.d + 50), 10.0)
                g = sv.range_stats(near).avg_grade if len(near) > 1 else 0.0
                return f"km {s.d / 1000:.2f} · {s.e:.0f} m · {g:.1f} %"
        return super().tooltip_at(x, y)

    # -------------------------------------------------------------- agente

    def agent_context(self) -> dict:
        out = super().agent_context()          # um segmento do Strava fica só com a nota
        st = self.stats
        if st is not None and not self.SHOWS_STRAVA:
            out["troco"] = {"de_m": round(st.a), "ate_m": round(st.b),
                            "subida_m": round(st.gain_m), "inclinacao_media": round(
                                st.avg_grade, 1), "fiets": round(st.fiets, 2)}
        return out


def open_viewer(app, kind: str, ref) -> None:
    """Abre o visualizador (ou avisa se o segmento já não tem traçado)."""
    v = sv.load_view(app.db, kind, ref)
    if v is None or len(v.points) < 2:
        app.message(tr("Este segmento não tem traçado para mostrar",
                       "This segment has no trace to show"))
        return
    app.push(SegmentViewer(app, kind, ref))
