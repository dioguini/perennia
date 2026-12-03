"""Ciclismo — Pista e Crits (ronda 43).

**Pista** é uma modalidade do ciclismo: um velódromo de 250 m (plano), treinos de pista e
jogos de pista contra bots, todos à medida da tua FTP e da tua curva de potência:

- **Sprint (200 m lançados)** — duas voltas e meia de lançamento e 200 m cronometrados;
- **Quilómetro** — 1 km com partida parada;
- **Perseguição** — 4 km com partida parada;
- **Scratch** — corrida em linha: ganha quem cruzar primeiro a meta ao fim das voltas;
- **Corrida por pontos** — sprints a cada 8 voltas (5-3-2-1 pontos; o último vale o dobro);
- **Tempo race** — a partir da 5.ª volta, o primeiro de cada volta ganha 1 ponto;
- **Eliminação** — já existia (perennia.core.games.Elimination);
- **Omnium** — Scratch, Tempo race, Eliminação e Corrida por pontos seguidas: cada prova dá
  pontos de Omnium pelo lugar (40, 38, 36…) e os pontos da última somam-se.

**Crits**:
- **Crit** — um circuito plano de 1 km com 4 curvas: em cada curva trava-se e sai-se a
  sprintar (as mudanças de velocidade que fazem um crit); aspiração no pelotão;
- **Crit Indoor** — um circuito com **rampas curtas e abruptas** (a rota é gerada e o rolo
  sente-as): a velocidade muda pela inclinação. Corre-se contra bots durante as voltas.

As corridas em pista usam a física do jogo (como a Eliminação): o rolo não precisa de rota. O
Crit Indoor usa a rota gerada (o rolo em simulação) e a posição que o motor da sessão dá.
"""
from __future__ import annotations

import math

from . import physics
from .games import Bot, Game
from .i18n import tr
from .units import hms

TRACK_M = 250.0
CDA_TRACK = 0.25            # posição de pista (aerodinâmica)
CDA_ROAD = 0.32
CRR_TRACK = 0.0025
CRR_ROAD = 0.004
DRAFT_GAIN = 0.30           # na roda, o arrasto cai 30 %
# (as opções: Definições → Avançado → Pista e Crits; `options.apply` põe aqui o valor)
SCRATCH_LAPS = 20           # voltas do Scratch
TEMPO_LAPS = 20             # voltas da Tempo race
POINTS_LAPS = 32            # voltas da Corrida por pontos (sprint a cada 8)
CRIT_LAPS = 20              # voltas do Crit (1 km)
CRIT_CORNER_KMH = 32.0      # a velocidade a que se trava nas curvas do Crit
CRIT_INDOOR_LAPS = 8        # voltas do Crit Indoor (1,2 km)


# =================================================================== rotas geradas


def _oval(length: float, straight_frac: float = 0.36) -> list[tuple[float, float]]:
    """Um oval (duas retas e duas curvas) com `length` metros, em pontos (x, y) de ~1 m."""
    straight = length * straight_frac / 2.0
    r = (length - 2 * straight) / (2 * math.pi)
    pts = []
    n = max(40, int(length))
    for i in range(n + 1):
        d = length * i / n
        if d < straight:
            pts.append((d, -r))
        elif d < straight + math.pi * r:
            a = (d - straight) / r
            pts.append((straight + r * math.sin(a), -r * math.cos(a)))
        elif d < 2 * straight + math.pi * r:
            pts.append((straight - (d - straight - math.pi * r), r))
        else:
            a = (d - 2 * straight - math.pi * r) / r
            pts.append((-r * math.sin(a), r * math.cos(a)))
    return pts


# o perfil do Crit Indoor: (início na volta, comprimento, subida em m) de cada rampa; desce-se
# depois de cada uma, suave, até à seguinte — a volta fecha à mesma altura
CRIT_INDOOR_LAP_M = 1200.0
CRIT_INDOOR_KICKERS = ((150.0, 90.0, 6.5), (520.0, 70.0, 5.0), (860.0, 110.0, 8.0))


def crit_indoor_ele(d: float) -> float:
    d %= CRIT_INDOOR_LAP_M
    ele = 0.0
    kick = CRIT_INDOOR_KICKERS
    for k, (a, ln, rise) in enumerate(kick):
        end = a + ln
        nxt = kick[k + 1][0] if k + 1 < len(kick) else CRIT_INDOOR_LAP_M + kick[0][0]
        if d < a:
            break
        if d <= end:
            return ele + rise * (d - a) / ln
        if d < nxt:                                    # a descida até à rampa seguinte
            down = min(1.0, (d - end) / max(1.0, (nxt - end) * 0.6))
            return ele + rise * (1.0 - down)
        ele += 0.0
    return ele


ROUTES = {"velodrome": ("Velódromo 250 m (Pista)", TRACK_M, None),
          "crit_indoor": ("Crit Indoor · circuito com rampas", CRIT_INDOOR_LAP_M,
                          crit_indoor_ele)}
ORIGIN = (38.7369, -9.1427)        # um sítio qualquer: o mapa da rota não tem estrada


def route_raw(key: str) -> list[tuple[float, float, float]]:
    """Os pontos (lat, lon, ele) de uma das rotas geradas."""
    from . import gpx
    _name, length, ele_fn = ROUTES[key]
    lat0, lon0 = ORIGIN
    cos_lat = math.cos(math.radians(lat0))
    out = []
    pts = _oval(length)
    acc = 0.0
    prev = pts[0]
    for x, y in pts:
        acc += math.hypot(x - prev[0], y - prev[1])
        prev = (x, y)
        ele = ele_fn(acc) if ele_fn else 0.0
        out.append((lat0 + y / gpx._M_PER_DEG_LAT, lon0 + x / (gpx._M_PER_DEG_LON * cos_lat),
                    ele))
    return out


def ensure_route(db, key: str) -> str:
    """A rota gerada (cria-a da primeira vez, ou se a apagaste); devolve o id."""
    from . import climbs as climbs_mod
    from . import gpx
    ids = dict(db.get("generated_routes", {}) or {})
    rid = ids.get(key)
    if rid and db.route(rid) is not None:
        return rid
    # depois de um restauro (as Rotas sem as Definições): reaproveita a que já lá está
    got = db.conn.execute("SELECT id FROM routes WHERE name = ? ORDER BY imported_at LIMIT 1",
                          (ROUTES[key][0],)).fetchone()
    if got is not None:
        ids[key] = got["id"]
        db.set("generated_routes", ids)
        return got["id"]
    points = gpx.resample(route_raw(key), 5.0)
    rid = db.insert_route(ROUTES[key][0], points, climbs_mod.detect(points))
    ids[key] = rid
    db.set("generated_routes", ids)
    return rid


# =================================================================== treinos de pista

TRACK_TAG = "Track"
# (nome, descrição, [(segundos, % FTP início, % FTP fim)]) — clássicos de pista no rolo
TRACK_WORKOUTS: tuple = (
    ("Pista · Sprints lançados", "6 × 200 m lançados: 2 voltas a rolar e 12 s a fundo",
     [(600, 50, 70)] + [(40, 60, 60), (12, 200, 200), (240, 45, 45)] * 6 + [(300, 50, 40)]),
    ("Pista · Perseguição 4 × 1 km", "Ritmo de perseguição: 4 × 70 s a 120 % com recuperação",
     [(600, 50, 75)] + [(70, 120, 120), (300, 50, 50)] * 4 + [(300, 50, 40)]),
    ("Pista · Omnium (resistência e acelerações)",
     "Blocos a ritmo de corrida em pista com acelerações de 10 s, como num scratch",
     [(600, 50, 75)] + ([(50, 90, 90), (10, 160, 160)] * 5 + [(240, 50, 50)]) * 3
     + [(300, 50, 40)]),
    ("Pista · Quilómetro", "Partida parada e 1 km a fundo, 3 vezes",
     [(600, 50, 75), (15, 220, 220), (60, 130, 130), (480, 45, 45), (15, 220, 220),
      (60, 130, 130), (480, 45, 45), (15, 220, 220), (60, 130, 130), (300, 45, 40)]),
)


def ensure_track_workouts(db) -> int:
    """Os treinos de pista da lista do ciclismo (com a tag `Track`). Uma vez só."""
    if db.get("track_workouts_seeded", False):
        return 0
    from . import tags as tags_mod
    n = 0
    have = {str(w["name"]) for w in db.workouts()}    # depois de um restauro: não duplica
    for name, desc, blocks in TRACK_WORKOUTS:
        if name in have:
            continue
        steps = []
        for secs, lo, hi in blocks:
            steps.append({"kind": "steady" if lo == hi else "ramp", "duration_s": secs,
                          "target_type": "power_pct", "target_lo": lo / 100.0,
                          "target_hi": hi / 100.0, "cadence_lo": None, "cadence_hi": None,
                          "text_cue": None})
        wid = db.insert_workout(name, steps, "perennia", desc)
        tags_mod.set_workout_tags(db, "cycling", str(wid), [TRACK_TAG])
        n += 1
    db.set("track_workouts_seeded", True)
    return n


def track_workouts(db) -> list[dict]:
    """Os treinos de ciclismo com a tag `Track` (os da Perennia e os teus)."""
    ids = {r["workout_id"] for r in db.conn.execute(
        "SELECT workout_id FROM workout_tags WHERE sport = 'cycling' AND tag = ?",
        (TRACK_TAG,))} if _has(db, "workout_tags") else set()
    return [w for w in db.workouts() if str(w["id"]) in ids]


def _has(db, table: str) -> bool:
    return db.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                           (table,)).fetchone() is not None


# ==================================================================== corridas em pelotão


class PackRace(Game):
    """Base das corridas em pista e do Crit: o atleta e os bots numa volta de `LAP_M` metros,
    com aspiração (atrás de outro a menos de 6 m, o arrasto cai 30 %) e, no Crit, curvas onde
    se trava (`CORNERS`, a `CORNER_KMH`). Física a 4 Hz, sem rota (o rolo não muda)."""

    has_duration = False
    LAP_M = TRACK_M
    LAPS = 20
    CDA = CDA_TRACK
    CRR = CRR_TRACK
    DRAFT_M = 6.0
    CORNERS: tuple = ()
    CORNER_KMH: float | None = None
    START_MPS = 8.0

    LAPS_OPT: str | None = None        # a constante (opção) com o número de voltas

    def setup(self) -> None:
        if self.LAPS_OPT:                  # a opção das voltas (o Omnium muda-as depois)
            self.LAPS = max(1, int(globals()[self.LAPS_OPT]))
        self.dist = 0.0
        self.speed = self.START_MPS
        for b in self.bots:
            b.dist = self.rng.uniform(-3, 3)
            b.speed = self.START_MPS
            b.score = 0.0
            b.out_at = None
        self.mass = self.weight + 8.0
        self.points = 0.0
        self.bot_points = {b.name: 0.0 for b in self.bots}
        self.laps_done = 0
        self.target_w = None
        self.order_at_finish: list[str] = []

    # ---- pelotão
    def _alive(self) -> list[Bot]:
        return [b for b in self.bots if b.out_at is None]

    def _cda(self, mine: float, others: list[float]) -> float:
        for o in others:
            if 0.5 < o - mine < self.DRAFT_M:
                return self.CDA * (1 - DRAFT_GAIN)
        return self.CDA

    def _corner_cap(self, before: float, after: float, v: float) -> float:
        """Passou uma curva entre `before` e `after`? A velocidade desce à da curva."""
        if not self.CORNERS or self.CORNER_KMH is None:
            return v
        cap = self.CORNER_KMH / 3.6
        a, z = before % self.LAP_M, after % self.LAP_M
        for c in self.CORNERS:
            crossed = (a <= c < z) if z >= a else (c >= a or c < z)
            if crossed and v > cap:
                return cap
        return v

    def _bot_rel(self, b: Bot, behind: int, alive: int, to_line: float) -> float:
        """Quanto (× FTP) o bot quer pôr agora: ritmo de pelotão e ataques no fim."""
        rel = self.rng.uniform(0.82, 0.98)
        if to_line < 160:
            rel = self.rng.uniform(1.4, 1.9)                 # o sprint
        elif self.CORNERS and self._after_corner(b.dist):
            rel = self.rng.uniform(1.3, 1.7)                 # sair da curva
        return rel

    def _after_corner(self, d: float) -> bool:
        pos = d % self.LAP_M
        return any(0 <= pos - c < 60 for c in self.CORNERS)

    def _physics(self, power: float) -> None:
        alive = self._alive()
        positions = [self.dist] + [b.dist for b in alive]
        for _ in range(4):
            cda = self._cda(self.dist, positions)
            v = physics.step_velocity(self.mass, cda, self.CRR, self.speed, power, 0.0, 0.25)
            nd = self.dist + v * 0.25
            self.speed = self._corner_cap(self.dist, nd, v)
            self.dist = nd
            for b in alive:
                bcda = self._cda(b.dist, positions)
                v = physics.step_velocity(self.mass, bcda, self.CRR, b.speed, b.power, 0.0,
                                          0.25)
                nd = b.dist + v * 0.25
                b.speed = self._corner_cap(b.dist, nd, v)
                b.dist = nd
            positions = [self.dist] + [b.dist for b in alive]

    def total_m(self) -> float:
        return self.LAPS * self.LAP_M

    def order(self) -> list[tuple[float, str, bool]]:
        """(distância, nome, sou eu) por ordem na corrida (o primeiro primeiro)."""
        rows = [(self.dist, tr("Eu", "Me"), True)] + [(b.dist, b.name, False)
                                                      for b in self._alive()]
        rows.sort(key=lambda r: -r[0])
        return rows

    def my_pos(self) -> int:
        return next(i for i, r in enumerate(self.order()) if r[2]) + 1

    def on_lap(self, lap: int) -> list[tuple[str, dict]]:
        """O primeiro acabou de fechar a volta `lap` (1, 2…): pontos, cortes…"""
        return []

    def _tick(self, power: float) -> list[tuple[str, dict]]:
        ev: list[tuple[str, dict]] = []
        alive = self._alive()
        leader = max([self.dist] + [b.dist for b in alive])
        to_line = self.total_m() - leader
        to_sprint = self.next_line() - leader
        for b in alive:
            behind = sum(1 for o in alive if o.dist > b.dist) + (1 if self.dist > b.dist else 0)
            self._bot_effort(b, self._bot_rel(b, behind, len(alive) + 1,
                                              min(to_line, to_sprint)))
        self._physics(power)
        leader = max([self.dist] + [b.dist for b in self._alive()])
        while self.laps_done < self.LAPS and leader >= (self.laps_done + 1) * self.LAP_M:
            self.laps_done += 1
            ev += self.on_lap(self.laps_done)
            if self.finished:
                return ev
        self.score = self.points if self.uses_points() else self.dist
        for b in self.bots:
            b.score = self.bot_points.get(b.name, 0.0) if self.uses_points() else b.dist
        if self.laps_done >= self.LAPS:
            self.order_at_finish = [r[1] for r in self.order()]
            ev += self.finish_race()
            return ev
        pos = self.my_pos()
        n = len(self.order())
        self.headline = self.status_text(pos, n, leader)
        self.detail = tr("{kmh} km/h · volta {l}/{n}{d}", "{kmh} km/h · lap {l}/{n}{d}",
                         kmh=f"{self.speed * 3.6:.1f}", l=min(self.LAPS, self.laps_done + 1),
                         n=self.LAPS, d=tr(" · na roda", " · drafting")
                         if self._cda(self.dist, [b.dist for b in self._alive()]) < self.CDA
                         else "")
        self.mood = "good" if pos == 1 else ("warn" if pos <= 3 else "neutral")
        self.progress = min(1.0, leader / self.total_m())
        return ev

    def next_line(self) -> float:
        """A próxima linha que conta (sprint, corte, meta) — os bots atacam antes dela."""
        return self.total_m()

    def status_text(self, pos: int, n: int, leader: float) -> str:
        return tr("{p}.º de {n} · faltam {l} voltas", "{p} of {n} · {l} laps to go", p=pos,
                  n=n, l=max(0, self.LAPS - self.laps_done))

    def finish_race(self) -> list[tuple[str, dict]]:
        """Ao fim das voltas: o lugar (pelos pontos, e na meta para desempatar)."""
        order = self.order_at_finish
        if self.uses_points():
            names = [tr("Eu", "Me")] + [b.name for b in self.bots]
            pts = {tr("Eu", "Me"): self.points, **self.bot_points}
            names.sort(key=lambda nm: (-pts.get(nm, 0.0),
                                       order.index(nm) if nm in order else 99))
            self.rank = names.index(tr("Eu", "Me")) + 1
        else:
            self.rank = order.index(tr("Eu", "Me")) + 1 if tr("Eu", "Me") in order else None
        self.won = self.rank == 1
        return [("game_judge", {"ok": bool(self.won),
                                "text": tr("{p}.º lugar!", "Place {p}!", p=self.rank)})] \
            + self.end()

    def _final_rank(self) -> None:
        if self.rank is None:
            self.rank = self.my_pos()
            self.won = self.rank == 1

    def standings(self):
        if self.uses_points():
            rows = [(tr("Eu", "Me"), self.points, True)] + [
                (b.name, self.bot_points.get(b.name, 0.0), False) for b in self.bots]
        else:
            rows = [(tr("Eu", "Me"), self.dist, True)] + [(b.name, b.dist, False)
                                                         for b in self.bots]
        rows.sort(key=lambda r: -r[1])
        return rows

    POINTS = False                  # a pontuação são pontos (senão, metros)

    def uses_points(self) -> bool:
        return self.POINTS

    def format_score(self, v: float) -> str:
        return self.score_text(v)

    @classmethod
    def score_text(cls, v: float) -> str:
        return f"{v:.0f} pts" if cls.POINTS else f"{v:.0f} m"

    def summary_text(self) -> str:
        return tr("{p}.º de {n}", "{p} of {n}", p=self.rank or "—", n=len(self.bots) + 1) + (
            f" · {self.points:.0f} pts" if self.uses_points() else "")

    def _crossing_order(self) -> list[str]:
        return [r[1] for r in self.order()]

    def _award(self, table: tuple) -> list[str]:
        """Dá os pontos `table` pela ordem de agora (5, 3, 2, 1…); devolve quem os ganhou."""
        names = self._crossing_order()
        for nm, p in zip(names, table):
            if nm == tr("Eu", "Me"):
                self.points += p
            else:
                self.bot_points[nm] = self.bot_points.get(nm, 0.0) + p
        return names[:len(table)]


class Scratch(PackRace):
    key = "scratch"
    LAPS = 20
    LAPS_OPT = "SCRATCH_LAPS"


class TempoRace(PackRace):
    """A partir da 5.ª volta, o primeiro de cada volta ganha 1 ponto."""
    key = "tempo_race"
    LAPS = 20
    LAPS_OPT = "TEMPO_LAPS"
    FROM_LAP = 5

    POINTS = True

    def next_line(self) -> float:
        return (self.laps_done + 1) * self.LAP_M if self.laps_done + 1 >= self.FROM_LAP \
            else self.total_m()

    def on_lap(self, lap: int):
        if lap < self.FROM_LAP:
            return []
        won = self._award((1,))
        return [("game_cue", {"text": tr("Volta {l}: ponto para {n}", "Lap {l}: point to {n}",
                                         l=lap, n=won[0] if won else "—")})]


class PointsRace(PackRace):
    """Sprints a cada 8 voltas: 5-3-2-1 pontos (o último sprint vale o dobro)."""
    key = "points_race"
    LAPS = 32
    LAPS_OPT = "POINTS_LAPS"
    EVERY = 8
    TABLE = (5, 3, 2, 1)

    POINTS = True

    def next_line(self) -> float:
        nxt = ((self.laps_done // self.EVERY) + 1) * self.EVERY
        return nxt * self.LAP_M

    def on_lap(self, lap: int):
        if lap % self.EVERY:
            return []
        mult = 2 if lap == self.LAPS else 1
        won = self._award(tuple(p * mult for p in self.TABLE))
        return [("game_cue", {"text": tr("Sprint: {w}", "Sprint: {w}", w=", ".join(won))})]


class EliminationRace(PackRace):
    """A eliminação do Omnium: a cada duas voltas sai o último."""
    key = "elimination_race"
    LAPS = 1000                     # acaba quando só sobra um
    EVERY = 2

    def next_line(self) -> float:
        return ((self.laps_done // self.EVERY) + 1) * self.EVERY * self.LAP_M

    def on_lap(self, lap: int):
        if lap % self.EVERY:
            return []
        order = self.order()
        last = order[-1]
        if last[2]:
            self.rank = len(order)
            self.won = False
            self.order_at_finish = [r[1] for r in order]
            return [("game_judge", {"ok": False, "text": tr("Eliminado em {p}.º",
                                                            "Eliminated in {p}", p=self.rank)})
                    ] + self.end()
        for b in self.bots:
            if b.name == last[1]:
                b.out_at = self.t
        if not self._alive():
            self.rank, self.won = 1, True
            self.order_at_finish = [r[1] for r in self.order()]
            return [("game_judge", {"ok": True, "text": tr("Ganhaste a eliminação!",
                                                           "You won the elimination!")})
                    ] + self.end()
        return [("game_cue", {"text": tr("{n} eliminado", "{n} eliminated", n=last[1])})]

    def status_text(self, pos: int, n: int, leader: float) -> str:
        return tr("{p}.º de {n} · corte a {m} m", "{p} of {n} · cut in {m} m", p=pos, n=n,
                  m=int(max(0.0, self.next_line() - leader)))


class Crit(PackRace):
    """Crit: circuito plano de 1 km com 4 curvas; trava-se em cada curva e sai-se a sprintar."""
    key = "crit"
    LAP_M = 1000.0
    LAPS = 20
    LAPS_OPT = "CRIT_LAPS"
    CDA = CDA_ROAD
    CRR = CRR_ROAD
    CORNERS = (0.0, 250.0, 500.0, 750.0)
    CORNER_KMH = 32.0

    def setup(self) -> None:
        super().setup()
        self.CORNER_KMH = float(CRIT_CORNER_KMH)

    def status_text(self, pos: int, n: int, leader: float) -> str:
        nxt = min((c - self.dist % self.LAP_M) % self.LAP_M for c in self.CORNERS)
        return tr("{p}.º de {n} · curva a {m} m · faltam {l} voltas",
                  "{p} of {n} · corner in {m} m · {l} laps to go", p=pos, n=n, m=int(nxt),
                  l=max(0, self.LAPS - self.laps_done))


class Omnium(Game):
    """Scratch, Tempo race, Eliminação e Corrida por pontos, seguidas. Cada prova dá pontos de
    Omnium pelo lugar (40, 38, 36…); os pontos da Corrida por pontos somam-se no fim."""

    key = "omnium"
    has_duration = False
    EVENTS = (("scratch", 10), ("tempo_race", 10), ("elimination_race", 0),
              ("points_race", 16))

    def setup(self) -> None:
        self.event_i = 0
        self.omnium = {tr("Eu", "Me"): 0.0, **{b.name: 0.0 for b in self.bots}}
        self.current: PackRace | None = None
        self._start_event()

    def _start_event(self) -> None:
        key, laps = self.EVENTS[self.event_i]
        cls = TRACK_CLASSES[key]
        ev = cls(self.ftp, self.weight, minutes=self.minutes, bots=0, seed=self.seed + self.event_i,
                 level=self.level)
        ev.bots = self.bots
        for b in ev.bots:                          # descansam entre provas
            b.wbal = b.wmax
            b.out_at = None
        ev.setup()
        if laps:
            ev.LAPS = laps
        self.current = ev

    def _place_points(self, ev: PackRace) -> None:
        order = ev.order_at_finish or [r[1] for r in ev.order()]
        if ev.uses_points():
            pts = {tr("Eu", "Me"): ev.points, **ev.bot_points}
            order = sorted(pts, key=lambda nm: (-pts[nm], order.index(nm)
                                                if nm in order else 99))
        elif isinstance(ev, EliminationRace):
            out = sorted([b for b in self.bots if b.out_at is not None],
                         key=lambda b: -(b.out_at or 0))
            alive = [r[1] for r in ev.order()]
            order = alive + [b.name for b in out]
            if ev.rank and not ev.won:                 # saí eu: fico no meu lugar
                me = tr("Eu", "Me")
                order = [nm for nm in order if nm != me]
                order.insert(ev.rank - 1, me)
        for i, nm in enumerate(order):
            self.omnium[nm] = self.omnium.get(nm, 0.0) + max(0, 40 - 2 * i)
        if ev.uses_points() and ev.key == "points_race":
            self.omnium[tr("Eu", "Me")] += ev.points
            for nm, p in ev.bot_points.items():
                self.omnium[nm] = self.omnium.get(nm, 0.0) + p

    def _tick(self, power: float) -> list[tuple[str, dict]]:
        ev = self.current
        out = ev.tick(1.0, power)
        self.headline = f"{ev.title} · " + ev.headline
        self.detail = ev.detail
        self.mood, self.progress = ev.mood, (self.event_i + ev.progress) / len(self.EVENTS)
        if not ev.finished:
            return [x for x in out if x[0] != "game_over"]
        self._place_points(ev)
        res = [x for x in out if x[0] != "game_over"]
        self.event_i += 1
        if self.event_i >= len(self.EVENTS):
            self.score = self.omnium[tr("Eu", "Me")]
            for b in self.bots:
                b.score = self.omnium.get(b.name, 0.0)
            better = sum(1 for b in self.bots if b.score > self.score)
            self.rank, self.won = better + 1, better == 0
            return res + self.end()
        from .i18n import t
        res.append(("game_cue", {"text": tr("Omnium: {e} a seguir · {p} pontos",
                                           "Omnium: {e} next · {p} points",
                                           e=t(f"game.{self.EVENTS[self.event_i][0]}"),
                                           p=f"{self.omnium[tr('Eu', 'Me')]:.0f}")}))
        self._start_event()
        return res

    def _final_rank(self) -> None:
        if self.rank is None:
            better = sum(1 for b in self.bots if self.omnium.get(b.name, 0) >
                         self.omnium.get(tr("Eu", "Me"), 0))
            self.rank, self.won = better + 1, better == 0

    def standings(self):
        rows = [(nm, p, nm == tr("Eu", "Me")) for nm, p in self.omnium.items()]
        rows.sort(key=lambda r: -r[1])
        return rows

    def format_score(self, v: float) -> str:
        return self.score_text(v)

    @classmethod
    def score_text(cls, v: float) -> str:
        return f"{v:.0f} pts"

    def summary_text(self) -> str:
        return tr("Omnium: {p}.º de {n} · {s} pontos", "Omnium: {p} of {n} · {s} points",
                  p=self.rank or "—", n=len(self.bots) + 1,
                  s=f"{self.omnium.get(tr('Eu', 'Me'), 0):.0f}")

    def snapshot(self) -> dict:                       # a meio de uma prova não se retoma
        return {"event_i": self.event_i, "omnium": self.omnium, "t": self.t,
                "score": self.score}

    def restore(self, snap: dict) -> None:
        self.event_i = int(snap.get("event_i", 0))
        self.omnium = dict(snap.get("omnium") or self.omnium)
        self.t = float(snap.get("t", 0.0))
        self._start_event()


# ====================================================================== contrarrelógios


class TrackTimeTrial(Game):
    """Contrarrelógio em pista: `LEAD_M` metros de lançamento (sem cronómetro) e `DIST_M`
    cronometrados. Os bots têm o tempo que a curva de potência deles dá para essa duração."""

    has_duration = False
    higher_is_better = False
    DIST_M = 1000.0
    LEAD_M = 0.0

    def setup(self) -> None:
        self.dist = 0.0
        self.speed = 0.5 if self.LEAD_M <= 0 else 8.0
        self.mass = self.weight + 8.0
        self.t0: float | None = 0.0 if self.LEAD_M <= 0 else None
        self.my_time: float | None = None
        self.bot_times = {b.name: self._predict(b) for b in self.bots}
        self.target_w = None

    def _predict(self, b: Bot) -> float:
        """O tempo de um bot: a potência que aguenta durante esse tempo (iterado)."""
        guess = self.DIST_M / 14.0
        for _ in range(5):
            from .games import capacity_at
            watts = capacity_at(self.curve, guess) * b.ftp / self.ftp * (0.9 + 0.1 * b.skill)
            v = physics.speed_from_power(self.mass, CDA_TRACK, CRR_TRACK, watts, 0.0)
            guess = self.DIST_M / max(1.0, v) + (2.5 if self.LEAD_M <= 0 else 0.0)
        return guess

    def _tick(self, power: float) -> list[tuple[str, dict]]:
        for k in range(4):
            self.speed = physics.step_velocity(self.mass, CDA_TRACK, CRR_TRACK, self.speed,
                                               power, 0.0, 0.25)
            prev = self.dist
            self.dist += self.speed * 0.25
            if self.t0 is None and self.dist >= self.LEAD_M:
                frac = (self.LEAD_M - prev) / max(1e-6, self.dist - prev)
                self.t0 = self.t - 1.0 + (k + frac) * 0.25
            if self.t0 is not None and self.dist >= self.LEAD_M + self.DIST_M:
                frac = (self.LEAD_M + self.DIST_M - prev) / max(1e-6, self.dist - prev)
                self.my_time = self.t - 1.0 + (k + frac) * 0.25 - self.t0
                break
        if self.my_time is not None:
            self.score = self.my_time
            better = sum(1 for v in self.bot_times.values() if v < self.my_time)
            self.rank, self.won = better + 1, better == 0
            return [("game_judge", {"ok": bool(self.won),
                                    "text": tr("{t} · {p}.º lugar", "{t} · place {p}",
                                               t=self.fmt_time(self.my_time), p=self.rank)})
                    ] + self.end()
        if self.t0 is None:
            self.headline = tr("Lançamento: faltam {m} m", "Lead-in: {m} m to go",
                               m=int(self.LEAD_M - self.dist))
            self.progress = self.dist / max(1.0, self.LEAD_M)
        else:
            left = self.LEAD_M + self.DIST_M - self.dist
            self.headline = tr("{t} · faltam {m} m", "{t} · {m} m to go",
                               t=self.fmt_time(self.t - self.t0), m=int(left))
            self.progress = 1 - left / self.DIST_M
            best = min(self.bot_times.values()) if self.bot_times else None
            if best is not None:
                ahead = (self.dist - self.LEAD_M) - self.DIST_M * (self.t - self.t0) / best
                self.mood = "good" if ahead >= 0 else "warn"
        self.detail = tr("{kmh} km/h", "{kmh} km/h", kmh=f"{self.speed * 3.6:.1f}")
        return []

    def _final_rank(self) -> None:
        if self.rank is None and self.my_time is None:   # parou antes de acabar
            self.rank, self.won = len(self.bots) + 1, False

    @staticmethod
    def fmt_time(s: float) -> str:
        return f"{s:.2f} s" if s < 60 else f"{int(s // 60)}:{s % 60:05.2f}"

    @classmethod
    def score_text(cls, v: float) -> str:
        return cls.fmt_time(v)

    def result(self) -> dict:
        r = super().result()
        r["score"] = round(self.score, 2) if self.my_time is not None else None
        return r

    def standings(self):
        rows = [(nm, v, False) for nm, v in self.bot_times.items()]
        if self.my_time is not None:
            rows.append((tr("Eu", "Me"), self.my_time, True))
        rows.sort(key=lambda r: r[1])
        return rows

    def format_score(self, v: float) -> str:
        return self.fmt_time(v)

    def summary_text(self) -> str:
        return (self.fmt_time(self.my_time) if self.my_time is not None
                else tr("não acabado", "not finished")) + (
            tr(" · {p}.º de {n}", " · {p} of {n}", p=self.rank, n=len(self.bots) + 1)
            if self.rank else "")


class FlyingSprint(TrackTimeTrial):
    key = "sprint200"
    DIST_M = 200.0
    LEAD_M = 625.0


class Kilo(TrackTimeTrial):
    key = "kilo"
    DIST_M = 1000.0


class Pursuit(TrackTimeTrial):
    key = "pursuit"
    DIST_M = 4000.0


# ======================================================================== Crit Indoor


class CritIndoor(Game):
    """O circuito com rampas curtas e abruptas (rota gerada: o rolo sente as rampas). A tua
    posição vem do motor da sessão; os bots andam no mesmo perfil. Ganha quem acabar as voltas
    primeiro."""

    key = "crit_indoor"
    has_duration = False
    observes_route = True
    route_key = "crit_indoor"
    LAPS = 8

    def setup(self) -> None:
        self.LAPS = max(1, int(CRIT_INDOOR_LAPS))
        self.mass = self.weight + 8.0
        self.my_dist = 0.0
        self._last_pos: float | None = None
        for b in self.bots:
            b.dist = self.rng.uniform(-4, 4)
            b.speed = 7.0
        self.target_w = None

    def total_m(self) -> float:
        return self.LAPS * CRIT_INDOOR_LAP_M

    @staticmethod
    def grade_at(d: float) -> float:
        h = 2.0
        return (crit_indoor_ele(d + h) - crit_indoor_ele(d - h)) / (2 * h)

    def observe(self, pos_m: float, t_s: float, speed_mps: float):
        if self._last_pos is not None:
            step = pos_m - self._last_pos
            if step < -CRIT_INDOOR_LAP_M / 2:                # deu a volta à rota
                step += CRIT_INDOOR_LAP_M
            if 0 <= step < 100:
                self.my_dist += step
        self._last_pos = pos_m
        return []

    def _tick(self, power: float) -> list[tuple[str, dict]]:
        for b in self.bots:
            g = self.grade_at(b.dist)
            rel = self.rng.uniform(1.25, 1.6) if g > 0.03 else self.rng.uniform(0.8, 0.95)
            if self.total_m() - b.dist < 300:
                rel = self.rng.uniform(1.3, 1.7)
            self._bot_effort(b, rel)
            for _ in range(4):
                b.speed = physics.step_velocity(self.mass, CDA_ROAD, CRR_ROAD, b.speed,
                                                b.power, self.grade_at(b.dist), 0.25)
                b.dist += b.speed * 0.25
            b.score = b.dist
        self.score = self.my_dist
        rows = sorted([(self.my_dist, True)] + [(b.dist, False) for b in self.bots],
                      key=lambda r: -r[0])
        pos = next(i for i, r in enumerate(rows) if r[1]) + 1
        if rows[0][0] >= self.total_m():
            self.rank, self.won = pos, pos == 1
            return [("game_judge", {"ok": self.won, "text": tr("{p}.º lugar!", "Place {p}!",
                                                                p=pos)})] + self.end()
        lap = int(self.my_dist // CRIT_INDOOR_LAP_M) + 1
        here = self.my_dist % CRIT_INDOOR_LAP_M
        nxt = min(((a - here) % CRIT_INDOOR_LAP_M, rise / ln * 100)
                  for a, ln, rise in CRIT_INDOOR_KICKERS)
        self.headline = tr("{p}.º de {n} · volta {l}/{t}", "{p} of {n} · lap {l}/{t}",
                           p=pos, n=len(rows), l=min(lap, self.LAPS), t=self.LAPS)
        self.detail = tr("rampa de {g:.0f} % a {m} m", "{g:.0f} % kicker in {m} m",
                         g=nxt[1], m=int(nxt[0]))
        self.mood = "good" if pos == 1 else ("warn" if pos <= 3 else "neutral")
        self.progress = min(1.0, self.my_dist / self.total_m())
        return []

    def _final_rank(self) -> None:
        if self.rank is None:
            self.rank = 1 + sum(1 for b in self.bots if b.dist > self.my_dist)
            self.won = self.rank == 1

    def standings(self):
        rows = [(tr("Eu", "Me"), self.my_dist, True)] + [(b.name, b.dist, False)
                                                        for b in self.bots]
        rows.sort(key=lambda r: -r[1])
        return rows

    def format_score(self, v: float) -> str:
        return self.score_text(v)

    @classmethod
    def score_text(cls, v: float) -> str:
        return f"{v / 1000:.2f} km"

    def summary_text(self) -> str:
        return tr("{p}.º de {n} · {t}", "{p} of {n} · {t}", p=self.rank or "—",
                  n=len(self.bots) + 1, t=hms(self.t))


TRACK_CLASSES = {c.key: c for c in (FlyingSprint, Kilo, Pursuit, Scratch, TempoRace,
                                    PointsRace, EliminationRace, Omnium, Crit, CritIndoor)}
# a ordem dos menus (a Eliminação clássica está em perennia.core.games)
TRACK_GAMES = ("sprint200", "kilo", "pursuit", "scratch", "tempo_race", "points_race",
               "elimination_race", "omnium")
CRIT_GAMES = ("crit", "crit_indoor")
NAMES = {"sprint200": ("Sprint · 200 m lançados", "Sprint · flying 200 m"),
         "kilo": ("Quilómetro", "Kilo"), "pursuit": ("Perseguição 4 km", "4 km pursuit"),
         "scratch": ("Scratch", "Scratch race"), "tempo_race": ("Tempo race", "Tempo race"),
         "points_race": ("Corrida por pontos", "Points race"),
         "elimination_race": ("Eliminação de pista", "Track elimination"),
         "omnium": ("Omnium", "Omnium"), "crit": ("Crit", "Crit"),
         "crit_indoor": ("Crit Indoor", "Indoor Crit")}
DESCS = {
    "sprint200": ("2,5 voltas de lançamento e 200 m a fundo, cronometrados",
                  "2.5 laps of lead-in and an all-out timed 200 m"),
    "kilo": ("1 km com partida parada: o mais depressa possível",
             "1 km from a standing start, as fast as you can"),
    "pursuit": ("4 km com partida parada contra o tempo dos bots",
                "4 km from a standing start against the bots' times"),
    "scratch": ("20 voltas em pelotão: ganha quem cruzar primeiro a meta",
                "20 laps in a bunch: first across the line wins"),
    "tempo_race": ("A partir da 5.ª volta, o primeiro de cada volta ganha 1 ponto",
                   "From lap 5, the first across each lap scores 1 point"),
    "points_race": ("32 voltas, sprint a cada 8 (5-3-2-1; o último vale o dobro)",
                    "32 laps, a sprint every 8 (5-3-2-1; the last counts double)"),
    "elimination_race": ("A cada duas voltas sai o último", "Every two laps the last is out"),
    "omnium": ("Scratch, Tempo race, Eliminação e Corrida por pontos seguidas",
               "Scratch, Tempo race, Elimination and Points race in a row"),
    "crit": ("Circuito de 1 km com 4 curvas: trava-se e sai-se a sprintar",
             "1 km circuit with 4 corners: brake and sprint out"),
    "crit_indoor": ("Circuito com rampas curtas e abruptas (o rolo sente-as)",
                    "Circuit with short, abrupt kickers (the trainer feels them)"),
}


# registo nos jogos (vale nas duas ordens de importação: games → track_games ou o contrário)
from . import games as _games  # noqa: E402

_games.CLASSES.update(TRACK_CLASSES)
