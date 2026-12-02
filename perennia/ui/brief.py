"""Resumo de um treino antes de começar: objetivo, gráfico dos blocos e, para
cada bloco, o que se faz e o alvo.

Segue o desenho dos cartões de treino do intervals.icu: o título, «bicicleta
indoor · 30 min», a intensidade em palavras, o objetivo numa frase, o gráfico
(altura = intensidade, largura = tempo, cor = zona, a linha tracejada é o
limiar) e a lista de blocos com «Alvo: …».
"""
from __future__ import annotations

import pyglet
import pyglet.shapes

from perennia.core import intensity as it
from perennia.core import objectives as ob
from perennia.core import sports as sp
from perennia.core.i18n import t, tr
from perennia.core.units import hms
from perennia.gfx.compat import label as make_label
from perennia.ui.app import Screen
from perennia.ui.widgets import ACCENT, BORDER, DIM, GRID, PANEL, PANEL2, TEXT, Item


def wrap(text: str, width_px: float, size: float, max_lines: int = 0) -> str:
    """Parte o texto em linhas que cabem na largura (estimativa por carácter)."""
    per = max(8, int(width_px / (size * 0.68)))
    lines: list[str] = []
    for para in (text or "").split("\n"):
        cur = ""
        for word in para.split():
            if len(cur) + len(word) + (1 if cur else 0) <= per:
                cur = f"{cur} {word}" if cur else word
            else:
                if cur:
                    lines.append(cur)
                cur = word
        lines.append(cur)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][:max(0, per - 1)].rstrip() + "…"
    return "\n".join(lines)


def sport_kind(sport: str) -> str:
    return {"cycling": tr("bicicleta indoor", "indoor cycling"),
            "rowing": tr("remo indoor", "indoor rowing"),
            "running": tr("corrida em passadeira", "treadmill run"),
            "swimming": tr("natação em piscina", "pool swim"),
            "gym": tr("ginásio", "gym"),
            "conditioning": tr("Conditioning (vários desportos)", "Conditioning (several "
                               "sports)")}.get(sport, sport)


class BriefPanel:
    """O cartão do treino (ver o módulo). Formas e etiquetas criadas uma vez."""

    MAX_BARS = 160
    MAX_ROWS = 14

    def __init__(self):
        b = self.batch = pyglet.graphics.Batch()
        self.outline = pyglet.shapes.Rectangle(0, 0, 1, 1, color=BORDER, batch=b)
        self.card = pyglet.shapes.Rectangle(0, 0, 1, 1, color=PANEL, batch=b)
        self.title = make_label("", font_size=24, bold=True, color=TEXT, anchor_y="top", batch=b)
        self.meta = make_label("", font_size=14, color=DIM, anchor_y="top", batch=b)
        self.intensity = make_label("", font_size=14, color=TEXT, anchor_y="top", batch=b)
        self.goal = make_label("", font_size=16, color=TEXT, anchor_y="top", batch=b,
                               multiline=True, width=400)
        self.auto_note = make_label("", font_size=11, color=DIM, anchor_y="top", batch=b)
        # as notas do treinador (pré-treino), à parte do objetivo (ronda 38)
        self.notes_title = make_label("", font_size=12, bold=True, color=ACCENT, anchor_y="top",
                                      batch=b)
        self.notes = make_label("", font_size=13, color=TEXT, anchor_y="top", batch=b,
                                multiline=True, width=400)
        self.chart_bg = pyglet.shapes.Rectangle(0, 0, 1, 1, color=PANEL, batch=b)
        self.grid = [pyglet.shapes.Rectangle(0, 0, 1, 1, color=GRID, batch=b) for _ in range(4)]
        self.yticks = [make_label("", font_size=10, color=DIM, anchor_x="right",
                                  anchor_y="center", batch=b) for _ in range(4)]
        self.bars = [pyglet.shapes.Rectangle(0, 0, 0, 0, color=(200, 200, 200), batch=b)
                     for _ in range(self.MAX_BARS)]
        self.dashes = [pyglet.shapes.Rectangle(0, 0, 0, 1, color=DIM[:3], batch=b)
                       for _ in range(160)]
        self.thr_label = make_label("", font_size=10, color=DIM, anchor_x="right",
                                    anchor_y="bottom", batch=b)
        self.xticks = [make_label("", font_size=10, color=DIM, anchor_x="center",
                                  anchor_y="top", batch=b) for _ in range(7)]
        self.legend_sq = [pyglet.shapes.Rectangle(0, 0, 9, 9, color=c, batch=b)
                          for c in it.ZONE_COLORS[:6]]
        self.legend_lab = [make_label(f"Z{i + 1}", font_size=11, color=DIM, anchor_y="bottom",
                                      batch=b) for i in range(6)]
        self.legend_note = make_label("", font_size=11, color=DIM, anchor_x="right",
                                      anchor_y="bottom", batch=b)
        self.rows = []
        for _ in range(self.MAX_ROWS):
            self.rows.append({
                "dot": pyglet.shapes.Circle(0, 0, 5, color=(180, 180, 180), batch=b),
                "name": make_label("", font_size=14, bold=True, color=TEXT, anchor_y="top",
                                   batch=b),
                "goal": make_label("", font_size=13, color=TEXT, anchor_y="top", batch=b,
                                   multiline=True, width=300),
                "target": make_label("", font_size=12, color=DIM, anchor_y="top", batch=b),
            })
        self.more = make_label("", font_size=13, color=DIM, anchor_y="top", batch=b)
        # o impacto do treino (IF, sistemas, longevidade), à direita do título — ronda 31
        from perennia.ui.impact_panel import ImpactPanel
        self.impact = ImpactPanel(batch=b, background=PANEL2, title=True)
        self.geometry = (0, 0, 600, 0)
        self.brief: ob.Brief | None = None

    IMPACT_MIN_CARD_W = 900       # num cartão mais estreito, o painel do impacto não aparece

    def set_impact(self, imp, links: dict | None = None) -> None:
        """O impacto do treino (ver core.workout_impact.planned); None tira o painel."""
        self.impact.set(imp, links)
        if self.brief is not None:
            self.set(self.brief)

    # -------------------------------------------------------------- medidas

    def layout(self, x: float, top: float, w: float, bottom: float) -> None:
        self.geometry = (x, top, w, bottom)
        if self.brief is not None:
            self.set(self.brief)

    def set(self, brief: ob.Brief) -> None:
        self.brief = brief
        x, top, w, bottom = self.geometry
        pad = 18
        self.outline.x, self.outline.y = x - 1, bottom - 1
        self.outline.width, self.outline.height = w + 2, top - bottom + 2
        self.card.x, self.card.y, self.card.width, self.card.height = x, bottom, w, top - bottom
        ix, iw = x + pad, w - 2 * pad
        y = top - 14
        from perennia.ui.impact_panel import PANEL_H, PANEL_W
        show_imp = self.impact.impact is not None and w >= self.IMPACT_MIN_CARD_W
        if show_imp:
            imp_top = top - 14
            self.impact.layout(ix + iw - PANEL_W, ix + iw, imp_top - PANEL_H - 20, imp_top)
            text_w = iw - PANEL_W - 18             # o texto fica à esquerda do painel
        else:
            self.impact.layout(0, 0, 0, 0)
            text_w = iw
        self.title.text = wrap(brief.title, text_w, 24, 1)
        self.title.x, self.title.y = ix, y
        y -= 38
        shown = brief.display_seconds          # ginásio: só o que é medido em tempo (r40)
        bits = [sport_kind(brief.sport)]
        if shown:
            bits.append(hms(shown) if shown < 3600
                        else f"{shown / 3600:.1f} h".replace(".", ","))
        if brief.meters:
            bits.append(f"{brief.meters / 1000:.1f} km".replace(".", ","))
        if brief.tss:
            bits.append(f"TSS ≈ {brief.tss:.0f}")
        self.meta.text = " · ".join(bits)
        self.meta.x, self.meta.y = ix, y
        y -= 22
        self.intensity.text = brief.intensity
        self.intensity.x, self.intensity.y = ix, y
        y -= 26
        text = wrap(brief.goal, text_w, 16, 3)
        self.goal.text = text
        self.goal.width = int(text_w)
        self.goal.x, self.goal.y = ix, y
        y -= 22 * (text.count("\n") + 1) + 2
        self.auto_note.text = "" if brief.goal_written else wrap(tr(
            "Objetivo sugerido pela estrutura do treino · «Editar» para o escrever",
            "Goal suggested from the workout structure · «Edit» to write your own"),
            text_w, 11, 1)
        self.auto_note.x, self.auto_note.y = ix, y
        if not brief.goal_written:
            y -= 18
        notes = (getattr(brief, "notes", "") or "").strip()
        if notes:
            y -= 4
            self.notes_title.text = tr("Notas do treinador", "Coach notes")
            self.notes_title.x, self.notes_title.y = ix, y
            y -= 20
            ntext = wrap(" · ".join(ln.strip() for ln in notes.splitlines() if ln.strip()),
                         text_w, 13, NOTES_LINES)
            self.notes.text = ntext
            self.notes.width = int(text_w)
            self.notes.x, self.notes.y = ix, y
            y -= 19 * (ntext.count("\n") + 1) + 4
        else:
            self.notes_title.text = self.notes.text = ""
        if show_imp:                               # o gráfico começa por baixo do painel
            y = min(y, self.impact.box[2] - 6)
        avail = y - bottom
        chart_h = max(70, min(150, avail * 0.36))
        y -= 8
        self._chart(ix + 30, y - chart_h, iw - 30, chart_h, brief)
        y -= chart_h + 18
        # legenda
        lx = ix + 30
        show_legend = brief.sport not in ("gym", "conditioning")
        for sq, lab in zip(self.legend_sq, self.legend_lab):
            sq.x, sq.y = lx, y - 12
            sq.opacity = 255 if show_legend else 0
            lab.x, lab.y = lx + 13, y - 13
            lab.text = lab.text if show_legend else ""
            if show_legend and not lab.text:
                lab.text = f"Z{self.legend_lab.index(lab) + 1}"
            lx += 42
        self.legend_note.text = tr("Altura = intensidade; largura = tempo",
                                   "Height = intensity; width = time") if show_legend else \
            tr("Cor = desporto; largura = tempo", "Colour = sport; width = time")
        self.legend_note.x, self.legend_note.y = ix + iw, y - 13
        y -= 26
        self._rows(ix, y, iw, bottom + 10, brief)

    def _chart(self, x: float, y: float, w: float, h: float, brief: ob.Brief) -> None:
        self.chart_bg.x, self.chart_bg.y, self.chart_bg.width, self.chart_bg.height = x, y, w, h
        raw = brief.raw_blocks
        total = sum(b.seconds for b in raw) or 1.0
        peak = max([max(b.lo or 50, b.hi or b.lo or 50) for b in raw] + [110.0])
        top_pct = min(200.0, (int(peak / 25) + 1) * 25)

        def py(p: float) -> float:
            return y + max(0.0, min(1.0, p / top_pct)) * h

        step = 50 if top_pct > 100 else 25
        ticks = [v for v in range(0, int(top_pct) + 1, step)][:len(self.grid)]
        for k, (g, lab) in enumerate(zip(self.grid, self.yticks)):
            if k < len(ticks):
                p = ticks[k]
                g.x, g.y, g.width, g.height = x, py(p), w, 1
                g.opacity = 255
                lab.text = f"{p}%" if brief.sport not in ("gym", "conditioning") else ""
                lab.x, lab.y = x - 4, py(p)
            else:
                g.opacity = 0
                lab.text = ""
        n = 0
        acc = 0.0
        for blk in raw:
            x0 = x + acc / total * w
            bw = blk.seconds / total * w
            acc += blk.seconds
            ramp = blk.lo is not None and blk.hi is not None and abs(blk.hi - blk.lo) > 0.5
            slices = 6 if ramp and bw > 12 else 1
            for k in range(slices):
                if n >= len(self.bars):
                    break
                frac = (k + 0.5) / slices
                if blk.lo is None:
                    pct, color = 50.0, (186, 192, 202)
                else:
                    pct = blk.lo + ((blk.hi if blk.hi is not None else blk.lo) - blk.lo) * frac
                    color = it.zone_color(pct)
                if getattr(blk, "color", None) is not None:      # Conditioning: o desporto
                    color = blk.color
                r = self.bars[n]
                n += 1
                sw = bw / slices
                r.x, r.y = x0 + k * sw, y
                r.width = max(1.0, sw - (1 if k == slices - 1 and bw > 3 else 0))
                r.height = max(2.0, py(pct) - y)
                r.color = color[:3]
                r.opacity = 235
        for r in self.bars[n:]:
            r.width = r.height = 0
            r.opacity = 0
        # limiar tracejado (100 %)
        show = brief.sport not in ("gym", "conditioning")
        ty = py(100)
        dash, gap = 6, 4
        cx = x
        for d in self.dashes:
            if show and cx < x + w:
                d.x, d.y, d.width = cx, ty, min(dash, x + w - cx)
                d.opacity = 200
                cx += dash + gap
            else:
                d.width = 0
                d.opacity = 0
        self.thr_label.text = brief.threshold_label if show else ""
        self.thr_label.x, self.thr_label.y = x + w, ty + 2
        # tempo
        for k, lab in enumerate(self.xticks):
            s = total * k / (len(self.xticks) - 1)
            lab.text = hms(s)
            lab.x, lab.y = x + w * k / (len(self.xticks) - 1), y - 3

    def _rows(self, x: float, top: float, w: float, bottom: float, brief: ob.Brief) -> None:
        cols = 2 if w > 520 else 1
        cw = (w - 20 * (cols - 1)) / cols
        row_h = 72
        per_col = max(1, int((top - bottom) // row_h))
        cap = min(len(self.rows), per_col * cols)
        shown = brief.blocks[:cap]
        for i, row in enumerate(self.rows):
            if i < len(shown):
                blk = shown[i]
                c, r = divmod(i, per_col)
                rx, ry = x + c * (cw + 20), top - r * row_h
                color = it.zone_color(((blk.lo or 50) + (blk.hi or blk.lo or 50)) / 2) \
                    if blk.lo is not None else (186, 192, 202)
                if getattr(blk, "color", None) is not None:      # Conditioning: o desporto
                    color = blk.color
                row["dot"].x, row["dot"].y = rx + 5, ry - 7
                row["dot"].color = color[:3]
                row["dot"].opacity = 255
                prefix = f"{blk.repeat} × " if blk.repeat > 1 else (
                    "↳ " if blk.repeat < 0 else "")
                row["name"].text = wrap(f"{prefix}{blk.name}  ({blk.dur_text})", cw - 20, 14, 1)
                row["name"].x, row["name"].y = rx + 16, ry
                row["goal"].text = wrap(blk.goal, cw - 20, 13, 1)
                row["goal"].x, row["goal"].y = rx + 16, ry - 22
                row["goal"].width = int(cw - 20)
                row["target"].text = tr("Alvo: {t}", "Target: {t}", t=blk.target) \
                    if blk.target and blk.target != blk.goal else ""
                row["target"].x, row["target"].y = rx + 16, ry - 42
            else:
                row["dot"].opacity = 0
                row["name"].text = row["goal"].text = row["target"].text = ""
        hidden = len(brief.blocks) - len(shown)
        self.more.text = (tr("+ 1 bloco (ver no construtor)", "+ 1 block (see the builder)")
                          if hidden == 1 else
                          tr("+ {n} blocos (ver no construtor)", "+ {n} blocks (see the "
                             "builder)", n=hidden) if hidden > 1 else "")
        self.more.x, self.more.y = x + 16, bottom + 4

    def draw(self) -> None:
        if self.brief is not None:
            self.batch.draw()


# ====================================================================== ecrãs


NOTES_LINES = 4          # as notas do treinador na ficha: até 4 linhas (o resto: «Notas» abre)


class BriefScreen(Screen):
    """Base: o cartão do treino a toda a largura — objetivo, gráfico dos blocos
    e, por baixo, os objetivos de cada bloco — e as ações em baixo, à direita
    («Configurar sessão de treino» é a principal; Enter também a abre). Cada
    desporto diz como se lê o treino e como começa."""

    SPORT = "cycling"
    START_LABEL = ("Configurar sessão de treino", "Set up the training session")
    CAN_START = True               # a natação não tem sessão de treino
    planned_day = None             # o dia em que o treino está agendado (se veio do calendário)

    @property
    def future(self) -> bool:
        """Está agendado para um dia que ainda não chegou? Então vê-se mas não se começa."""
        from datetime import date
        return self.planned_day is not None and self.planned_day > date.today()

    def __init__(self, app, wid: str):
        self.wid = wid
        super().__init__(app)
        self.panel = BriefPanel()
        self.brief_data: ob.Brief | None = None
        self._layout_panel()

    def _list_width(self, w: int) -> int:
        return max(230, min(300, int(w * 0.27)))

    def _layout_panel(self) -> None:
        w, h = self.app.window.width, self.app.window.height
        # o cartão ocupa a largura toda; as ações ficam na barra de baixo
        self.panel.layout(48, self.content_top(h) + 18, w - 96, 66)

    def on_resize(self, w: int, h: int) -> None:
        super().on_resize(w, h)
        self._layout_panel()

    # para redefinir
    def make_brief(self) -> ob.Brief | None:
        return None

    def make_impact(self) -> tuple:
        """(impacto, ligações ao perfil) do treino — IF, sistemas do desporto e longevidade, os
        mesmos do construtor (ver core.workout_impact). O ginásio não tem: (None, {})."""
        if self.SPORT not in ("cycling", "rowing", "running", "swimming"):
            return None, {}
        from perennia.core import workout_impact as wi
        from perennia.core.blocks import load_blocks
        try:
            _n, _d, _m, blocks = load_blocks(self.app.db, self.SPORT, self.wid)
        except Exception:
            return None, {}
        if not any(bk.lo is not None for bk in blocks) and not any(
                bk.lo is None and bk.dur <= 30 for bk in blocks):
            return None, {}
        # refaz-se só quando o treino muda (ao voltar do construtor, por exemplo)
        sig = tuple((bk.kind, bk.dur_type, round(bk.dur), bk.lo, bk.hi, bk.cue) for bk in blocks)
        cached = getattr(self, "_impact_cache", None)
        if cached is not None and cached[0] == sig:
            return cached[1]
        try:
            imp = wi.planned(self.app.db, self.SPORT, blocks)
            out = (imp, wi.profile_links(self.app.db, self.SPORT, imp.systems))
        except Exception:
            out = (None, {})
        self._impact_cache = (sig, out)
        return out

    def start(self) -> None: ...

    def edit(self) -> None:
        """«Editar»: abre o treino no construtor do desporto."""
        from perennia.ui.builder_screens import BlockBuilder
        self.app.push(BlockBuilder(self.app, self.SPORT, self.wid))

    def show_notes(self) -> None:
        from perennia.ui.imported_screens import TextViewPopup
        b = getattr(self, "brief_data", None)
        if b is not None and (b.notes or "").strip():
            self.app.push(TextViewPopup(self.app, tr("Notas do treinador", "Coach notes"),
                                        b.notes))

    def enter(self) -> None:
        a = self.app
        b = self.make_brief()
        if b is None:
            a.pop()
            return
        self.brief_data = b
        self.panel.set_impact(*self.make_impact())
        self.panel.set(b)
        # as ações do treino: Editar (abre o construtor), Exportar e Configurar sessão;
        # os objetivos vêm do próprio treino (escrevem-se no construtor)
        items = [Item(tr("Editar", "Edit"), button=True, action=self.edit),
                 Item(tr("Duplicar", "Duplicate"), button=True, action=self.duplicate,
                      data="duplicate"),
                 Item(tr("Apagar", "Delete"), button=True, action=self.delete, data="delete"),
                 Item(tr("Planear", "Plan"), button=True, action=self.plan, data="plan")]
        if (getattr(b, "notes", "") or "").strip():
            # as notas do treinador inteiras (na ficha só cabem 4 linhas)
            items.insert(0, Item(tr("Notas do treinador", "Coach notes"), button=True,
                                 action=self.show_notes))
        items.append(Item(tr("Exportar", "Export"), button=True, action=self.export,
                          primary=not (self.CAN_START and not self.future)))
        can_start = self.CAN_START and not self.future
        if can_start:
            items.append(Item(tr(*self.START_LABEL), action=self.start, button=True,
                              primary=True))
        self.chrome.set(self.sport_title(),
                        tr("Objetivo, blocos e alvos antes de começar · Enter configura a sessão",
                           "Goal, blocks and targets before you start · Enter sets up the "
                           "session") if can_start else
                        tr("Agendado para {d}: só se começa nesse dia", "Scheduled for {d}: you "
                           "can only start it on that day",
                           d=self.planned_day.strftime("%d/%m/%Y")) if self.future else
                        tr("Objetivo, blocos e alvos do treino", "The workout's goal, blocks "
                           "and targets"), self.footer())
        self.list.set_items(items, keep_index=True)
        self.list.index = len(items) - 1
        self.list._sync()

    # (ronda 41) duplicar e apagar também na ficha (como na Lista de treinos)
    LIST_KIND = {"cycling": "workout", "rowing": "row_workout", "running": "endurance_workout",
                 "swimming": "endurance_workout", "gym": "gym_workout",
                 "conditioning": "lap_plan"}

    def list_key(self) -> tuple[str, str] | None:
        kind = self.LIST_KIND.get(self.SPORT)
        return (kind, str(self.wid)) if kind and self.wid else None

    def duplicate(self) -> None:
        from perennia.core import workout_copy
        k = self.list_key()
        new = workout_copy.duplicate(self.app.db, *k) if k else None
        b = self.brief_data
        if new is None:
            self.app.message(tr("Este treino já não existe.", "This workout no longer exists."))
            return
        self.app.message(tr("Duplicado: «{n}» (está na Lista de treinos)",
                            "Duplicated: «{n}» (it is in the workout list)",
                            n=workout_copy.copy_name(b.title if b else "")))

    def delete(self) -> None:
        from perennia.ui.app import delete_workouts
        from perennia.ui.builder_screens import DELETE_SUB
        k = self.list_key()
        if k is None:
            return
        b = self.brief_data
        name = b.title if b else ""

        def gone() -> None:
            delete_workouts(self.app.db, [k])
            self.app.message(tr("«{n}» saiu da lista de treinos", "«{n}» left the workout list",
                                n=name))
            self.app.pop()
        self.app.confirm(tr("Apagar o treino «{n}»?", "Delete the workout «{n}»?", n=name),
                         tr(*DELETE_SUB), gone, yes=tr("Apagar", "Delete"))

    def sport_title(self) -> str:
        if self.SPORT in ("gym", "conditioning"):     # (ronda 42) a Conditioning é do ginásio
            return tr("Ginásio", "Gym")
        return sp.name(self.SPORT)

    def plan(self) -> None:
        """«Planear»: escolhe-se o dia e o treino entra no calendário (como no ginásio)."""
        from datetime import date
        from perennia.ui.day_popups import plan_it
        from perennia.ui.pickers import pick_date
        b = self.brief_data
        name = b.title if b else ""
        pick_date(self.app, tr("Planear para que dia?", "Plan for which day?"), date.today(),
                  lambda iso: plan_it(self.app, date.fromisoformat(iso), self.SPORT,
                                      self.wid, name),
                  min_day=date.today())          # só se planeia de hoje para a frente

    def export(self) -> None:
        """Exportar: um popup pede o nome do ficheiro e o formato."""
        from perennia.ui.upload_screens import ExportPopup
        b = self.brief_data
        self.app.push(ExportPopup(self.app, self.SPORT, self.wid, b.title if b else ""))

    def agent_data(self) -> dict:
        return self.brief_data.as_dict() if self.brief_data else {}

    def draw(self) -> None:
        super().draw()
        self.panel.draw()


def endurance_brief(db, sport: str, wid: str) -> ob.Brief | None:
    """Ciclismo, remo, corrida e natação: lê os blocos como o construtor."""
    return ob.workout_brief(db, sport, wid)


class CyclingBrief(BriefScreen):
    SPORT = "cycling"

    def make_brief(self):
        return endurance_brief(self.app.db, "cycling", self.wid)

    def start(self) -> None:
        from perennia.ui.session_setup import SessionSetup
        self.app.push(SessionSetup(self.app, "cycling", kind="workout", workout_id=self.wid))



class GymBrief(BriefScreen):
    SPORT = "gym"

    def make_brief(self):
        from perennia.core import strength as st
        db = self.app.db
        wk = st.workout(db, self.wid)
        if wk is None:
            return None
        plan = st.workout_items(db, self.wid)
        mod = wk.get("modality") or "strength"
        return ob.gym_brief(db, self.wid, wk["name"], plan, mod)


class GoalLine:
    """«Principal: trabalho contínuo em Z2…» para o passo em curso de uma sessão."""

    def __init__(self, db, sport: str, wid: str | None):
        self.brief = None
        if wid:
            try:
                self.brief = endurance_brief(db, sport, wid)
            except Exception:
                self.brief = None

    def text(self, idx: int) -> str:
        b = self.brief
        if b is None or not (0 <= idx < len(b.raw_blocks)):
            return ""
        blk = b.raw_blocks[idx]
        return f"{blk.name}: {blk.goal}"


class ConditioningBrief(BriefScreen):
    """(Ronda 41) A ficha de um treino de Conditioning, como a dos outros treinos: os blocos
    (com a cor do desporto) e Editar · Duplicar · Apagar · Planear · Exportar · Configurar
    sessão de treino. Antes, escolher um treino abria logo o construtor."""

    SPORT = "conditioning"

    def make_brief(self):
        return ob.conditioning_brief(self.app.db, self.wid)

    def edit(self) -> None:
        from perennia.ui.conditioning_builder import ConditioningBuilder
        self.app.push(ConditioningBuilder(self.app, self.wid))

    def start(self) -> None:
        """«Configurar sessão de treino»: o popup, como nas outras modalidades (aparelhos e o
        auto lap, bloqueado: uma volta por bloco)."""
        from perennia.core import laps_session as ls
        from perennia.ui.gym_screens import ConditioningSessionSetup
        p = ls.plan(self.app.db, self.wid)
        if p is None:
            self.app.message(tr("Este treino já não existe.", "This workout no longer exists."))
            return
        self.app.push(ConditioningSessionSetup(self.app, p["items"], self.wid, p["name"]))
