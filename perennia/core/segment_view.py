"""Ver um segmento (ou uma rota) como no VeloViewer: as contas por trás do ecrã
`perennia.ui.segment_view_screens.SegmentViewer` (ronda 58).

* **Fontes** (`load_view`) — uma rota inteira, um segmento da Perennia, um segmento do Strava
  ligado a uma rota, ou um segmento da biblioteca do Strava. Os segmentos que estão numa rota
  usam os pontos dessa rota (com a altitude); um segmento da biblioteca sem rota tem só o
  traçado (sem altitude): mostra-se o mapa e a distância.
* **Amostras** (`resample`) — o percurso de `a` a `b` em pontos à mesma distância uns dos
  outros (o passo é uma opção), com a altitude suavizada (média móvel). Tudo o resto sai daqui.
* **O troço** (`range_stats`) — distância, subida e descida, altitude mínima e máxima,
  inclinação média, a inclinação mais dura em 100 m / 500 m / 1 km (as janelas são opções),
  o índice de dificuldade (Fiets) e a categoria da subida.
* **A distribuição das inclinações** (`grade_hist`) e **a inclinação por km** (`chunk_grades`,
  para as etiquetas por cima do perfil).

Nada daqui sai da máquina: são contas locais. Um segmento que veio do Strava marca a vista
com `strava=True` — o ecrã não o manda ao agente nem aos pedidos ao Claude (o acordo da API
do Strava não deixa que os dados vão para IA).
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field
from typing import Sequence

from . import options as opt_mod
from .climbs import categorize

# as faixas de inclinação (%), de baixo para cima: o histograma e as cores
DEFAULT_BANDS = "-4,0,3,6,9,12"
MAX_SAMPLES = 4000          # limite de amostras de uma vista (um .gpx enorme fica mais grosso)
EVERY_STEPS = (100, 200, 250, 500, 1000, 2000, 5000, 10000, 20000, 50000)


@dataclass
class Pt:
    """Um ponto do percurso (como `RoutePoint`, mas a altitude pode faltar)."""
    dist_m: float
    x_m: float
    y_m: float
    ele_m: float | None


@dataclass
class View:
    title: str
    kind: str                       # route | perennia | strava | library
    ref: str                        # o id (texto) da rota ou do segmento
    route_id: str | None
    points: list[Pt]
    seg_a: float                    # o segmento na rota (ou a rota toda)
    seg_b: float
    strava: bool = False
    note: str = ""

    @property
    def total_m(self) -> float:
        return self.points[-1].dist_m if self.points else 0.0

    @property
    def has_ele(self) -> bool:
        return bool(self.points) and all(p.ele_m is not None for p in self.points)


@dataclass
class Sample:
    d: float
    x: float
    y: float
    e: float | None


@dataclass
class Stats:
    a: float
    b: float
    dist_m: float
    gain_m: float = 0.0
    loss_m: float = 0.0
    ele_min: float | None = None
    ele_max: float | None = None
    ele_a: float | None = None
    ele_b: float | None = None
    avg_grade: float = 0.0
    max_grade: float = 0.0
    min_grade: float = 0.0
    windows: dict = field(default_factory=dict)      # janela m → inclinação máx. %
    fiets: float = 0.0
    category: str = ""


# ------------------------------------------------------------------- opções


def _opt(db, key: str):
    return opt_mod.get(db, key)


def bands(db=None) -> list[float]:
    """Os limites das faixas de inclinação (opção `segview_bands`), por ordem."""
    raw = str(_opt(db, "segview_bands") if db is not None else DEFAULT_BANDS)
    out = []
    for bit in raw.replace(";", ",").split(","):
        try:
            v = float(bit.strip())
        except ValueError:
            continue
        if math.isfinite(v) and -50 <= v <= 50:
            out.append(v)
    out = sorted(set(out))
    if not out:
        out = [float(x) for x in DEFAULT_BANDS.split(",")]
    return out[:9]


def windows(db=None) -> list[int]:
    """As janelas (m) da «inclinação máxima em …» (opção `segview_windows`)."""
    raw = str(_opt(db, "segview_windows") if db is not None else "100,500,1000")
    out = []
    for bit in raw.replace(";", ",").split(","):
        try:
            v = int(float(bit.strip()))
        except ValueError:
            continue
        if 20 <= v <= 50000:
            out.append(v)
    return sorted(set(out))[:4] or [100, 500, 1000]


# ------------------------------------------------------------------- fontes


def _from_route_points(pts) -> list[Pt]:
    return [Pt(p.dist_m, p.x_m, p.y_m, p.ele_m) for p in pts]


def from_polyline(path: Sequence[tuple[float, float]]) -> list[Pt]:
    """O traçado de um segmento da biblioteca (lat, lon) em metros (norte para cima)."""
    if len(path) < 2:
        return []
    lat0 = sum(p[0] for p in path) / len(path)
    kx = 111_320.0 * math.cos(math.radians(lat0))
    ky = 110_540.0
    lat_a, lon_a = path[0]
    out: list[Pt] = []
    d = 0.0
    prev = None
    for lat, lon in path:
        x, y = (lon - lon_a) * kx, (lat - lat_a) * ky
        if prev is not None:
            d += math.hypot(x - prev[0], y - prev[1])
        out.append(Pt(d, x, y, None))
        prev = (x, y)
    return out


def load_view(db, kind: str, ref) -> View | None:
    """A vista de uma rota (`route`), de um segmento da Perennia (`perennia`), de um do Strava
    numa rota (`strava`: ref = «route_id:segment_id» ou só o segment_id) ou da biblioteca
    (`library`). None se já não existe."""
    from . import segments as seg_mod
    seg_mod.ensure(db)
    if kind == "route":
        row = db.route(str(ref))
        if row is None:
            return None
        pts = _from_route_points(db.route_points(str(ref)))
        total = pts[-1].dist_m if pts else 0.0
        return View(row["name"], "route", str(ref), str(ref), pts, 0.0, total)
    if kind == "perennia":
        r = db.conn.execute("SELECT * FROM perennia_segments WHERE id = ?",
                            (int(ref),)).fetchone()
        if r is None:
            return None
        pts = _from_route_points(db.route_points(r["route_id"]))
        return View(r["name"], "perennia", str(r["id"]), r["route_id"], pts,
                    float(r["start_m"]), float(r["end_m"]))
    if kind in ("strava", "library"):
        rid = None
        sid = str(ref)
        if ":" in sid:
            rid, sid = sid.split(":", 1)
        try:
            seg_id = int(sid)
        except ValueError:
            return None
        sql = "SELECT * FROM strava_segments WHERE segment_id = ?"
        args: tuple = (seg_id,)
        if rid:
            sql += " AND route_id = ?"
            args = (seg_id, rid)
        link = db.conn.execute(sql + " ORDER BY fetched_at DESC LIMIT 1", args).fetchone()
        lib = db.conn.execute("SELECT * FROM strava_library WHERE segment_id = ?",
                              (seg_id,)).fetchone()
        if link is not None and db.route(link["route_id"]) is not None:
            pts = _from_route_points(db.route_points(link["route_id"]))
            return View(link["name"], kind, str(seg_id), link["route_id"], pts,
                        float(link["start_m"]), float(link["end_m"]), strava=True)
        if lib is None:
            return None
        pts = from_polyline(seg_mod.decode_polyline(lib["polyline"]))
        total = pts[-1].dist_m if pts else 0.0
        return View(lib["name"], kind, str(seg_id), None, pts, 0.0, total, strava=True,
                    note="no_route")
    return None


# ------------------------------------------------------------------ amostras


def _interp(pts: Sequence[Pt], dists: list[float], d: float) -> Sample:
    i = bisect.bisect_left(dists, d)
    if i <= 0:
        p = pts[0]
        return Sample(d, p.x_m, p.y_m, p.ele_m)
    if i >= len(pts):
        p = pts[-1]
        return Sample(d, p.x_m, p.y_m, p.ele_m)
    p, q = pts[i - 1], pts[i]
    span = q.dist_m - p.dist_m
    f = 0.0 if span <= 0 else (d - p.dist_m) / span
    e = None
    if p.ele_m is not None and q.ele_m is not None:
        e = p.ele_m + (q.ele_m - p.ele_m) * f
    return Sample(d, p.x_m + (q.x_m - p.x_m) * f, p.y_m + (q.y_m - p.y_m) * f, e)


def step_for(length_m: float, step_m: float) -> float:
    """O passo das amostras: o da opção, ou maior se a vista é enorme."""
    step = max(1.0, float(step_m))
    return max(step, length_m / MAX_SAMPLES)


def resample(pts: Sequence[Pt], a: float, b: float, step_m: float = 10.0,
             smooth_m: float = 0.0) -> list[Sample]:
    """O percurso de `a` a `b` em amostras à mesma distância (as pontas incluídas), com a
    altitude suavizada numa média móvel de `smooth_m` metros (0 = sem suavizar)."""
    if len(pts) < 2:
        return []
    a, b = sorted((float(a), float(b)))
    a = max(a, pts[0].dist_m)
    b = min(b, pts[-1].dist_m)
    if b - a <= 0:
        return []
    step = step_for(b - a, step_m)
    dists = [p.dist_m for p in pts]
    n = max(1, int(math.ceil((b - a) / step)))
    out = [_interp(pts, dists, min(b, a + k * step)) for k in range(n)]
    out.append(_interp(pts, dists, b))
    half = int(round(smooth_m / step / 2)) if smooth_m > 0 else 0
    if half > 0 and all(s.e is not None for s in out):
        es = [s.e for s in out]
        acc = [0.0]
        for e in es:
            acc.append(acc[-1] + e)
        for k, s in enumerate(out):
            lo, hi = max(0, k - half), min(len(es), k + half + 1)
            s.e = (acc[hi] - acc[lo]) / (hi - lo)
    return out


def grades(samples: Sequence[Sample]) -> list[float]:
    """A inclinação (%) de cada troço entre duas amostras seguidas."""
    out = []
    for p, q in zip(samples, samples[1:]):
        span = q.d - p.d
        if span <= 0 or p.e is None or q.e is None:
            out.append(0.0)
        else:
            out.append((q.e - p.e) / span * 100.0)
    return out


def window_max(samples: Sequence[Sample], window_m: float) -> float | None:
    """A inclinação média mais alta em `window_m` metros seguidos (None se o troço é
    mais curto do que a janela)."""
    if len(samples) < 2 or samples[-1].d - samples[0].d < window_m - 1e-6:
        return None
    if any(s.e is None for s in samples):
        return None
    best = None
    j = 0
    for i in range(len(samples)):
        while j < len(samples) - 1 and samples[j].d - samples[i].d < window_m - 1e-6:
            j += 1
        span = samples[j].d - samples[i].d
        if span < window_m - 1e-6:
            break
        g = (samples[j].e - samples[i].e) / span * 100.0
        best = g if best is None else max(best, g)
    return best


def fiets(gain_net_m: float, dist_m: float, top_m: float | None) -> float:
    """O índice Fiets (dificuldade de uma subida): H² / (D × 10) + (T − 1000) / 1000, com
    H a subida (m, do início ao fim), D a distância (m) e T a altitude do topo (só acima dos
    1000 m)."""
    if dist_m <= 0 or gain_net_m <= 0:
        return 0.0
    out = gain_net_m ** 2 / (dist_m * 10.0)
    if top_m is not None and top_m > 1000:
        out += (top_m - 1000.0) / 1000.0
    return out


def range_stats(samples: Sequence[Sample], wins: Sequence[int] = (100, 500, 1000)) -> Stats:
    """Os números de um troço (as amostras de `resample`)."""
    if len(samples) < 2:
        d = samples[0].d if samples else 0.0
        return Stats(d, d, 0.0)
    a, b = samples[0].d, samples[-1].d
    st = Stats(a, b, b - a)
    if any(s.e is None for s in samples):
        return st
    es = [s.e for s in samples]
    for p, q in zip(es, es[1:]):
        if q > p:
            st.gain_m += q - p
        else:
            st.loss_m += p - q
    st.ele_min, st.ele_max = min(es), max(es)
    st.ele_a, st.ele_b = es[0], es[-1]
    st.avg_grade = (es[-1] - es[0]) / max(1.0, b - a) * 100.0
    gs = grades(samples)
    st.max_grade = max(gs) if gs else 0.0
    st.min_grade = min(gs) if gs else 0.0
    for w in wins:
        st.windows[int(w)] = window_max(samples, float(w))
    net = es[-1] - es[0]
    st.fiets = fiets(net, b - a, st.ele_max)
    if net > 0 and st.avg_grade >= 2.0 and b - a >= 300:
        st.category = categorize(b - a, st.avg_grade)
    return st


def grade_hist(samples: Sequence[Sample], edges: Sequence[float]) -> list[tuple]:
    """Quantos metros em cada faixa de inclinação: [(de %, até %, metros)], com uma faixa
    abaixo do primeiro limite e outra acima do último (None = sem limite)."""
    lims = [None, *edges, None]
    out = [[lims[k], lims[k + 1], 0.0] for k in range(len(lims) - 1)]
    for (p, q), g in zip(zip(samples, samples[1:]), grades(samples)):
        k = bisect.bisect_right(list(edges), g)
        out[k][2] += q.d - p.d
    return [tuple(x) for x in out]


def band_index(g: float, edges: Sequence[float]) -> int:
    """Em que faixa fica uma inclinação (0 = abaixo do primeiro limite)."""
    return bisect.bisect_right(list(edges), g)


def auto_every(length_m: float, width_px: float, min_px: float = 46.0) -> int:
    """De quantos em quantos metros vai uma etiqueta da inclinação por cima do perfil, para
    que caibam (pelo menos `min_px` píxeis cada)."""
    if length_m <= 0 or width_px <= 0:
        return EVERY_STEPS[-1]
    for step in EVERY_STEPS:
        if length_m / step * min_px <= width_px:
            return step
    return EVERY_STEPS[-1]


def chunk_grades(samples: Sequence[Sample], every_m: float) -> list[tuple]:
    """A inclinação média de cada pedaço de `every_m` metros: [(de m, até m, %)]."""
    if len(samples) < 2 or every_m <= 0 or any(s.e is None for s in samples):
        return []
    a, b = samples[0].d, samples[-1].d
    ds = [s.d for s in samples]
    out = []
    lo = a
    while lo < b - 1e-6:
        hi = min(b, lo + every_m)
        if hi - lo < every_m * 0.25 and out:            # um resto pequeno junta-se ao último
            p0, _p1, _g = out.pop()
            lo = p0
        ea = _at(samples, ds, lo)
        eb = _at(samples, ds, hi)
        out.append((lo, hi, (eb - ea) / max(1e-6, hi - lo) * 100.0))
        lo = hi
    return out


def _at(samples: Sequence[Sample], ds: list[float], d: float) -> float:
    i = bisect.bisect_left(ds, d)
    if i <= 0:
        return samples[0].e
    if i >= len(samples):
        return samples[-1].e
    p, q = samples[i - 1], samples[i]
    span = q.d - p.d
    f = 0.0 if span <= 0 else (d - p.d) / span
    return p.e + (q.e - p.e) * f


def sample_at(samples: Sequence[Sample], d: float) -> Sample | None:
    """A amostra (interpolada) na distância `d`."""
    if not samples:
        return None
    pts = [Pt(s.d, s.x, s.y, s.e) for s in samples]
    return _interp(pts, [s.d for s in samples], d)


def climbs_in(db, route_id: str | None, a: float, b: float) -> list:
    """As subidas detetadas na rota que tocam o troço [a, b]."""
    if not route_id:
        return []
    return [c for c in db.climbs(route_id) if c.end_m > a and c.start_m < b]


def snap(d: float, step_m: float) -> float:
    """Arredonda uma distância ao passo das listas de início e fim."""
    if step_m <= 0:
        return d
    return round(d / step_m) * step_m


def km_choices(a: float, b: float, step_m: float, limit: int = 400) -> list[float]:
    """As distâncias que as listas «Início» e «Fim» oferecem, de `a` a `b` (com as pontas)."""
    if b <= a:
        return [a]
    step = max(float(step_m), (b - a) / limit)
    out = [a]
    k = math.floor(a / step) + 1
    while k * step < b - step * 0.2:
        out.append(k * step)
        k += 1
    out.append(b)
    return out
