"""(ronda 61) O tradutor de treinos de resistência: escreve-se ou cola-se o treino em texto
(«Aquecimento 10 min, 5x4 min a 105 % FTP rec 3 min, retorno 10 min») e vê-se logo como fica
nos blocos do construtor — antes de o gravar ou de o abrir no construtor por blocos.

* **Texto do treino** — a janela de escrever (Enter muda de linha, Ctrl+V cola);
* **Colar da área de transferência**;
* **Desporto ▾** — ciclismo, corrida, remo ou natação (se o texto parecer de outro, diz);
* **Tipo ▾** e **Vista ▾** — ERG ou Manual, e a vista do construtor (zonas de potência, ritmo,
  FC, RPE); «Automático» escolhe pelos alvos que o texto usa;
* **Resultado** — cada repetição e cada bloco, com a duração e o alvo na vista escolhida; as
  linhas que não percebeu e os avisos vêm à parte;
* **Abrir no construtor** / **Guardar na lista** — em baixo.

O núcleo está em `perennia.core.endurance_translator` (local, sem IA).
"""
from __future__ import annotations

from perennia.core import blocks as bk
from perennia.core import endurance_translator as et
from perennia.core import intensity as it
from perennia.core import sports as sp
from perennia.core import workout_meta as wm
from perennia.core.i18n import tr
from perennia.core.units import hms
from perennia.ui.app import Screen
from perennia.ui.goal_popup import GoalPopup
from perennia.ui.widgets import Dropdown, Item
from perennia.ui.workout_translator_screens import TranslatorText

NAME_LIMIT = et.NAME_LIMIT
INDENT = "    "
MAX_ROWS = 160                 # linhas de blocos por treino na lista (o resto resume-se)


def sport_label(sport: str) -> str:
    return sp.name(sport)


class EnduranceTranslator(Screen):
    """O tradutor: o texto em cima, o resultado por baixo, Abrir no construtor / Guardar."""

    SEARCH = False
    AGENT = True

    def __init__(self, app, sport: str = "cycling", text: str = "", on_done=None):
        super().__init__(app)
        self.sport = sport if sport in et.SPORTS else "cycling"
        self.text = text or ""
        self.names: dict[int, str] = {}
        self.control: str | None = None          # None = automático
        self.mode: str | None = None
        self.on_done = on_done
        self.res: et.Result | None = None
        self._translate()

    # ------------------------------------------------------------- tradução

    def _translate(self) -> None:
        db = self.app.db
        self.cfg = et.cfg_from(db)
        self.ctx = it.Context.from_db(db, self.sport)
        self.res = et.preview(db, self.text, self.sport, self.cfg) if self.text.strip() \
            else None
        self.blocks = [et.to_blocks(w, self.cfg) for w in self.res.workouts] if self.res \
            else []

    def name_of(self, i: int) -> str:
        return self.names.get(i) or (et.default_name(self.res, i) if self.res else "")

    def controls(self) -> list[str]:
        return [c for c in wm.CONTROLS if (self.sport, c) in wm.MODES]

    def control_of(self, i: int) -> str:
        if self.control in self.controls():
            return self.control
        return et.guess_control(self.sport, self.auto_mode(i))

    def auto_mode(self, i: int) -> str:
        if self.res and i < len(self.res.workouts):
            return et.guess_mode(self.res.workouts[i], self.sport)
        return wm.modes(self.sport, wm.default_control(self.sport))[0]

    def mode_of(self, i: int) -> str:
        control = self.control_of(i)
        modes = wm.modes(self.sport, control)
        if self.mode in modes:
            return self.mode
        return et.fit_mode(self.sport, control, self.auto_mode(i))

    # ----------------------------------------------------------------- lista

    def enter(self) -> None:
        n_lines = len([x for x in self.text.splitlines() if x.strip()])
        first = next((x.strip() for x in self.text.splitlines() if x.strip()), "")
        sports = list(et.SPORTS)
        items = [
            Item(tr("Texto do treino", "Workout text"),
                 value=(tr("{n} linhas", "{n} lines", n=n_lines) if n_lines != 1 else
                        tr("1 linha", "1 line")) if n_lines else tr("vazio", "empty"),
                 detail=(first[:90] + ("…" if len(first) > 90 else "")) if first else
                 tr("Enter escreve (ou cola com Ctrl+V): «Aquecimento 10 min, 5x4 min a 105 % "
                    "rec 3 min»…", "Enter types (or pastes with Ctrl+V): “Warm-up 10 min, "
                    "5x4 min at 105 % rec 3 min”…"),
                 action=self.edit_text, data="text"),
            Item(tr("Colar da área de transferência", "Paste from the clipboard"),
                 detail=tr("substitui o texto pelo que copiaste (de uma mensagem, de um PDF…)",
                           "replaces the text with what you copied (from a message, a PDF…)"),
                 action=self.paste, data="paste"),
            Item(tr("Desporto", "Sport"), value=sport_label(self.sport),
                 detail=tr("onde fica o treino e que limiares contam (FTP, ritmo, CSS)",
                           "where the workout goes and which thresholds count (FTP, pace, "
                           "CSS)"),
                 dropdown=Dropdown([sport_label(s) for s in sports], sports.index(self.sport),
                                   self._pick_sport, title=tr("Desporto", "Sport")),
                 data="sport"),
        ]
        guess = self.res.guessed if self.res else None
        if guess and guess != self.sport and self.cfg.guess_sport:
            items.append(Item(tr("O texto parece de {s}", "The text looks like {s}",
                                 s=sport_label(guess).lower()),
                              detail=tr("Enter muda o desporto para {s}",
                                        "Enter switches the sport to {s}",
                                        s=sport_label(guess).lower()),
                              action=lambda g=guess: self._set_sport(g), data="guess"))
        items += self._type_items()
        if not self.text.strip():
            items.append(Item(tr("Ver um exemplo", "See an example"),
                              detail=tr("põe no texto um treino de {s} com o que o tradutor "
                                        "percebe", "fills the text with a {s} workout showing "
                                        "what the translator understands",
                                        s=sport_label(self.sport).lower()),
                              action=self.example, data="example"))
        items += self._result_items()
        n = len(self.res.workouts) if self.res else 0
        if n:
            items.append(Item(tr("Abrir no construtor", "Open in the builder") if n == 1 else
                              tr("Abrir o 1.º no construtor", "Open the 1st in the builder"),
                              button=True, primary=n == 1, action=lambda: self.open_builder(0),
                              data="open"))
            items.append(Item(tr("Guardar na lista", "Save to the list") if n == 1 else
                              tr("Guardar os {n} treinos", "Save the {n} workouts", n=n),
                              button=True, primary=n > 1, action=self.save, data="save"))
        self.chrome.set(tr("Tradutor de treinos", "Workout translator") + " · " +
                        sport_label(self.sport), self._subtitle(), self.footer())
        self.list.set_items(items, keep_index=True)

    def _subtitle(self) -> str:
        if not self.res:
            return tr("Texto corrido ou por pontos → blocos do construtor (sem IA, no "
                      "computador)", "Running text or bullet points → builder blocks (no AI, "
                      "on this computer)")
        n = len(self.res.workouts)
        nb = sum(len(b) for b in self.blocks)
        out = (tr("{n} treinos", "{n} workouts", n=n) + " · " if n > 1 else "") + \
            (tr("{k} blocos", "{k} blocks", k=nb) if nb != 1 else tr("1 bloco", "1 block"))
        nu = len(self.res.unknown)
        if nu:
            out += " · " + (tr("{n} linhas por perceber", "{n} lines not understood", n=nu)
                            if nu > 1 else tr("1 linha por perceber", "1 line not understood"))
        return out

    def _type_items(self) -> list[Item]:
        out = []
        ctrls = self.controls()
        auto_c = self.control_of(0) if self.control is None else None
        if len(ctrls) > 1:
            labels = [tr("Automático · {t}", "Automatic · {t}",
                         t=wm.control_name(auto_c or self.control_of(0)))] + \
                [wm.control_name(c) for c in ctrls]
            cur = 0 if self.control not in ctrls else ctrls.index(self.control) + 1
            out.append(Item(tr("Tipo", "Type"), value=labels[cur],
                            detail=tr("ERG: o aparelho segue os alvos",
                                      "ERG: the device follows the targets"),
                            dropdown=Dropdown(labels, cur, self._pick_control,
                                              title=tr("Tipo", "Type")), data="control"))
        modes = list(wm.modes(self.sport, self.control_of(0)))
        auto_m = et.fit_mode(self.sport, self.control_of(0), self.auto_mode(0))
        labels = [tr("Automático · {m}", "Automatic · {m}", m=it.mode_name(auto_m))] + \
            [it.mode_name(m) for m in modes]
        cur = 0 if self.mode not in modes else modes.index(self.mode) + 1
        out.append(Item(tr("Vista", "View"), value=labels[cur],
                        detail=tr("como se mostram os alvos", "how targets are shown"),
                        dropdown=Dropdown(labels, cur, self._pick_mode,
                                          title=tr("Vista", "View")), data="mode"))
        return out

    def _result_items(self) -> list[Item]:
        if not self.res:
            return []
        out: list[Item] = []
        if self.res.truncated:
            out.append(Item(tr("O texto é comprido demais: só li os primeiros {n} caracteres",
                               "The text is too long: I only read the first {n} characters",
                               n=self.cfg.max_chars),
                            detail=tr("opção «Tamanho máximo do texto»",
                                      "option “Maximum text length”"), enabled=False))
        if self.res.too_many:
            out.append(Item(tr("Repetições a mais: o treino fica nos primeiros {n} blocos",
                               "Too many repeats: the workout keeps the first {n} blocks",
                               n=self.cfg.max_blocks),
                            detail=tr("opção «Máximo de blocos por treino»",
                                      "option “Maximum blocks per workout”"), enabled=False))
        for wi, w in enumerate(self.res.workouts):
            mode = self.mode_of(wi)
            blocks = self.blocks[wi]
            est = bk.estimate(blocks, self.ctx)
            val = hms(est["seconds"])
            if est["meters"]:
                val += f" · {est['meters'] / 1000:.1f} km"
            load = (f"TSS ≈ {est['tss']:.0f}" if self.sport == "cycling" else
                    tr("carga ≈ {v}", "load ≈ {v}", v=f"{est['tss']:.0f}"))
            out.append(Item(self.name_of(wi), header=True, value=val + " · " + load))
            out.append(Item(tr("Nome do treino", "Workout name"), value=self.name_of(wi),
                            detail=tr("Enter muda o nome", "Enter changes the name"),
                            action=lambda i=wi: self.edit_name(i), data=("name", wi)))
            if len(self.res.workouts) > 1:
                out.append(Item(tr("Abrir este no construtor", "Open this one in the builder"),
                                action=lambda i=wi: self.open_builder(i), data=("open", wi)))
            desc = et.description(w)
            if desc:
                out.append(Item(tr("Descrição", "Description"), detail=desc[:200],
                                enabled=False, data=("desc", wi)))
            rows = et.rows(w.items)
            for k, (depth, x) in enumerate(rows[:MAX_ROWS]):
                out.append(self._row(wi, k, depth, x, mode))
            if len(rows) > MAX_ROWS:
                out.append(Item(tr("… e mais {n} linhas", "… and {n} more lines",
                                   n=len(rows) - MAX_ROWS), enabled=False))
        if self.res.notes:
            out.append(Item(tr("Avisos", "Notes"), header=True))
            for ln, text in self.res.notes[:20]:
                out.append(Item(tr("Linha {n}", "Line {n}", n=ln), detail=text, enabled=False,
                                data=("note", ln)))
        if self.res.unknown:
            out.append(Item(tr("Linhas que não percebi", "Lines I didn't understand"),
                            header=True, value=tr("ficam na descrição", "kept in the "
                                                  "description")
                            if self.cfg.unknown_to_desc else ""))
            for ln, text, why in self.res.unknown[:40]:
                out.append(Item(tr("Linha {n}: {t}", "Line {n}: {t}", n=ln, t=text[:80]),
                                detail=why, enabled=False, data=("unknown", ln)))
        if not self.res.workouts:
            out.append(Item(tr("Nenhum bloco", "No block"), enabled=False,
                            detail=tr("escreve durações ou distâncias: «5x4 min a 105 %»",
                                      "write durations or distances: “5x4 min at 105 %”")))
        return out

    def _row(self, wi: int, k: int, depth: int, x, mode: str) -> Item:
        pad = INDENT * depth
        if isinstance(x, et.Repeat):
            return Item(pad + f"{x.n} ×", value=et.repeat_text(x)[len(f"{x.n} × "):],
                        detail=tr("da linha {n}", "from line {n}", n=x.line) if x.line else "",
                        enabled=False, data=("repeat", wi, k))
        between = isinstance(x, tuple)
        st = x[1] if between else x
        label = et.kind_name(st.kind)
        if between:
            label = tr("Recuperação entre repetições", "Recovery between repeats")
        if st.cue:
            label += " · " + st.cue
        detail = " · ".join(b for b in (et.target_text(st, self.ctx, mode),
                                        et.extras_text(st)) if b)
        return Item(pad + label, value=et.dur_text(st), detail=detail, tip=st.said[:200],
                    enabled=False, data=("block", wi, k))

    # -------------------------------------------------------------- ações

    def _refresh(self) -> None:
        self._translate()
        self.enter()

    def set_text(self, text: str) -> None:
        self.text = (text or "")[:self.cfg.max_chars * 2]
        self.names.clear()
        self._refresh()

    def edit_text(self) -> None:
        self.app.push(TranslatorText(self.app, self.text, self.cfg.max_chars, self.set_text,
                                     sub=tr("Durações, repetições, alvos, recuperações… por "
                                            "pontos ou em texto corrido",
                                            "Durations, repeats, targets, recoveries… as "
                                            "bullet points or running text")))

    def paste(self) -> None:
        from perennia.ui.connect_screens import clipboard_text
        got = clipboard_text(self.app.window)
        if not got.strip():
            self.app.message(tr("A área de transferência está vazia.", "The clipboard is empty."))
            return
        self.set_text(got.replace("\r\n", "\n"))

    def example(self) -> None:
        self.set_text(et.example(self.sport))

    def _set_sport(self, sport: str) -> None:
        if sport in et.SPORTS and sport != self.sport:
            self.sport = sport
            self.control = self.mode = None
            self._refresh()

    def _pick_sport(self, k: int) -> None:
        if 0 <= k < len(et.SPORTS):
            self._set_sport(et.SPORTS[k])

    def _pick_control(self, k: int) -> None:
        ctrls = self.controls()
        self.control = ctrls[k - 1] if 1 <= k <= len(ctrls) else None
        if self.mode not in wm.modes(self.sport, self.control_of(0)):
            self.mode = None
        self.enter()

    def _pick_mode(self, k: int) -> None:
        modes = list(wm.modes(self.sport, self.control_of(0)))
        self.mode = modes[k - 1] if 1 <= k <= len(modes) else None
        self.enter()

    def edit_name(self, i: int) -> None:
        def put(v: str) -> None:
            if v.strip():
                self.names[i] = v.strip()[:NAME_LIMIT]
            else:
                self.names.pop(i, None)
            self.enter()
        self.app.push(GoalPopup(self.app, tr("Nome do treino", "Workout name"),
                                tr("Vazio = o título do texto", "Empty = the text's title"),
                                self.name_of(i), NAME_LIMIT, put))

    def open_builder(self, i: int) -> None:
        if not self.res or i >= len(self.res.workouts) or not self.blocks[i]:
            return
        from perennia.ui.builder_screens import BlockBuilder
        b = BlockBuilder(self.app, self.sport, None, control=self.control_of(i))
        b.load_translated(self.name_of(i), et.description(self.res.workouts[i]),
                          [bk.Block(x.kind, x.dur_type, x.dur, x.lo, x.hi, x.cue,
                                    dict(x.extra)) for x in self.blocks[i]], self.mode_of(i))
        if self.on_done is not None:
            b.on_saved = lambda wid, name, cb=self.on_done: cb([wid])
        self.app.push(b)

    def save(self) -> None:
        if not self.res or not self.res.workouts:
            self.app.message(tr("Não há blocos para guardar.", "There are no blocks to save."))
            return
        n = len(self.res.workouts)
        try:
            ids = et.save(self.app.db, self.res, [self.name_of(i) for i in range(n)],
                          [self.control_of(i) for i in range(n)],
                          [self.mode_of(i) for i in range(n)], self.cfg)
        except ValueError as e:
            self.app.message(str(e))
            return
        names = [self.name_of(i) for i in range(n)]
        cb = self.on_done
        self.app.pop()                       # primeiro sai (o aviso abre-se por cima da lista)
        if cb is not None:
            cb(ids)
        if len(ids) == 1:
            self.app.workout_saved(names[0])
        else:
            self.app.notify(tr("{n} treinos guardados", "{n} workouts saved", n=len(ids)),
                            ", ".join(names)[:300])

    def agent_data(self) -> dict:
        return {"tradutor": {"desporto": self.sport, "texto": self.text[:2000],
                             "blocos": sum(len(b) for b in self.blocks)}}


def translator_item(app, sport: str, on_done=None) -> Item:
    """«Tradutor de treinos» nas listas de treinos do ciclismo, da corrida, do remo e da
    natação."""
    return Item(tr("Tradutor de treinos", "Workout translator"),
                detail=tr("texto → treino: escreve ou cola as séries, as durações e os alvos",
                          "text → workout: type or paste the intervals, durations and "
                          "targets"),
                action=lambda: app.push(EnduranceTranslator(app, sport, on_done=on_done)),
                data="translator")
