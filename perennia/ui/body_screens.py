"""Saúde → Medições corporais (ronda 52): pregas e perímetros, e a composição corporal.

`body_tab` enche a lista do separador: o perfil (sexo, idade, altura), a última medição com a
variação desde a anterior e a lista das medições. Daqui abrem:

* `BodySessionEditor` — uma medição: as pregas (2–3 leituras por local, separadas por espaço)
  e os perímetros, com a % de massa gorda **ao vivo** por cada fórmula enquanto escreves;
* `BodyTrendScreen` — a evolução (massa gorda, massa magra, peso, soma das pregas, cada local);
* `BodyInstrumentsPopup` — os teus adipómetros e fitas;
* `BodyProfilePopup` — sexo, altura e data de nascimento (as fórmulas precisam deles);
* `BodyGuideScreen` — onde e como medir cada local.
"""
from __future__ import annotations

import json
from datetime import date, timedelta

from perennia.core import body as bd
from perennia.core import options
from perennia.core.i18n import tr
from perennia.ui.app import Screen, SnapshotUnsaved
from perennia.ui.sport_screens import EditPopup, EditScreen
from perennia.gfx.compat import label as make_label
from perennia.ui.widgets import TEXT, Chart, Dropdown, Item, wrap_lines

READINGS_MAX = 40                  # carateres num campo de leituras («12 12,5 13»)
AT_MAX = 5
TREND_RANGES = (90, 180, 365, 730, 0)       # 0 = desde sempre
TONE_MARK = {"good": "✓", "warn": "!", "info": "·"}


def _day_label(d: date | str) -> str:
    from perennia.ui.health_screens import day_label
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return day_label(d)


def _signed(v: float | None, unit: str = "", nd: int = 1) -> str:
    if v is None:
        return "—"
    s = ("+" if v > 0 else "−" if v < 0 else "±") + bd.fmt_num(abs(v), nd)
    return s + (f" {unit}" if unit else "")


def profile_text(db) -> str:
    p = bd.profile(db)
    bits = [tr("Homem", "Man") if p["sex"] == "male" else tr("Mulher", "Woman")]
    bits.append(tr("{n} anos", "{n} years", n=p["age"]) if p["age"] is not None
                else tr("idade em falta", "age missing"))
    bits.append(f"{p['height_cm']:.0f} cm" if p["height_cm"] else tr("altura em falta",
                                                                      "height missing"))
    return " · ".join(bits)


def _open_editor(app, session_id: int | None) -> None:
    app.push(BodySessionEditor(app, session_id))


# ====================================================================== o separador


def body_tab(menu) -> None:
    from perennia.ui.health_extra_screens import new_tab_button, open_component
    a = menu.app
    db = a.db
    bd.ensure(db)
    p = bd.profile(db)
    miss = []
    if p["age"] is None:
        miss.append(tr("a data de nascimento", "the date of birth"))
    if not p["height_cm"]:
        miss.append(tr("a altura", "the height"))
    rows: list[Item] = [Item(
        tr("O teu perfil", "Your profile"), value=profile_text(db),
        detail=(tr("falta {m}: as fórmulas precisam · Enter", "missing {m}: the formulas need it "
                   "· Enter", m=tr(" e ", " and ").join(miss)) if miss else
                tr("sexo, idade e altura entram nas fórmulas · Enter muda",
                   "sex, age and height go into the formulas · Enter changes")),
        action=lambda: a.push(BodyProfilePopup(a)), data="profile")]
    cals, tapes = bd.instruments(db, "caliper"), bd.instruments(db, "tape")
    rows.append(Item(
        tr("Os teus instrumentos", "Your instruments"),
        value=(tr("{c} adipómetro(s) · {t} fita(s)", "{c} caliper(s) · {t} tape(s)",
                  c=len(cals), t=len(tapes)) if cals or tapes else tr("nenhum", "none")),
        detail=(", ".join(cals + tapes) if cals or tapes else
                tr("acrescenta os teus adipómetros e fitas · Enter",
                   "add your calipers and tapes · Enter")),
        action=lambda: a.push(BodyInstrumentsPopup(a)), data="instruments"))
    ss = bd.sessions(db)
    if ss:
        last = ss[0]
        res = bd.result(db, last)
        if res["bf"] is not None:
            cat = res["category"]
            rows.append(Item(
                tr("Última medição · {d}", "Last measurement · {d}", d=_day_label(last["day"])),
                value=f"{bd.fmt_num(res['bf'])} % · {bd.category_name(cat)}",
                detail=res["main"]["name"] + (" · " + tr("gorda {f} kg · magra {l} kg",
                                                          "fat {f} kg · lean {l} kg",
                                                          f=bd.fmt_num(res["fat_kg"]),
                                                          l=bd.fmt_num(res["lean_kg"]))
                                              if res["fat_kg"] is not None else ""),
                enabled=False, data=("last", cat)))
        ch = bd.changes(db, last)
        if ch:
            bits = []
            if ch.get("fat_kg") is not None:
                bits.append(tr("gorda {v}", "fat {v}", v=_signed(ch["fat_kg"], "kg")))
            if ch.get("lean_kg") is not None:
                bits.append(tr("magra {v}", "lean {v}", v=_signed(ch["lean_kg"], "kg")))
            w = ch.get("sites", {}).get("waist")
            if w is not None:
                bits.append(tr("cintura {v}", "waist {v}", v=_signed(w, "cm")))
            if ch.get("caliper_changed"):
                bits.append(tr("adipómetro diferente: compara com cuidado",
                               "different caliper: compare with care"))
            rows.append(Item(
                tr("Desde a anterior ({n} dias)", "Since the previous one ({n} days)",
                   n=ch["days"]),
                value=_signed(ch["bf"], tr("pontos", "points")) if ch.get("bf") is not None
                else "—", detail=" · ".join(bits), enabled=False, data="change"))
        rows.append(Item(tr("Medições", "Measurements"), header=True))
        for s in ss:
            r = bd.result(db, s)
            bits = [bd.protocol_name(s["protocol"])] if s["protocol"] else []
            if s.get("caliper"):
                bits.append(s["caliper"])
            vals = bd.values_of(s)
            if vals.get("waist"):
                bits.append(tr("cintura {c} cm", "waist {c} cm", c=bd.fmt_num(vals["waist"])))
            if s.get("weight_kg"):
                bits.append(f"{bd.fmt_num(s['weight_kg'])} kg")
            rows.append(Item(_day_label(s["day"]) + (f" · {s['at']}" if s.get("at") else ""),
                             value=f"{bd.fmt_num(r['bf'])} %" if r["bf"] is not None else
                             tr("{n} medidas", "{n} measures", n=len(vals)),
                             detail=" · ".join(bits),
                             action=lambda sid=s["id"]: _open_editor(a, sid),
                             data=("session", s["id"])))
    else:
        rows.append(Item(tr("Ainda sem medições", "No measurements yet"),
                         detail=tr("+ Medição: as pregas com o adipómetro e os perímetros com "
                                   "a fita · «Como medir» mostra onde",
                                   "+ Measurement: skinfolds with the caliper and girths with "
                                   "the tape · 'How to measure' shows where"), enabled=False))
    rows += [new_tab_button(menu),
             Item(tr("Como medir", "How to measure"), button=True,
                  action=lambda: a.push(BodyGuideScreen(a))),
             Item(tr("Evolução", "Progress"), button=True,
                  action=lambda: a.push(BodyTrendScreen(a)), enabled=bool(ss)),
             Item(tr("Assistente de saúde", "Health assistant"), button=True,
                  action=lambda: open_component(a, "body")),
             Item(tr("+ Medição", "+ Measurement"), button=True, primary=True,
                  action=lambda: _open_editor(a, None))]
    menu.chrome.set(menu.TITLE(),
                    tr("Pregas e perímetros · a % de massa gorda por várias fórmulas · Enter "
                       "abre uma medição", "Skinfolds and girths · body fat % by several "
                       "formulas · Enter opens a measurement"), menu.footer())
    menu.list.set_items(rows, keep_index=True)


# ====================================================================== uma medição


class BodySessionEditor(SnapshotUnsaved, EditScreen):
    """Uma medição: o dia, a hora, o peso, as pregas a medir, os instrumentos, as leituras de
    cada local (texto: «12 12,5 13») e, em baixo, o resultado ao vivo."""

    SEARCH = False
    DATE_FIELDS = ("day",)

    def __init__(self, app, session_id: int | None):
        super().__init__(app)
        db = app.db
        bd.ensure(db)
        self.session_id = session_id
        s = bd.session(db, session_id) if session_id else None
        if s is not None:
            self.v = {"day": s["day"], "at": s.get("at") or "", "weight": s.get("weight_kg"),
                      "protocol": s["protocol"] or str(options.get(db, "body_protocol")),
                      "caliper": s.get("caliper") or "", "tape": s.get("tape") or "",
                      "notes": s.get("notes") or "",
                      "sites": {k: bd.readings_text(x["readings"])
                                for k, x in s["values"].items()}}
        else:
            today = date.today()
            cal, tape = bd.instruments(db, "caliper"), bd.instruments(db, "tape")
            last = bd.sessions(db, limit=1)
            self.v = {"day": today.isoformat(), "at": bd.now_hhmm(),
                      "weight": round(bd.default_weight(db, today), 1),
                      "protocol": last[0]["protocol"] if last and last[0]["protocol"]
                      else str(options.get(db, "body_protocol")),
                      # o mesmo instrumento da última vez (para as medições se compararem)
                      "caliper": (last[0].get("caliper") if last else None) or
                      (cal[0] if cal else ""),
                      "tape": (last[0].get("tape") if last else None) or (tape[0] if tape
                                                                           else ""),
                      "notes": "", "sites": {}}
        self.mark_saved()

    def snapshot_state(self):
        return json.dumps(self.v, sort_keys=True, default=str)

    # ------------------------------------------------------------ o que se mostra

    def _sex(self) -> str:
        return bd.sex(self.app.db)

    def skinfold_sites(self) -> list[str]:
        """As pregas do protocolo e as que já têm leituras (mesmo que fora dele)."""
        want = list(bd.protocol_sites(self.v["protocol"], self._sex()))
        have = [k for k in bd.SKINFOLDS if self.v["sites"].get(k, "").strip() and k not in want]
        return [k for k in bd.SKINFOLDS if k in want or k in have]

    def draft(self) -> dict:
        """A medição como está agora (sem gravar), para o resultado ao vivo."""
        mode = str(options.get(self.app.db, "body_reading_mode"))
        values = {}
        for k, text in self.v["sites"].items():
            rd = [r for r in bd.parse_readings(text) if bd.SITE[k].lo <= r <= bd.SITE[k].hi]
            if rd:
                values[k] = {"readings": rd, "value": bd.site_value(rd, mode)}
        return {"id": self.session_id or 0, "day": self.v["day"], "at": self.v["at"],
                "weight_kg": self.v["weight"], "protocol": self.v["protocol"],
                "caliper": self.v["caliper"], "values": values}

    def _site_row(self, key: str) -> Item:
        s = bd.SITE[key]
        text = self.v["sites"].get(key, "")
        rd = bd.parse_readings(text)
        mode = str(options.get(self.app.db, "body_reading_mode"))
        bits = []
        if rd:
            bad = [r for r in rd if not s.lo <= r <= s.hi]
            if bad:
                bits.append(tr("⚠ {v} {u} fora do normal", "⚠ {v} {u} out of range",
                               v=bd.fmt_num(bad[0]), u=s.unit))
            else:
                bits.append(f"→ {bd.fmt_num(bd.site_value(rd, mode))} {s.unit}")
                if bd.needs_another(self.app.db, key, rd):
                    bits.append(tr("⚠ leituras afastadas: faz uma 3.ª",
                                   "⚠ readings far apart: take a 3rd"))
        bits.append(s.how())
        return Item(s.name(), value=text + "▏", detail=" · ".join(bits),
                    data=f"text:site:{key}", tip=s.how())

    def _choice(self, field: str) -> tuple[list[str], list[str], int]:
        """(chaves, nomes, atual) das listas pendentes."""
        db = self.app.db
        if field == "protocol":
            keys = list(bd.PROTOCOLS)
            names = [bd.protocol_name(k) for k in keys]
        else:
            keys = [""] + bd.instruments(db, field)
            if self.v[field] and self.v[field] not in keys:
                keys.append(self.v[field])             # um instrumento que entretanto saiu
            names = [tr("— nenhum —", "— none —")] + keys[1:]
        cur = keys.index(self.v[field]) if self.v[field] in keys else 0
        return keys, names, cur

    def _dropdown(self, field: str) -> Dropdown:
        keys, names, cur = self._choice(field)

        def pick(i: int, f=field, ks=keys) -> None:
            self.v[f] = ks[i]
            self.enter()
        return Dropdown(names, cur, pick)

    def enter(self) -> None:
        v = self.v
        db = self.app.db
        _k, cal_names, cal_i = self._choice("caliper")
        _k, tape_names, tape_i = self._choice("tape")
        _k, prot_names, prot_i = self._choice("protocol")
        rows = [
            Item(tr("Dia", "Day"), value=_day_label(v["day"]), data="cyc:day"),
            Item(tr("Hora", "Time"), value=v["at"] + "▏", data="text:at",
                 detail=tr("mede sempre à mesma hora (de manhã, em jejum, antes do treino)",
                           "always measure at the same time (morning, fasted, before "
                           "training)")),
            Item(tr("Peso", "Weight"), value=f"{bd.fmt_num(v['weight'])} kg"
                 if v["weight"] is not None else "—", data="num:weight",
                 detail=tr("vem do último peso do diário · ←/→ ±0,1 · escreve o valor",
                           "from the last log weight · ←/→ ±0.1 · type the value")),
            Item(tr("Pregas a medir", "Skinfolds to take"), value=prot_names[prot_i],
                 data="cyc:protocol", dropdown=self._dropdown("protocol")),
            Item(tr("Adipómetro", "Caliper"), value=cal_names[cal_i], data="cyc:caliper",
                 dropdown=self._dropdown("caliper"),
                 detail=tr("usa sempre o mesmo · os teus na lista do separador",
                           "always use the same one · yours are listed on the tab")),
            Item(tr("Fita", "Tape"), value=tape_names[tape_i], data="cyc:tape",
                 dropdown=self._dropdown("tape")),
            Item(tr("Nota", "Note"), value=v["notes"] + "▏", data="text:notes")]
        sf = self.skinfold_sites()
        if sf:
            rows.append(Item(tr("Pregas (mm) · 2 ou 3 leituras",
                                "Skinfolds (mm) · 2 or 3 readings"), header=True,
                             tip=tr("Escreve 2 ou 3 leituras separadas por espaço; conta a "
                                    "mediana (ou a média, nas opções).",
                                    "Type 2 or 3 readings separated by spaces; the median "
                                    "counts (or the mean, in options).")))
            rows += [self._site_row(k) for k in sf]
        rows.append(Item(tr("Perímetros (cm)", "Girths (cm)"), header=True))
        rows += [self._site_row(k) for k in bd.GIRTHS]
        rows += self.result_rows(db)
        if self.session_id:
            rows.append(Item(tr("Apagar", "Delete"), button=True, action=self._delete))
        rows.append(Item(tr("Guardar", "Save"), button=True, primary=True, action=self.on_save))
        self.chrome.set(tr("Medição corporal", "Body measurement"),
                        _day_label(v["day"]) + " · " + profile_text(db),
                        tr("↑↓ percorrer · escreve as leituras · Enter abre as listas · Esc "
                           "voltar", "↑↓ scroll · type the readings · Enter opens the lists · "
                           "Esc back"))
        self.list.set_items(rows, keep_index=True)

    def result_rows(self, db) -> list[Item]:
        d = self.draft()
        rows = [Item(tr("Resultado", "Result"), header=True)]
        if not d["values"]:
            rows.append(Item(tr("Escreve as leituras para ver a % de massa gorda",
                                "Type the readings to see the body fat %"), enabled=False))
            return rows
        res = bd.result(db, d)
        main = res["main"]
        for e in res["estimates"]:
            star = "★ " if main is not None and e["method"] == main["method"] else ""
            det = []
            if e["density"] is not None:
                det.append(tr("densidade {d}", "density {d}", d=bd.fmt_num(e["density"], 4)))
            if e["sum"] is not None:
                det.append(tr("soma {s} mm", "sum {s} mm", s=bd.fmt_num(e["sum"])))
            if star:
                det.append(tr("a principal", "the main one"))
            rows.append(Item(star + e["name"], value=f"{bd.fmt_num(e['bf'])} %",
                             detail=" · ".join(det), enabled=False, data=("est", e["method"])))
        prof = res["profile"]
        vals = bd.values_of(d)
        for m in bd.METHODS:
            if m not in {e["method"] for e in res["estimates"]}:
                miss = bd.missing_for(vals, prof, m)
                if miss and len(miss) <= 3:
                    rows.append(Item(tr(*bd.METHOD_NAMES[m]), value="—",
                                     detail=tr("falta: {m}", "missing: {m}", m=", ".join(miss)),
                                     enabled=False))
        if res["wanted_missing"]:
            rows.append(Item(tr("Fórmula escolhida nas opções", "Formula chosen in options"),
                             detail=tr("ainda não dá ({m}): usei a melhor disponível",
                                       "not possible yet ({m}): used the best available",
                                       m=", ".join(res["wanted_missing"])), enabled=False))
        if res.get("range") and len(res["estimates"]) > 1:
            lo, hi = res["range"]
            rows.append(Item(tr("Diferença entre fórmulas", "Spread between formulas"),
                             value=f"{bd.fmt_num(lo)}–{bd.fmt_num(hi)} %",
                             detail=tr("normal: cada fórmula foi feita numa população; o que "
                                       "conta é a tendência com a mesma",
                                       "normal: each formula was built on one population; "
                                       "what counts is the trend with the same one"),
                             enabled=False))
        if res["bf"] is not None:
            rows.append(Item(tr("Categoria", "Category"), value=bd.category_name(
                res["category"]), detail=tr("limiares nas opções (por omissão os do ACE)",
                                            "thresholds in options (default: ACE)"),
                enabled=False, data=("category", res["category"])))
        if res["fat_kg"] is not None:
            rows.append(Item(tr("Gorda · magra", "Fat · lean"),
                             value=f"{bd.fmt_num(res['fat_kg'])} kg · "
                                   f"{bd.fmt_num(res['lean_kg'])} kg", enabled=False))
        extra = []
        if res["bmi"] is not None:
            extra.append(tr("IMC {v}", "BMI {v}", v=bd.fmt_num(res["bmi"])))
        if res["ffmi"] is not None:
            extra.append(tr("FFMI {v} (normalizado {n})", "FFMI {v} (normalised {n})",
                            v=bd.fmt_num(res["ffmi"]), n=bd.fmt_num(res["ffmi_norm"])))
        if res["whtr"] is not None:
            extra.append(tr("cintura/altura {v}", "waist/height {v}",
                            v=bd.fmt_num(res["whtr"], 2)))
        if res["whr"] is not None:
            extra.append(tr("cintura/anca {v}", "waist/hip {v}", v=bd.fmt_num(res["whr"], 2)))
        if extra:
            rows.append(Item(tr("Outros índices", "Other indices"), value=extra[0],
                             detail=" · ".join(extra[1:]), enabled=False))
        if self.session_id:
            ch = bd.changes(db, dict(d, id=self.session_id))
            if ch.get("bf") is not None:
                rows.append(Item(tr("Desde a anterior ({n} dias)", "Since the previous one "
                                    "({n} days)", n=ch["days"]),
                                 value=_signed(ch["bf"], tr("pontos", "points")),
                                 detail=tr("adipómetro diferente: compara com cuidado",
                                           "different caliper: compare with care")
                                 if ch.get("caliper_changed") else "", enabled=False))
        return rows

    # ------------------------------------------------------------ editar

    def num_adjust(self, field: str, steps: int, big: bool) -> None:
        if field == "weight":
            cur = self.v["weight"] if self.v["weight"] is not None else \
                float(self.app.db.athlete().weight_kg)
            self.v["weight"] = round(max(30.0, min(250.0, cur + steps * (1 if big else 0.1))),
                                     1)

    def num_set(self, field: str, value: float | None) -> None:
        if field == "weight":
            self.v["weight"] = value

    def cycle(self, field: str, step: int) -> None:
        if field == "day":
            d = date.fromisoformat(self.v["day"]) + timedelta(days=step)
            if d <= date.today():
                self.v["day"] = d.isoformat()
        elif field in ("protocol", "caliper", "tape"):
            keys, _n, cur = self._choice(field)
            self.v[field] = keys[(cur + step) % len(keys)]

    def choice_options(self, field: str):
        if field in ("protocol", "caliper", "tape"):
            _k, names, cur = self._choice(field)
            return names, cur
        return None

    def choice_pick(self, field: str, idx: int) -> None:
        if field in ("protocol", "caliper", "tape"):
            keys, _n, _c = self._choice(field)
            self.v[field] = keys[idx]

    def date_get(self, field: str) -> str | None:
        return self.v["day"]

    def date_set(self, field: str, iso: str) -> None:
        if date.fromisoformat(iso) <= date.today():
            self.v["day"] = iso
        self.refresh()

    def text_input(self, field: str, text: str) -> None:
        if field.startswith("site:"):
            k = field[5:]
            clean = "".join(c for c in text if c.isdigit() or c in " ,.;/")
            if clean:
                self.v["sites"][k] = (self.v["sites"].get(k, "") + clean)[:READINGS_MAX]
        elif field == "at":
            self.v["at"] = (self.v["at"] + "".join(c for c in text if c.isdigit() or c == ":")
                            )[:AT_MAX]
        elif field == "notes":
            self.v["notes"] = (self.v["notes"] + text)[:bd.NOTE_MAX]
        self.enter()

    def text_backspace(self, field: str) -> None:
        if field.startswith("site:"):
            k = field[5:]
            self.v["sites"][k] = self.v["sites"].get(k, "")[:-1]
            if not self.v["sites"][k]:
                del self.v["sites"][k]
        elif field in ("at", "notes"):
            self.v[field] = self.v[field][:-1]
        self.enter()

    # ------------------------------------------------------------ gravar e apagar

    def on_save(self) -> bool:
        from perennia.core import bp
        v = self.v
        if v["at"].strip() and bp.parse_time(v["at"]) is None:
            self.app.message(tr("A hora não se percebe: escreve 8, 0830 ou 8:30.",
                                "The time is unclear: type 8, 0830 or 8:30."))
            return False
        try:
            self.session_id = bd.save_session(
                self.app.db, self.session_id, day=v["day"],
                at=bp.parse_time(v["at"]) if v["at"].strip() else None,
                weight_kg=v["weight"], protocol=v["protocol"], caliper=v["caliper"],
                tape=v["tape"], notes=v["notes"], values=v["sites"])
        except ValueError as e:
            self.app.message(str(e))
            return False
        s = bd.session(self.app.db, self.session_id)
        self.v["at"] = s.get("at") or ""
        self.mark_saved()
        self.app.message(tr("Medição guardada · {t}", "Measurement saved · {t}",
                            t=bd.summary_text(self.app.db, s)))
        self.enter()
        return True

    def _delete(self) -> None:
        def go() -> None:
            bd.delete_session(self.app.db, self.session_id)
            self.mark_saved()
            self.app.pop()
        self.app.confirm(tr("Apagar esta medição?", "Delete this measurement?"),
                         tr("Saem também os valores que passou ao diário.",
                            "The values it copied to the log go too."), go,
                         yes=tr("Apagar", "Delete"))


# ====================================================================== evolução


class BodyTrendScreen(EditScreen):
    """A evolução de uma métrica (uma por medição), com a variação do primeiro ao último."""

    SEARCH = False

    def __init__(self, app):
        super().__init__(app)
        self.metrics = bd.trend_metrics()
        self.metric = "bf"
        self.days = TREND_RANGES[2]
        w, h = app.window.width, app.window.height
        self.chart = Chart(96, 112, w - 144, self._chart_h(h))
        self.summary = make_label("", font_size=12, color=TEXT, anchor_y="top")
        self._series: list = []

    @staticmethod
    def _chart_h(h: int) -> int:
        return max(140, h - 130 - 3 * 38 - 160)

    def on_resize(self, w: int, h: int) -> None:
        super().on_resize(w, h)
        self.chart = Chart(96, 112, w - 144, self._chart_h(h))
        self.enter()

    def _range_name(self, n: int) -> str:
        return tr("desde sempre", "all time") if n == 0 else \
            tr("últimos {n} dias", "last {n} days", n=n)

    def _metric(self) -> tuple[str, str, str]:
        return next((m for m in self.metrics if m[0] == self.metric), self.metrics[0])

    def enter(self) -> None:
        key_, name, unit = self._metric()
        rows = [Item(tr("Métrica", "Metric"), value=name, data="cyc:metric"),
                Item(tr("Intervalo", "Range"), value=self._range_name(self.days),
                     data="cyc:range")]
        self.chrome.set(tr("Medições corporais · evolução", "Body measurements · progress"),
                        profile_text(self.app.db), self.footer())
        self.list.set_items(rows, keep_index=True)
        self.list.set_visible_rows(3)
        data = bd.series(self.app.db, key_, self.days or None)
        self._series = data
        vals = [v for _d, v in data]
        nd = 2 if key_ == "whtr" else 1
        self.chart.show_line(name, vals, [d.strftime("%d/%m/%y") for d, _ in data],
                             tr("Precisa de 2 medições ou mais com esta métrica.",
                                "Needs 2 or more measurements with this metric."),
                             fmt=lambda v: bd.fmt_num(v, nd) + (f" {unit}" if unit else ""))
        if len(vals) >= 2:
            self.summary.text = tr(
                "primeira {a} · última {b} · variação {c} · mín {lo} · máx {hi} · {n} medições",
                "first {a} · last {b} · change {c} · min {lo} · max {hi} · {n} measurements",
                a=bd.fmt_num(vals[0], nd), b=bd.fmt_num(vals[-1], nd),
                c=_signed(vals[-1] - vals[0], tr("pontos", "points") if unit == "%" else unit, nd), lo=bd.fmt_num(min(vals), nd),
                hi=bd.fmt_num(max(vals), nd), n=len(vals))
        else:
            self.summary.text = ""

    def choice_options(self, field: str):
        if field == "metric":
            keys = [m[0] for m in self.metrics]
            return [m[1] for m in self.metrics], keys.index(self.metric)
        if field == "range":
            return [self._range_name(n) for n in TREND_RANGES], TREND_RANGES.index(self.days)
        return None

    def choice_pick(self, field: str, idx: int) -> None:
        if field == "metric":
            self.metric = self.metrics[idx][0]
        elif field == "range":
            self.days = TREND_RANGES[idx]

    def cycle(self, field: str, step: int) -> None:
        opts = self.choice_options(field)
        if opts:
            names, cur = opts
            self.choice_pick(field, (cur + step) % len(names))

    def agent_data(self) -> dict:
        return {"serie": [(d.isoformat(), v) for d, v in self._series]}

    def draw(self) -> None:
        super().draw()
        self.summary.x, self.summary.y = self.chart.x, self.chart.y + self.chart.height + 48
        self.summary.draw()
        self.chart.draw()


# ====================================================================== instrumentos


class BodyInstrumentsPopup(EditPopup):
    """Os teus adipómetros e fitas (um por linha; uma linha vazia tira-o)."""

    W = 720

    def __init__(self, app):
        super().__init__(app)
        self.v = {"caliper": bd.instruments(app.db, "caliper"),
                  "tape": bd.instruments(app.db, "tape")}

    def title(self) -> str:
        return tr("Instrumentos", "Instruments")

    def subtitle(self) -> str:
        return tr("Cada medição guarda o que usaste: compara-se melhor com o mesmo",
                  "Each measurement keeps what you used: it compares best with the same one")

    def state(self):
        return json.dumps(self.v)

    def rows(self) -> list[Item]:
        rows: list[Item] = []
        for kind, head, one, add in (
                ("caliper", tr("Adipómetros", "Calipers"), tr("Adipómetro {i}", "Caliper {i}"),
                 tr("+ Juntar um adipómetro", "+ Add a caliper")),
                ("tape", tr("Fitas", "Tapes"), tr("Fita {i}", "Tape {i}"),
                 tr("+ Juntar uma fita", "+ Add a tape"))):
            rows.append(Item(head, header=True))
            for i, name in enumerate(self.v[kind]):
                rows.append(Item(one.format(i=i + 1), value=name + "▏",
                                 data=f"text:{kind}:{i}"))
            if len(self.v[kind]) < bd.MAX_INSTRUMENTS:
                rows.append(Item(add, action=lambda k=kind: self._add(k)))
        return rows

    def _add(self, kind: str) -> None:
        self.v[kind].append("")
        self.enter()
        self.list.select_data(f"text:{kind}:{len(self.v[kind]) - 1}")
        self.enter()

    def text_input(self, field: str, text: str) -> None:
        kind, i = field.split(":")
        i = int(i)
        self.v[kind][i] = (self.v[kind][i] + text)[:bd.INSTRUMENT_MAX]
        self.enter()

    def text_backspace(self, field: str) -> None:
        kind, i = field.split(":")
        i = int(i)
        self.v[kind][i] = self.v[kind][i][:-1]
        self.enter()

    def commit(self) -> bool:
        try:
            for kind in ("caliper", "tape"):
                self.v[kind] = bd.set_instruments(self.app.db, kind, self.v[kind])
        except ValueError as e:
            self.app.message(str(e))
            return False
        return True


# ====================================================================== perfil


class BodyProfilePopup(EditPopup):
    """Sexo, altura e data de nascimento: o que as fórmulas precisam."""

    W = 720
    DATE_FIELDS = ("birth",)

    def __init__(self, app):
        super().__init__(app)
        ath = app.db.athlete()
        self.v = {"sex": bd.sex(app.db), "height": bd.height_cm(app.db),
                  "birth": ath.birth_date or ""}

    def title(self) -> str:
        return tr("O teu perfil", "Your profile")

    def subtitle(self) -> str:
        return tr("As fórmulas das pregas usam o sexo e a idade; a da Marinha, o IMC e o FFMI "
                  "usam a altura", "The skinfold formulas use sex and age; the Navy one, BMI "
                  "and FFMI use the height")

    def _sexes(self) -> list[tuple[str, str]]:
        return [("male", tr("Homem", "Man")), ("female", tr("Mulher", "Woman"))]

    def rows(self) -> list[Item]:
        sx = self._sexes()
        cur = [k for k, _ in sx].index(self.v["sex"])

        def pick(i: int) -> None:
            self.v["sex"] = sx[i][0]
            self.enter()
        birth = self.v["birth"]
        return [Item(tr("Sexo", "Sex"), value=sx[cur][1], data="cyc:sex",
                     dropdown=Dropdown([n for _k, n in sx], cur, pick),
                     detail=tr("também escolhe a tabela do perfil de potência",
                               "also picks the power profile table")),
                Item(tr("Altura", "Height"), value=f"{self.v['height']:.0f} cm"
                     if self.v["height"] else "—", data="num:height",
                     detail=tr("←/→ ±1 cm · escreve o valor", "←/→ ±1 cm · type the value")),
                Item(tr("Data de nascimento", "Date of birth"),
                     value=_day_label(birth) if birth else "—", data="cyc:birth",
                     detail=tr("Enter abre o calendário", "Enter opens the calendar"))]

    def num_adjust(self, field: str, steps: int, big: bool) -> None:
        if field == "height":
            cur = self.v["height"] or 170.0
            self.v["height"] = max(100.0, min(230.0, cur + steps * (10 if big else 1)))

    def num_set(self, field: str, value: float | None) -> None:
        if field == "height":
            self.v["height"] = value

    def cycle(self, field: str, step: int) -> None:
        if field == "sex":
            self.v["sex"] = "female" if self.v["sex"] == "male" else "male"
        elif field == "birth":
            base = date.fromisoformat(self.v["birth"]) if self.v["birth"] else \
                date(date.today().year - 40, 1, 1)
            self.v["birth"] = (base + timedelta(days=step)).isoformat()

    def date_get(self, field: str) -> str | None:
        return self.v["birth"] or f"{date.today().year - 40:04d}-01-01"

    def date_set(self, field: str, iso: str) -> None:
        if date.fromisoformat(iso) <= date.today():
            self.v["birth"] = iso
        self.refresh()

    def commit(self) -> bool:
        db = self.app.db
        h = self.v["height"]
        if h is not None and not 100 <= h <= 230:
            self.app.message(tr("A altura tem de estar entre 100 e 230 cm.",
                                "Height must be between 100 and 230 cm."))
            return False
        bd.set_sex(db, self.v["sex"])
        bd.set_height(db, h)
        if self.v["birth"]:
            ath = db.athlete()
            ath.birth_date = self.v["birth"]
            ath.birth_year = int(self.v["birth"][:4])
            db.save_athlete(ath)
        return True


# ====================================================================== como medir


GUIDE = (
    (("Antes de começar", "Before you start"),
     ("Mede de manhã, em jejum e antes do treino; sempre do lado direito do corpo.",
      "Measure in the morning, fasted and before training; always on the right side."),
     ("Usa sempre o mesmo adipómetro e a mesma fita: cada um lê um pouco diferente.",
      "Always use the same caliper and tape: each reads a little differently."),
     ("Marca os pontos com uma caneta da primeira vez; uma fotografia ajuda a repetir.",
      "Mark the points with a pen the first time; a photo helps you repeat them.")),
    (("Pregas (adipómetro)", "Skinfolds (caliper)"),
     ("Agarra a pele e a gordura entre o polegar e o indicador, ~8 cm de largura, e "
      "afasta-as do músculo.", "Pinch skin and fat between thumb and index finger, ~8 cm "
      "wide, and lift them off the muscle."),
     ("Põe o adipómetro 1 cm ao lado dos dedos, a meio da prega, e lê 1–2 s depois de o "
      "soltar.", "Place the caliper 1 cm beside the fingers, mid-fold, and read 1–2 s "
      "after releasing it."),
     ("Faz 2 leituras em cada local, por rotação (não seguidas no mesmo); se diferirem mais "
      "do que o limite das opções, faz uma 3.ª.", "Take 2 readings at each site, in rotation "
      "(not back to back on the same one); if they differ by more than the limit in options, "
      "take a 3rd.")),
    (("Perímetros (fita)", "Girths (tape)"),
     ("Fita justa à pele, sem a enterrar, paralela ao chão.",
      "Tape snug on the skin, not digging in, parallel to the floor."),
     ("Na cintura e no abdómen, lê no fim de uma expiração normal, sem encolher a barriga.",
      "At the waist and abdomen, read at the end of a normal breath out, belly relaxed.")),
)


class BodyGuideScreen(Screen):
    """Onde e como medir cada local (o mesmo texto aparece no editor, ao passar o rato)."""

    SEARCH = False
    AGENT = False

    def __init__(self, app):
        super().__init__(app)
        self.list.max_columns = 1

    def _text(self, text: str, indent: int = 0) -> list[Item]:
        w = max(240.0, float(self.app.window.width - 96) - 36 - indent * 18)
        return [Item(line, enabled=False, indent=indent)
                for line in wrap_lines(text, w, 14, max_lines=8)]

    def enter(self) -> None:
        rows: list[Item] = []
        for head, *lines in GUIDE:
            rows.append(Item(tr(*head), header=True))
            for pt, en in lines:
                rows += self._text("• " + tr(pt, en))
        for kind, head in ((bd.SKINFOLD, tr("Onde, prega a prega", "Where, site by site")),
                           (bd.GIRTH, tr("Onde, perímetro a perímetro",
                                         "Where, girth by girth"))):
            rows.append(Item(head, header=True))
            for s in bd.SITES:
                if s.kind == kind:
                    rows.append(Item(s.name(), detail=s.how(), enabled=False, tip=s.how()))
        rows.append(Item(tr("Que pregas para cada fórmula", "Which skinfolds for each formula"),
                         header=True))
        sx = bd.sex(self.app.db)
        for m in ("jp7", "jp3", "dw4"):
            rows += self._text(tr(*bd.METHOD_NAMES[m]) + ": " + ", ".join(
                bd.SITE[k].name() for k in bd.method_sites(m, sx)))
        rows += self._text(tr("Marinha dos EUA: pescoço e abdómen (homem) ou cintura e anca "
                              "(mulher), e a altura.", "US Navy: neck and abdomen (man) or "
                              "waist and hips (woman), and the height."))
        self.chrome.set(tr("Como medir", "How to measure"),
                        tr("Pregas com o adipómetro, perímetros com a fita",
                           "Skinfolds with the caliper, girths with the tape"),
                        tr("↑↓ percorrer · Esc voltar", "↑↓ scroll · Esc back"))
        self.list.set_items(rows, keep_index=True)
