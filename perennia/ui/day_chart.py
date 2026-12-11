"""O gráfico do dia (ronda 48): as fases do sono, o stress, a FC e a HRV ao longo de 24 h, com
os valores do dia por baixo (a Body Battery, o sono, o stress, a FC, a HRV). Abre-se no dia do
calendário e no Diário de saúde; ←/→ (ou os botões em baixo) mudam de dia."""
from __future__ import annotations

from datetime import date, timedelta

import pyglet
import pyglet.shapes
from pyglet.window import key

from perennia.core import intraday as ida
from perennia.core import options
from perennia.core.i18n import tr
from perennia.gfx.compat import label as make_label, line as make_line
from perennia.ui.app import Screen
from perennia.ui.widgets import DIM, GRID, PANEL, Item, fit_text, text_px

# as cores das fases (de cima para baixo: acordado, REM, leve, profundo), como no Garmin Connect
STAGE_COLORS = {"awake": (236, 128, 170), "rem": (156, 96, 214), "light": (86, 140, 226),
                "deep": (28, 62, 150)}
# o stress: descanso, baixo, médio, alto
STRESS_COLORS = ((84, 148, 232), (246, 184, 64), (240, 132, 44), (220, 72, 44))
HR_COLOR = (206, 44, 70)
HRV_COLOR = (40, 164, 120)


def stage_name(st: str) -> str:
    return {"awake": tr("acordado", "awake"), "rem": "REM", "light": tr("leve", "light"),
            "deep": tr("profundo", "deep")}.get(st, st)


def hm(minutes: float) -> str:
    m = int(round(minutes))
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


def stress_level(db, v: float) -> int:
    """0 descanso, 1 baixo, 2 médio, 3 alto (os limites são opções)."""
    lims = (int(options.get(db, "day_stress_low")), int(options.get(db, "day_stress_mid")),
            int(options.get(db, "day_stress_high")))
    return sum(1 for lim in lims if v >= lim)


class DayChart:
    """O desenho: a faixa do sono em cima (quatro alturas, uma por fase) e, por baixo, o stress em
    barras (cor pelo nível), a FC numa linha e a HRV em pontos; as horas no eixo de baixo."""

    BARS = 288                       # fatias de 5 min
    SEGS = 96                        # retângulos do sono
    HRV_PTS = 120
    TICKS = 9                        # de 3 em 3 h
    SLEEP_H = 64

    def __init__(self, batch=None):
        self.batch = b = batch or pyglet.graphics.Batch()
        self.bg = pyglet.shapes.Rectangle(0, 0, 1, 1, color=PANEL[:3], batch=b)
        self.sep = pyglet.shapes.Rectangle(0, 0, 1, 1, color=GRID[:3], batch=b)
        self.segs = [pyglet.shapes.Rectangle(0, 0, 1, 1, color=(0, 0, 0), batch=b)
                     for _ in range(self.SEGS)]
        self.bars = [pyglet.shapes.Rectangle(0, 0, 1, 1, color=STRESS_COLORS[0], batch=b)
                     for _ in range(self.BARS)]
        self.hr = [make_line(0, 0, 0, 0, thickness=2, color=HR_COLOR, batch=b)
                   for _ in range(self.BARS)]
        self.hrv = [pyglet.shapes.Rectangle(0, 0, 4, 4, color=HRV_COLOR, batch=b)
                    for _ in range(self.HRV_PTS)]
        self.ticks = [make_label("", font_size=10, color=DIM, anchor_x="center",
                                 anchor_y="top", batch=b) for _ in range(self.TICKS)]
        self.grid = [pyglet.shapes.Rectangle(0, 0, 1, 1, color=GRID[:3], batch=b)
                     for _ in range(self.TICKS)]
        self.stage_labs = [make_label("", font_size=9, color=DIM, anchor_x="right",
                                      anchor_y="center", batch=b) for _ in ida.STAGES]
        self.left_labs = [make_label("", font_size=9, color=DIM, anchor_x="right",
                                     anchor_y="center", batch=b) for _ in range(2)]
        self.right_labs = [make_label("", font_size=9, color=HR_COLOR + (255,),
                                      anchor_x="left", anchor_y="center", batch=b)
                           for _ in range(2)]
        self.empty = make_label("", font_size=13, color=DIM, anchor_x="center",
                                anchor_y="center", batch=b)
        # a legenda, por baixo do gráfico: um quadrado com a cor e o nome
        self.leg_sq = [pyglet.shapes.Rectangle(0, 0, 10, 10, color=(0, 0, 0), batch=b)
                       for _ in range(10)]
        self.leg_lab = [make_label("", font_size=10, color=DIM, anchor_y="center", batch=b)
                        for _ in range(10)]

    @staticmethod
    def _hide(shapes) -> None:
        for s in shapes:
            s.opacity = 0

    def set(self, db, data: dict, x: float, y: float, w: float, h: float) -> None:
        self.bg.x, self.bg.y, self.bg.width, self.bg.height = x, y, w, h
        pad_l, pad_r, pad_b, pad_t = 70, 52, 22, 10
        cx, cw = x + pad_l, max(10.0, w - pad_l - pad_r)
        span = (data["end"] - data["start"]).total_seconds() / 60.0
        # a faixa do sono, em cima
        sy = y + h - pad_t - self.SLEEP_H
        lane = self.SLEEP_H / len(ida.STAGES)
        segs = data[ida.SLEEP]
        for i, r in enumerate(self.segs):
            if i >= len(segs):
                r.opacity = 0
                continue
            a, b, st = segs[i]
            k = ida.STAGES.index(st)
            r.opacity = 255
            r.color = STAGE_COLORS[st]
            r.x, r.width = cx + a / span * cw, max(1.0, (b - a) / span * cw)
            r.y, r.height = sy + (len(ida.STAGES) - 1 - k) * lane + 1, lane - 2
        for k, lab in enumerate(self.stage_labs):
            lab.text = stage_name(ida.STAGES[k])
            lab.x, lab.y = cx - 8, sy + (len(ida.STAGES) - 1 - k + 0.5) * lane
        self.sep.x, self.sep.y, self.sep.width, self.sep.height = cx, sy - 8, cw, 1
        # o stress (barras, 0–100) e a FC (linha, escala própria), por baixo
        py, ph = y + pad_b, max(10.0, sy - 16 - (y + pad_b))
        st = ida.buckets(data[ida.STRESS], self.BARS, span)
        bw = cw / self.BARS
        for k, bar in enumerate(self.bars):
            v = st[k]
            if v is None:
                bar.opacity = 0
                continue
            bar.opacity = 220
            bar.color = STRESS_COLORS[stress_level(db, v)]
            bar.x, bar.y = cx + k * bw, py
            bar.width, bar.height = max(1.0, bw - 0.3), max(1.0, v / 100.0 * ph)
        self.left_labs[0].text, self.left_labs[1].text = "stress 100", "0"
        self.left_labs[0].x = self.left_labs[1].x = cx - 8
        self.left_labs[0].y, self.left_labs[1].y = py + ph - 6, py + 6
        hr = ida.buckets(data[ida.HR], self.BARS, span)
        vals = [v for v in hr if v is not None]
        if vals:
            lo, hi = min(vals), max(vals)
            lo, hi = max(0.0, lo - 5), hi + 5

            def yv(v: float) -> float:
                return py + (v - lo) / max(1.0, hi - lo) * ph
            prev = None
            for k, ln in enumerate(self.hr):
                v = hr[k]
                if v is None or prev is None:
                    ln.opacity = 0
                else:
                    ln.opacity = 255
                    ln.x, ln.y = cx + (k - 0.5) * bw, yv(prev)
                    ln.x2, ln.y2 = cx + (k + 0.5) * bw, yv(v)
                prev = v
            self.right_labs[0].text = f"{hi:.0f} bpm"
            self.right_labs[1].text = f"{lo:.0f}"
        else:
            self._hide(self.hr)
            self.right_labs[0].text = self.right_labs[1].text = ""
        for lab in self.right_labs:
            lab.x = cx + cw + 6
        self.right_labs[0].y, self.right_labs[1].y = py + ph - 6, py + 6
        # a HRV (pontos, na mesma escala do stress: ms, até 150)
        pts = data[ida.HRV]
        step = max(1, len(pts) // self.HRV_PTS + (1 if len(pts) % self.HRV_PTS else 0))
        pts = pts[::step]
        for i, r in enumerate(self.hrv):
            if i >= len(pts):
                r.opacity = 0
                continue
            m, v = pts[i]
            r.opacity = 255
            r.x, r.y = cx + m / span * cw - 2, py + min(1.0, v / 150.0) * ph - 2
        # as horas
        start = data["start"]
        for i, (lab, g) in enumerate(zip(self.ticks, self.grid)):
            m = i * span / (self.TICKS - 1)
            hh = (start.hour + int(m // 60)) % 24
            lab.text = f"{hh:02d} h"
            lab.x, lab.y = cx + m / span * cw, py - 4
            g.x, g.y, g.width, g.height = cx + m / span * cw, py, 1, ph + self.SLEEP_H + 16
            g.opacity = 90
        self._legend(x, y - 14, w)
        has = any(data[k] for k in ida.KINDS)
        self.empty.text = "" if has else tr(
            "Sem séries para este dia — sincroniza o GarminDB (Monitorização, Sono, HRV)",
            "No series for this day — sync GarminDB (Monitoring, Sleep, HRV)")
        self.empty.x, self.empty.y = x + w / 2, y + h / 2


    def _legend(self, x: float, y: float, w: float) -> None:
        names = [(STAGE_COLORS[st], tr("sono", "sleep") + " " + stage_name(st))
                 for st in ida.STAGES]
        names += [(STRESS_COLORS[0], tr("stress: descanso", "stress: rest")),
                  (STRESS_COLORS[1], tr("baixo", "low")), (STRESS_COLORS[2], tr("médio",
                                                                               "medium")),
                  (STRESS_COLORS[3], tr("alto", "high")), (HR_COLOR, tr("FC", "HR")),
                  (HRV_COLOR, "HRV")]
        cx, right = x, x + w
        for (color, text), sq, lab in zip(names, self.leg_sq, self.leg_lab):
            room = right - cx - 16
            tw = text_px(text, 10)
            if room < 30:
                sq.opacity = 0
                lab.text = ""
                continue
            sq.opacity = 255
            sq.color = color
            sq.x, sq.y = cx, y - 5
            lab.text = fit_text(text, room, 10) if tw > room else text
            lab.x, lab.y = cx + 14, y
            cx += 14 + min(tw, room) + 16


class DayChartScreen(Screen):
    """Um dia: o gráfico em cima, os números por baixo."""

    def __init__(self, app, day: date):
        self.day = min(day, date.today())
        super().__init__(app)
        self.batch = pyglet.graphics.Batch()
        self.chart = DayChart(self.batch)
        self.data: dict = {}
        self._shown: object = ()

    def chart_h(self, h: int) -> float:
        return max(200.0, min(380.0, (h - 260) * 0.55))

    def content_top(self, h: int) -> int:
        return int(h - 130 - self.chart_h(h) - 46)

    # ------------------------------------------------------------ conteúdo

    def _metric(self, vals: dict, key_: str):
        from perennia.core import health
        m = health.metric_by_key(self.app.db, key_)
        v = vals.get(m["id"]) if m else None
        return v["value"] if v else None

    def enter(self) -> None:
        from perennia.core import health
        from perennia.core import calendar_view as cv
        db = self.app.db
        self.data = ida.day_data(db, self.day)
        vals = health.values_for(db, self.day)
        num = self._metric
        items: list[Item] = []
        bmax, bmin, bch = (num(vals, k) for k in ("g_bb_max", "g_bb_min", "g_bb_charged"))
        items.append(Item(
            "Body Battery",
            value=(f"{tr('máx', 'max')} {bmax:.0f} · {tr('mín', 'min')} {bmin:.0f}"
                   if bmax is not None and bmin is not None else "—"),
            detail=(tr("carregada +{c} · ", "charged +{c} · ", c=f"{bch:.0f}")
                    if bch is not None else "") +
            tr("o Garmin só dá os valores do dia, não a hora a hora",
               "Garmin only gives the day's values, not hour by hour"), enabled=False))
        tot = ida.sleep_totals(self.data[ida.SLEEP])
        asleep = tot["deep"] + tot["light"] + tot["rem"]
        score = num(vals, "g_sleep_score")
        hours = num(vals, "sleep_hours")
        items.append(Item(
            tr("Sono", "Sleep"),
            # o total da noite (Garmin); as fases, só as que cabem no gráfico
            value=hm(float(hours) * 60) if hours else (hm(asleep) if asleep else "—"),
            detail=" · ".join(x for x in (
                (tr("no gráfico: ", "in the chart: ") + " · ".join(
                    f"{stage_name(st)} {hm(tot[st])}" for st in ("deep", "light", "rem",
                                                                 "awake") if tot[st]))
                if any(tot.values()) else "",
                tr("pontuação {s}", "score {s}", s=f"{score:.0f}") if score else "") if x)
            or tr("sem fases para esta janela", "no stages in this window"), enabled=False))
        stress = [v for _m, v in self.data[ida.STRESS]]
        if stress:
            lv = [0, 0, 0, 0]
            for v in stress:
                lv[stress_level(db, v)] += 1
            names = (tr("descanso", "rest"), tr("baixo", "low"), tr("médio", "medium"),
                     tr("alto", "high"))
            items.append(Item("Stress", value=f"{sum(stress) / len(stress):.0f}",
                              detail=" · ".join(f"{names[k]} {lv[k] * 100 / len(stress):.0f} %"
                                                for k in range(4) if lv[k]), enabled=False))
        else:
            s_avg = num(vals, "g_stress")
            items.append(Item("Stress", value=f"{s_avg:.0f}" if s_avg else "—",
                              detail=tr("média do dia (sem série)", "day average (no series)"),
                              enabled=False))
        hr = [v for _m, v in self.data[ida.HR]]
        rhr = num(vals, "rhr")
        items.append(Item(tr("FC", "HR"),
                          value=f"{min(hr):.0f}–{max(hr):.0f} bpm" if hr else "—",
                          detail=tr("repouso {r} bpm", "resting {r} bpm", r=f"{rhr:.0f}")
                          if rhr else "", enabled=False))
        hrv = [v for _m, v in self.data[ida.HRV]]
        night = num(vals, "g_hrv")
        items.append(Item("HRV", value=f"{sum(hrv) / len(hrv):.0f} ms" if hrv else
                          (f"{night:.0f} ms" if night else "—"),
                          detail=tr("média dos pontos da noite", "average of the night's "
                                    "readings") if hrv else
                          (tr("a da noite (Garmin)", "the night's (Garmin)") if night else ""),
                          enabled=False))
        items += [Item(tr("Diagnóstico", "Diagnostics"), button=True,
                       action=lambda: self.app.push(DayDiagnosticScreen(self.app, self.day)),
                       data="diagnose"),
                  Item(tr("Dia anterior", "Previous day"), button=True,
                       action=lambda: self.move(-1)),
                  Item(tr("Dia seguinte", "Next day"), button=True, primary=True,
                       enabled=self.day < date.today(), action=lambda: self.move(1))]
        start, end = self.data["start"], self.data["end"]
        wd = cv.weekday_name(self.day.weekday())
        self.chrome.set(tr("O dia", "The day") + f" · {wd}, {self.day.day} "
                        f"{cv.month_name(self.day.month)} {self.day.year}",
                        tr("das {a} às {b} · sono, stress, FC e HRV",
                           "from {a} to {b} · sleep, stress, HR and HRV",
                           a=start.strftime("%d/%m %H:%M"), b=end.strftime("%d/%m %H:%M")),
                        tr("←/→ dia · Esc voltar", "←/→ day · Esc back"))
        self.list.set_items(items, keep_index=True)
        self._shown = ()

    def move(self, step: int) -> None:
        nd = self.day + timedelta(days=step)
        if nd > date.today():
            return
        self.day = nd
        self.enter()

    # ------------------------------------------------------------ desenho

    def _chart(self) -> None:
        w, h = self.app.window.width, self.app.window.height
        key_ = (self.day, w, h, id(self.list.items))
        if key_ == self._shown or not self.data:
            return
        self._shown = key_
        ch = self.chart_h(h)
        self.chart.set(self.app.db, self.data, 48, h - 130 - ch, w - 96, ch)

    def draw(self) -> None:
        super().draw()
        self._chart()
        self.batch.draw()

    def on_resize(self, w: int, h: int) -> None:
        super().on_resize(w, h)
        self._shown = ()

    def on_key(self, symbol: int, modifiers: int) -> bool:
        if symbol in (key.LEFT, key.RIGHT):
            self.move(-1 if symbol == key.LEFT else 1)
            return True
        return super().on_key(symbol, modifiers)


class DayDiagnosticScreen(Screen):
    """(Ronda 50) Porque é que o gráfico do dia está vazio: o que a Perennia tem nesta janela, o
    que a última importação fez (base lida, linhas lidas e guardadas, o motivo quando nada
    entrou) e o que há nas bases do GarminDB. «Guardar o relatório» escreve-o num .txt (na pasta
    dos relatórios das sincronizações), para o leres ou mandares a quem te ajuda."""

    def __init__(self, app, day: date):
        super().__init__(app)
        self.day = day

    def enter(self) -> None:
        items: list[Item] = []
        for d in ida.diagnose(self.app.db, self.day):
            name = d.get("name") or tr("Geral", "General")
            items.append(Item(("✓ " if d["ok"] else "✗ ") + name, header=True))
            for line in d["lines"]:
                head, _sep, rest = line.partition(": ")
                # o texto inteiro também com o rato por cima (a linha corta-o com «…»)
                items.append(Item(head[:1].upper() + head[1:], detail=rest, enabled=False,
                                  tip=line) if rest else Item(line, enabled=False, tip=line))
        items.append(Item(tr("Guardar o relatório", "Save the report"), button=True,
                          primary=True, action=self.save))
        self.chrome.set(tr("Diagnóstico do gráfico do dia", "Day chart diagnostics"),
                        tr("{d} · o que há, o que se importou e porquê",
                           "{d} · what there is, what was imported and why",
                           d=self.day.strftime("%d/%m/%Y")),
                        tr("Esc voltar", "Esc back"))
        self.list.set_items(items, keep_index=True)

    def save(self) -> None:
        from perennia.core import folders
        path = folders.out_dir("sync") / f"diagnostico_dia_{self.day.isoformat()}.txt"
        try:
            path.write_text(ida.diagnose_text(self.app.db, self.day), encoding="utf-8")
        except OSError as e:
            self.app.message(tr("Não consegui gravar: {e}", "Couldn't save: {e}", e=str(e)))
            return
        self.app.message(tr("Relatório gravado em {p}", "Report saved to {p}",
                            p=folders.shown(path)))
