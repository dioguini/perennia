"""(ronda 59) O tradutor de treinos: escreve-se ou cola-se o treino em texto (corrido ou por
pontos) e vê-se logo como fica na Perennia — blocos, exercícios e séries — antes de o gravar
ou de o abrir no construtor por blocos.

* **Texto do treino** — a janela de escrever (Enter muda de linha, Ctrl+V cola);
* **Colar da área de transferência** — o texto copiado de uma mensagem, de um PDF…;
* **Modalidade ▾** — onde fica o treino (Força, HIIT, Kettlebell…) e os exercícios novos;
* **Resultado** — cada exercício com a prescrição e o exercício da Perennia que lhe
  corresponde; Enter (▾) troca-o por outro; as linhas que não percebeu vêm à parte;
* **Abrir no construtor** / **Guardar na lista** — em baixo.

O núcleo está em `perennia.core.workout_translator` (local, sem IA).
"""
from __future__ import annotations

from perennia.core import gym
from perennia.core import strength_builder as sb
from perennia.core import workout_translator as wt
from perennia.core.i18n import tr
from perennia.ui.app import Screen
from perennia.ui.goal_popup import GoalPopup
from perennia.ui.widgets import Dropdown, Item

NAME_LIMIT = 80


def rest_text(sec: int) -> str:
    """90 → «1:30»; 120 → «2 min»; 45 → «45 s»."""
    sec = int(sec or 0)
    if sec < 60:
        return f"{sec} s"
    m, r = divmod(sec, 60)
    return f"{m} min" if not r else f"{m}:{r:02d}"


def short_prescription(e: dict, circuit: bool) -> str:
    """A prescrição do construtor sem o descanso (vai para o detalhe) e, num circuito, sem o
    «1 ×» (cada exercício é uma vez por volta)."""
    bits = [b for b in sb.prescription(e).split(" · ")
            if not (b.endswith(" s") and b[:-2].replace("/", "").isdigit())]
    out = " · ".join(bits)
    if circuit and out.startswith("1 × "):
        out = out[4:]
    return out


def kind_text(b: dict) -> str:
    out = sb.kind_name(b["kind"])
    if b["kind"] == "circuit":
        out += tr(" · {n} voltas", " · {n} rounds", n=b["rounds"])
    return out


class TranslatorText(GoalPopup):
    """A janela de escrever o treino: várias linhas, Ctrl+V cola; um texto comprido mostra as
    últimas linhas (as que cabem), para se ver o que se está a escrever."""

    LINE_PX = 19

    def __init__(self, app, text: str, limit: int, on_save, sub: str | None = None):
        super().__init__(app, tr("Texto do treino", "Workout text"),
                         sub or tr("Séries, repetições, carga, descanso… por pontos ou em texto "
                                   "corrido", "Sets, reps, load, rest… as bullet points or "
                                   "running text"),
                         text, limit, on_save, multiline=True)
        self.body.font_size = 12

    def enter(self) -> None:
        super().enter()
        self.chrome.set(self.title_text, self.sub_text,
                        tr("Escreve · Enter muda de linha · Ctrl+V cola · Del limpa · Esc cancela",
                           "Type · Enter new line · Ctrl+V pastes · Del clears · Esc cancels"))

    def _visible(self) -> str:
        """As últimas linhas do texto que cabem na caixa (as compridas contam pelo que
        embrulham)."""
        box_h = max(40, self.box.height - 24)
        width = max(80, self.box.width - 28)
        per_line = max(10, int(width / 7.2))                 # ~7 px por letra a 12 pt
        room = max(2, int(box_h // self.LINE_PX))
        shown, used = [], 0
        for ln in reversed(self.text.split("\n")):
            need = max(1, -(-len(ln) // per_line))
            if used + need > room:
                break
            shown.append(ln)
            used += need
        shown.reverse()
        cut = len(shown) < len(self.text.split("\n"))
        return ("…\n" if cut else "") + "\n".join(shown)

    def _render(self) -> None:
        self.body.text = self._visible() + "▏"
        self.counter.text = f"{len(self.text)} / {self.limit}"

    def on_key(self, symbol: int, modifiers: int) -> bool:
        from pyglet.window import key
        if symbol == key.V and modifiers & (key.MOD_CTRL | getattr(key, "MOD_COMMAND", 0)):
            from perennia.ui.connect_screens import clipboard_text
            got = clipboard_text(self.app.window)
            if got:
                self.on_text(got.replace("\r\n", "\n"))
            else:
                self.app.message(tr("A área de transferência está vazia.",
                                    "The clipboard is empty."))
            return True
        return super().on_key(symbol, modifiers)


class WorkoutTranslator(Screen):
    """O tradutor: o texto em cima, o resultado por baixo, Abrir no construtor / Guardar."""

    SEARCH = False
    AGENT = True

    def __init__(self, app, modality: str = "strength", text: str = "", on_done=None):
        super().__init__(app)
        mods = [m for m in gym.modalities() if not m.laps]
        self.mods = mods
        self.modality = modality if any(m.key == modality for m in mods) else "strength"
        self.text = text or ""
        self.names: dict[int, str] = {}               # o nome que se escreveu, por treino
        self.overrides: dict[str, dict] = {}          # «agachamento» → o exercício escolhido
        self.on_done = on_done
        self.res: wt.Result | None = None
        self.structs: list[dict] = []
        self._ex_cache: list[dict] | None = None
        self._translate()

    # ------------------------------------------------------------- tradução

    def _exercises(self) -> list[dict]:
        if self._ex_cache is None:
            gym.ensure(self.app.db)
            self._ex_cache = gym.exercises(self.app.db, include_archived=True)
        return self._ex_cache

    def _translate(self) -> None:
        db = self.app.db
        self.cfg = wt.cfg_from(db)
        matcher = wt.Matcher(self._exercises(), self.cfg.aliases)
        matcher.overrides = dict(self.overrides)       # as trocas feitas aqui mandam
        if self.text.strip():
            self.res, self.structs = wt.preview(db, self.text, self.modality, self.cfg, matcher)
        else:
            self.res, self.structs = None, []

    def name_of(self, i: int) -> str:
        return self.names.get(i) or (wt.default_name(self.res, i) if self.res else "")

    # ----------------------------------------------------------------- lista

    def enter(self) -> None:
        mod = gym.modality(self.modality)
        n_lines = len([x for x in self.text.splitlines() if x.strip()])
        first = next((x.strip() for x in self.text.splitlines() if x.strip()), "")
        items = [
            Item(tr("Texto do treino", "Workout text"),
                 value=(tr("{n} linhas", "{n} lines", n=n_lines) if n_lines != 1 else
                        tr("1 linha", "1 line")) if n_lines else tr("vazio", "empty"),
                 detail=(first[:90] + ("…" if len(first) > 90 else "")) if first else
                 tr("Enter escreve (ou cola com Ctrl+V) o treino: «Supino 4x8 60 kg, descanso "
                    "2 min»…", "Enter types (or pastes with Ctrl+V) the workout: “Bench press "
                    "4x8 60 kg, rest 2 min”…"),
                 action=self.edit_text, data="text"),
            Item(tr("Colar da área de transferência", "Paste from the clipboard"),
                 detail=tr("substitui o texto pelo que copiaste (de uma mensagem, de um PDF…)",
                           "replaces the text with what you copied (from a message, a PDF…)"),
                 action=self.paste, data="paste"),
            Item(tr("Modalidade", "Modality"), value=mod.name,
                 detail=tr("onde fica o treino (e os exercícios novos)",
                           "where the workout goes (and the new exercises)"),
                 dropdown=Dropdown([m.name for m in self.mods],
                                   next((i for i, m in enumerate(self.mods)
                                         if m.key == self.modality), 0),
                                   self._pick_modality, title=tr("Modalidade", "Modality")),
                 data="modality"),
        ]
        if not self.text.strip():
            items.append(Item(tr("Ver um exemplo", "See an example"),
                              detail=tr("põe no texto um treino com tudo o que o tradutor "
                                        "percebe", "fills the text with a workout showing "
                                        "everything the translator understands"),
                              action=self.example, data="example"))
        items += self._result_items()
        n = len(self.structs)
        has = bool(self.res and self.res.n_exercises())
        if has:
            items.append(Item(tr("Abrir no construtor", "Open in the builder") if n == 1 else
                              tr("Abrir o 1.º no construtor", "Open the 1st in the builder"),
                              button=True, primary=n == 1, action=lambda: self.open_builder(0),
                              data="open"))
            items.append(Item(tr("Guardar na lista", "Save to the list") if n == 1 else
                              tr("Guardar os {n} treinos", "Save the {n} workouts", n=n),
                              button=True, primary=n > 1, action=self.save, data="save"))
        sub = tr("Texto corrido ou por pontos → treino da Perennia (sem IA, no computador)",
                 "Running text or bullet points → Perennia workout (no AI, on this computer)")
        if self.res:
            k = self.res.n_exercises()
            new = len(self.res.new_exercises())
            sub = (tr("{n} treinos", "{n} workouts", n=n) + " · " if n > 1 else "") + \
                (tr("{k} exercícios", "{k} exercises", k=k) if k != 1 else
                 tr("1 exercício", "1 exercise"))
            if new:
                sub += " · " + (tr("{n} novos", "{n} new", n=new) if new > 1 else
                                tr("1 novo", "1 new"))
            nu = len(self.res.unknown)
            if nu:
                sub += " · " + (tr("{n} linhas por perceber", "{n} lines not understood", n=nu)
                                if nu > 1 else tr("1 linha por perceber",
                                                  "1 line not understood"))
        self.chrome.set(tr("Tradutor de treinos", "Workout translator") + f" · {mod.name}",
                        sub, self.footer())
        self.list.set_items(items, keep_index=True)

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
        many = len(self.structs) > 1
        tex = [[e for b in w.blocks for e in b.exs] for w in self.res.workouts]
        for wi, (w, struct) in enumerate(zip(self.res.workouts, self.structs)):
            n_ex = sum(len(b["exercises"]) for b in struct["blocks"])
            out.append(Item(self.name_of(wi), header=True,
                            value=tr("{n} exercícios", "{n} exercises", n=n_ex)
                            if n_ex != 1 else tr("1 exercício", "1 exercise")))
            out.append(Item(tr("Nome do treino", "Workout name"), value=self.name_of(wi),
                            detail=tr("Enter muda o nome", "Enter changes the name"),
                            action=lambda i=wi: self.edit_name(i), data=("name", wi)))
            if many:
                out.append(Item(tr("Abrir este no construtor", "Open this one in the builder"),
                                action=lambda i=wi: self.open_builder(i), data=("open", wi)))
            flat = tex[wi] if wi < len(tex) else []
            k = 0
            for bi, b in enumerate(struct["blocks"]):
                if b["kind"] != "single" or len(b["exercises"]) > 1:
                    rest = tr("descanso {s} por volta", "rest {s} per round",
                              s=rest_text(b["rest_s"])) if b["rest_s"] else ""
                    out.append(Item(f"{sb.letter(bi)}  " + kind_text(b), value=rest,
                                    detail=b["notes"], enabled=False, data=("block", wi, bi)))
                for ei, e in enumerate(b["exercises"]):
                    te = flat[k] if k < len(flat) else None
                    k += 1
                    out.append(self._ex_item(wi, bi, ei, b, e, te))
            if not struct["blocks"]:
                out.append(Item(tr("Nenhum exercício", "No exercise"), enabled=False,
                                detail=tr("escreve séries e repetições: «Agachamento 3x10»",
                                          "write sets and reps: “Squat 3x10”")))
        if self.res.unknown:
            out.append(Item(tr("Linhas que não percebi", "Lines I didn't understand"),
                            header=True, value=tr("ficam nas instruções", "kept in the "
                                                  "instructions")
                            if self.cfg.unknown_to_notes else ""))
            for ln, text, why in self.res.unknown[:40]:
                out.append(Item(tr("Linha {n}: {t}", "Line {n}: {t}", n=ln, t=text[:80]),
                                detail=why, enabled=False, data=("unknown", ln)))
        return out

    def _ex_item(self, wi: int, bi: int, ei: int, b: dict, e: dict, te) -> Item:
        presc = short_prescription(e, b["kind"] == "circuit")
        rests = [st_.get("rest") for st_ in e["sets"] if st_.get("rest")]
        said = te.name if te is not None else ""
        if te is not None and te.new:
            detail = tr("exercício novo: cria-se ao guardar (Enter escolhe outro)",
                        "new exercise: created when saving (Enter picks another)")
        elif said and wt._key(said) != wt._key(e["name"]):
            detail = tr("«{t}» → {n} (Enter troca)", "“{t}” → {n} (Enter swaps)",
                        t=said, n=e["name"])
        else:
            detail = tr("Enter troca o exercício", "Enter swaps the exercise")
        if e.get("notes"):
            detail = e["notes"] + " · " + detail
        if rests and b["kind"] == "single":
            detail = tr("descanso {s}", "rest {s}", s=rest_text(rests[0])) + " · " + detail
        exs = self._exercises()
        cur = next((i for i, x in enumerate(exs) if x["id"] == e["exercise_id"]), 0)
        return Item(f"{sb.label(bi, ei, b)}  {e['name']}", value=presc, detail=detail,
                    tip=f"{presc} · {detail}", data=("ex", wi, bi, ei),
                    dropdown=Dropdown(lambda: [x["name"] for x in self._exercises()], cur,
                                      lambda k, t=said: self._swap(t, k),
                                      title=tr("Exercício para «{t}»", "Exercise for “{t}”",
                                               t=said or e["name"])))

    # -------------------------------------------------------------- ações

    def _refresh(self) -> None:
        self._translate()
        self.enter()

    def set_text(self, text: str) -> None:
        self.text = (text or "")[:self.cfg.max_chars * 2]
        self.names.clear()
        self._refresh()

    def edit_text(self) -> None:
        self.app.push(TranslatorText(self.app, self.text, self.cfg.max_chars, self.set_text))

    def paste(self) -> None:
        from perennia.ui.connect_screens import clipboard_text
        got = clipboard_text(self.app.window)
        if not got.strip():
            self.app.message(tr("A área de transferência está vazia.", "The clipboard is empty."))
            return
        self.set_text(got.replace("\r\n", "\n"))

    def example(self) -> None:
        self.set_text(wt.EXAMPLE_PT)

    def _pick_modality(self, k: int) -> None:
        if 0 <= k < len(self.mods):
            self.modality = self.mods[k].key
            self._refresh()

    def _swap(self, said: str, k: int) -> None:
        exs = self._exercises()
        if said and 0 <= k < len(exs):
            self.overrides[wt._key(said)] = exs[k]
            self._refresh()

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

    def _built(self) -> list[dict] | None:
        try:
            structs = wt.build(self.app.db, self.res, self.modality, self.cfg)
        except Exception as e:                       # noqa: BLE001 — a base pode falhar
            self.app.message(tr("Não consegui criar os exercícios: {e}",
                                "Could not create the exercises: {e}", e=e))
            return None
        self._ex_cache = None
        return structs

    def open_builder(self, i: int) -> None:
        if not self.res or i >= len(self.structs):
            return
        structs = self._built()
        if structs is None:
            return
        from perennia.ui.strength_builder_screens import StrengthBuilder
        b = StrengthBuilder(self.app, self.modality, None)
        b.name = self.name_of(i)
        b.struct = sb.normalize(structs[i])
        b._complexify_all()
        b.dirty = True
        b.focus = ("name",)
        self._translate()                            # os novos já existem: deixam de ser novos
        self.app.push(b)
        b.refresh()

    def save(self) -> None:
        if not self.res or not self.res.n_exercises():
            self.app.message(tr("Não há exercícios para guardar.", "There are no exercises to "
                                "save."))
            return
        try:
            ids = wt.save(self.app.db, self.res, self.modality,
                          [self.name_of(i) for i in range(len(self.structs))], True, self.cfg)
        except ValueError as e:
            self.app.message(str(e))
            return
        self._ex_cache = None
        names = [self.name_of(i) for i in range(len(ids))]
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
        return {"tradutor": {"modalidade": self.modality, "texto": self.text[:2000],
                             "exercicios": self.res.n_exercises() if self.res else 0}}


def translator_item(app, modality: str | None = None, on_done=None, top: bool = False) -> Item:
    """«Tradutor de treinos»: uma linha (ou, com `top`, o botão «+ Traduzir texto»)."""
    return Item(tr("+ Traduzir texto", "+ Translate text") if top else
                tr("Tradutor de treinos", "Workout translator"),
                top=top,
                detail=tr("texto → treino: escreve ou cola as séries e repetições",
                          "text → workout: type or paste the sets and reps"),
                action=lambda: app.push(WorkoutTranslator(app, modality or "strength",
                                                          on_done=on_done)),
                data="translator")
