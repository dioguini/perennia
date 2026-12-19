"""(Ronda 56) Pedir uma alteração ao Claude Code a partir do ecrã onde estás (F6 ou «Claude»).

`open_request(app)` tira a imagem do ecrã de agora e abre a conversa por cima: escreves o que
queres mudar, juntas imagens (arrasta-as para a janela), e «Enviar» corre o Claude Code na pasta
do projeto (ou só guarda a pasta do pedido). O que ele vai fazendo aparece na conversa; podes
continuar a conversa depois da resposta. Ver `core/claude_requests.py`.
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from perennia.core import claude_requests as cr
from perennia.core import options as opt
from perennia.core.i18n import tr
from perennia.ui.app import Screen
from perennia.ui.widgets import Dropdown, Item, fit_text, wrap_lines

TASK_KIND = "claude"
LIVE_ROWS = 6                     # as últimas coisas que o Claude Code fez, enquanto trabalha
MSG_MAX_LINES = 400               # uma resposta muito comprida: o resto fica no ficheiro


def _rel_folder(app, folder: Path) -> str:
    try:
        from perennia.core import folders
        return folders.shown(folder, app.data_dir)
    except Exception:
        return str(folder)


def store_folder(app, folder: Path) -> str:
    """A pasta como fica na base: relativa à pasta de dados (o backup leva-a para outro PC)."""
    try:
        return folder.resolve().relative_to(Path(app.data_dir).resolve()).as_posix()
    except (ValueError, OSError, TypeError):
        return str(folder)


def load_folder(app, raw: str) -> Path | None:
    """A pasta de um pedido guardado — só se estiver dentro de data/out/pedidos (uma base
    reposta de um backup não leva a Perennia a escrever noutro sítio)."""
    if not raw:
        return None
    p = Path(raw)
    p = p if p.is_absolute() else Path(app.data_dir) / p
    try:
        base = app.out_dir(cr.FOLDER_KEY).resolve()
        p.resolve().relative_to(base)
    except (ValueError, OSError):
        return None
    return p


def running_run(app) -> "cr.Run | None":
    t = app.running_task(TASK_KIND) if hasattr(app, "running_task") else None
    return getattr(t, "claude_run", None) if t is not None else None


def open_request(app) -> None:
    """F6 / «Claude»: um pedido novo sobre o ecrã de agora (a imagem é tirada já)."""
    cur = app.current
    if isinstance(cur, (ClaudeChatScreen, ClaudeHistoryScreen)):
        return
    if getattr(app, "in_session", False):
        app.message(tr("Termina a sessão de treino antes de pedir uma alteração.",
                       "Finish the workout before asking for a change."))
        return
    app.push(ClaudeChatScreen(app, source=cur))


def open_chat(app, chat_id: int) -> None:
    """Volta a uma conversa (da lista ou do indicador do topo)."""
    cur = app.current
    if isinstance(cur, ClaudeChatScreen) and cur.chat_id == chat_id:
        cur.enter()
        return
    app.push(ClaudeChatScreen(app, chat_id=chat_id))


class ClaudeChatScreen(Screen):
    """A conversa de um pedido: o pedido (com o ecrã, a imagem e os anexos), o que o Claude
    Code fez e respondeu, e a mensagem seguinte."""

    SEARCH = False
    AGENT = False

    def __init__(self, app, source=None, chat_id: int | None = None):
        super().__init__(app)
        self.list.max_columns = 1
        self.list.detail_below = False
        db = app.db
        cr.ensure(db)
        self.chat_id = chat_id
        self.draft = ""
        self.attachments: list[str] = []      # as imagens arrastadas ainda por enviar
        self.repo = cr.repo_dir(db)
        self._created_folder = False
        if chat_id is not None:
            c = cr.chat(db, chat_id) or {}
            self.folder = load_folder(app, c.get("folder") or "")
            self.info = {"classe": c.get("screen", ""), "titulo": c.get("screen_title", "")}
            self.dest = c.get("dest") or cr.destination(db)
            self.mode = c.get("mode") or opt.get(db, "claude_req_mode")
            self.strava = False
            self.shot_ok = False
            self.with_shot = False
            self.with_context = False
            self.context: dict = {}
            self._focus_draft = True
            return
        self.strava = cr.shows_strava(source)
        self.info = cr.screen_info(source, app, self.repo)
        if self.strava:
            self.info["strava"] = True
        self.context = {} if self.strava else cr.screen_context(source)
        self.dest = cr.destination(db)
        self.mode = opt.get(db, "claude_req_mode")
        base = app.out_dir(cr.FOLDER_KEY)
        self.folder = cr.new_folder(base, self.info.get("classe") or "ecra")
        self._created_folder = True
        self.shot_ok = False
        if not self.strava:
            cap = getattr(app, "capture_screen", None)
            self.shot_ok = bool(cap(self.folder / "ecra.png")) if callable(cap) else False
        self.with_shot = self.shot_ok and bool(opt.get(db, "claude_req_screenshot"))
        self.with_context = bool(self.context) and bool(opt.get(db, "claude_req_context"))
        self._auto_edit = True

    # ------------------------------------------------------------ estado

    @property
    def run(self) -> "cr.Run | None":
        r = running_run(self.app)
        if r is not None and getattr(r, "chat_id", None) == self.chat_id \
                and self.chat_id is not None:
            return r
        return None

    def busy(self) -> bool:
        return running_run(self.app) is not None

    def leave(self) -> None:
        # saiu sem enviar nada: a pasta (com a imagem) não fica
        if self in self.app.stack or self.chat_id is not None or not self._created_folder:
            return
        base = self.app.out_dir(cr.FOLDER_KEY).resolve()
        try:
            if self.folder is not None and self.folder.resolve().parent == base:
                shutil.rmtree(self.folder, ignore_errors=True)
        except OSError:
            pass

    # ------------------------------------------------------------ linhas

    def _wrap(self, text: str, indent: int = 1) -> list[Item]:
        room = max(200, self.list.width - 60 - indent * 22)
        out: list[Item] = []
        for para in str(text or "").splitlines():
            if not para.strip():
                continue
            for ln in wrap_lines(para, room, 14, max_lines=40):
                out.append(Item(ln, enabled=False, indent=indent))
                if len(out) >= MSG_MAX_LINES:
                    out.append(Item(tr("… (o resto está na pasta do pedido)",
                                       "… (the rest is in the request folder)"),
                                    enabled=False, indent=indent))
                    return out
        return out

    def _who(self, role: str) -> str:
        return {"user": tr("Tu", "You"), "assistant": "Claude Code",
                "steps": tr("O que fez", "What it did"),
                "note": tr("Nota", "Note")}.get(role, role)

    def _shot_row(self) -> Item:
        if self.strava:
            det = tr("não vai: este ecrã mostra dados do Strava",
                     "not sent: this screen shows Strava data")
        elif not self.shot_ok:
            det = tr("não foi possível tirar a imagem", "the image could not be taken")
        else:
            det = "ecra.png · " + str(self.info.get("janela", ""))
        on = self.with_shot
        return Item(tr("Imagem do ecrã", "Screen image"),
                    value=tr("juntar", "attach") if on else tr("não juntar", "don't attach"),
                    detail=det, enabled=self.shot_ok and not self.strava,
                    dropdown=Dropdown([tr("Juntar", "Attach"), tr("Não juntar", "Don't attach")],
                                      0 if on else 1, self._pick_shot,
                                      title=tr("Imagem do ecrã", "Screen image")),
                    data="shot")

    def _context_row(self) -> Item:
        n = len(self.context.get("linhas", []) or [])
        det = (tr("não vai: este ecrã mostra dados do Strava",
                  "not sent: this screen shows Strava data") if self.strava else
               tr("{n} linhas do ecrã (contexto.json)", "{n} screen rows (contexto.json)", n=n))
        return Item(tr("Texto do ecrã", "Screen text"),
                    value=tr("juntar", "attach") if self.with_context else
                    tr("não juntar", "don't attach"), detail=det,
                    enabled=bool(self.context) and not self.strava,
                    dropdown=Dropdown([tr("Juntar", "Attach"), tr("Não juntar", "Don't attach")],
                                      0 if self.with_context else 1, self._pick_context,
                                      title=tr("Texto do ecrã", "Screen text")),
                    data="context")

    def _dest_rows(self) -> list[Item]:
        db = self.app.db
        why = cr.why_not_cli(db)
        dests = [("claude_code", tr("Claude Code (aqui)", "Claude Code (here)")),
                 ("folder", tr("Só guardar a pasta", "Only save the folder"))]
        cur = 0 if self.dest == "claude_code" else 1
        rows = [Item(tr("Destino", "Destination"), value=dests[cur][1],
                     detail=(why if why and self.dest == "folder" else
                             tr("na pasta {p}", "in folder {p}", p=str(self.repo))
                             if self.dest == "claude_code" else
                             tr("depois abres o Claude Code no projeto",
                                "then open Claude Code in the project")),
                     dropdown=Dropdown([d[1] for d in dests], cur, self._pick_dest,
                                       title=tr("Destino", "Destination")), data="dest")]
        if self.dest == "claude_code":
            modes = [("edit", tr("Alterar o código", "Change the code")),
                     ("plan", tr("Só propor (sem alterar)", "Only propose (no changes)"))]
            mi = 0 if self.mode == "edit" else 1
            rows.append(Item(tr("O que pode fazer", "What it may do"), value=modes[mi][1],
                             detail=tr("lê e escreve ficheiros do projeto; nenhum comando",
                                       "reads and writes project files; no commands")
                             if self.mode == "edit" else
                             tr("só lê e diz o que faria", "only reads and says what it "
                                "would do"),
                             dropdown=Dropdown([m[1] for m in modes], mi, self._pick_mode,
                                               title=tr("O que pode fazer", "What it may do")),
                             data="mode"))
        return rows

    def _first(self) -> bool:
        return self.chat_id is None or not cr.messages(self.app.db, self.chat_id)

    def enter(self) -> None:
        a = self.app
        db = a.db
        first = self._first()
        rows: list[Item] = [Item(tr("O pedido", "The request"), header=True)]
        title = self.info.get("titulo") or self.info.get("classe") or "—"
        where = " · ".join(x for x in (self.info.get("classe", ""),
                                        self.info.get("ficheiro", "")) if x)
        rows.append(Item(tr("Ecrã", "Screen"), value=fit_text(title, 360, 13), detail=where,
                         enabled=False, data="screen"))
        if first:
            rows.append(self._shot_row())
            rows.append(self._context_row())
            rows += self._dest_rows()
            rows.append(Item(tr("Regras do projeto", "Project rules"),
                             value=tr("{n} linhas", "{n} lines",
                                      n=len([x for x in cr.rules(db).splitlines() if x.strip()])),
                             detail=tr("vão com cada pedido · Enter para mudar",
                                       "go with every request · Enter to change"),
                             action=self._edit_rules, data="rules"))
        elif self.folder is not None:
            rows.append(Item(tr("Pasta", "Folder"), value=fit_text(
                _rel_folder(a, self.folder), 420, 13), enabled=False, data="folder"))
        if self.chat_id is not None:
            msgs = cr.messages(db, self.chat_id)
            if msgs:
                rows.append(Item(tr("Conversa", "Conversation"), header=True))
            for m in msgs:
                files = [f for f in m.get("files") or [] if f]
                rows.append(Item(self._who(m["role"]), value=m["at"][11:16],
                                 detail=(", ".join(files) if files else ""), enabled=False,
                                 data=("msg", m["id"])))
                rows += self._wrap(m["text"])
        run = self.run
        if run is not None:
            started = getattr(run, "started", time.monotonic())
            rows.append(Item(tr("A trabalhar…", "Working…"), header=True))
            rows.append(Item(tr("Claude Code", "Claude Code"),
                             value=cr.wait_text(started), detail=tr(
                                 "podes mudar de ecrã: o resultado aparece aqui e no topo",
                                 "you can change screens: the result shows here and on top"),
                             enabled=False, data="running"))
            for ev in [e for e in list(run.events) if e["kind"] in ("text", "tool")][-LIVE_ROWS:]:
                txt = ev["text"].splitlines()[0] if ev["text"] else ""
                rows.append(Item(fit_text(("· " if ev["kind"] == "tool" else "") + txt,
                                          self.list.width - 80, 14), enabled=False, indent=1))
        rows.append(Item(tr("A tua mensagem", "Your message") if not first else
                         tr("O que queres mudar", "What you want to change"), header=True))
        rows.append(Item(tr("Escrever", "Write"),
                         value=fit_text(self.draft.replace("\n", " "), 420, 13) if self.draft
                         else tr("(vazio)", "(empty)"),
                         detail=tr("Enter: escrever · neste ecrã, quero…",
                                   "Enter: write · on this screen, I want…"),
                         action=self._edit, data="draft"))
        lim = int(opt.get(db, "claude_req_max_images"))
        rows.append(Item(tr("Imagens anexadas", "Attached images"),
                         value=f"{len(self.attachments)}/{lim}",
                         detail=", ".join(self.attachments) if self.attachments else
                         tr("arrasta imagens para a janela (.png .jpg .gif .webp)",
                            "drag images into the window (.png .jpg .gif .webp)"),
                         action=self._remove_attachment if self.attachments else None,
                         enabled=bool(self.attachments), data="attach"))
        rows.append(Item(tr("Pedidos anteriores", "Earlier requests"), button=True,
                         action=lambda: a.push(ClaudeHistoryScreen(a)), data="history"))
        if run is not None:
            rows.append(Item(tr("Parar", "Stop"), button=True, action=self._stop, data="stop"))
        busy = self.busy()
        rows.append(Item(tr("Enviar", "Send"), button=True, primary=True, action=self._send,
                         enabled=bool(self.draft.strip()) and not busy, data="send"))
        sub = (tr("{d} · {m}", "{d} · {m}",
                  d=tr("Claude Code (aqui)", "Claude Code (here)") if self.dest == "claude_code"
                  else tr("só a pasta do pedido", "only the request folder"),
                  m=tr("altera o código", "changes the code") if self.mode == "edit"
                  else tr("só propõe", "only proposes")))
        self.chrome.set(tr("Pedir uma alteração", "Ask for a change"), sub,
                        tr("Enter escrever · arrasta imagens · Esc voltar",
                           "Enter write · drag images · Esc back"))
        self.list.set_items(rows, keep_index=True)
        sel = self.list.selected
        if sel is not None and not sel.enabled and not sel.button:
            self._focus_draft = True        # nunca fica numa linha da conversa
        if getattr(self, "_focus_draft", False):
            self._focus_draft = False
            self.focus("draft")
        if getattr(self, "_auto_edit", False):
            self._auto_edit = False
            self._edit()

    def focus(self, data) -> None:
        for i, it in enumerate(self.list.items):
            if it.data == data and it.enabled:
                self.list.index = i
                self.list._sync()
                return

    # ------------------------------------------------------------ ações

    def _pick_shot(self, k: int) -> None:
        self.with_shot = k == 0 and self.shot_ok and not self.strava

    def _pick_context(self, k: int) -> None:
        self.with_context = k == 0 and bool(self.context) and not self.strava

    def _pick_dest(self, k: int) -> None:
        if k == 0:
            why = cr.why_not_cli(self.app.db)
            if why:
                self.app.message(why)
                self.dest = "folder"
                return
            self.dest = "claude_code"
        else:
            self.dest = "folder"

    def _pick_mode(self, k: int) -> None:
        self.mode = "edit" if k == 0 else "plan"

    def _edit(self) -> None:
        from perennia.ui.health_screens import TextEditScreen

        def save(text: str) -> None:
            self.draft = (text or "").strip()
            self.enter()
            self.focus("send" if self.draft else "draft")
        self.app.push(TextEditScreen(
            self.app, tr("O que queres mudar neste ecrã?", "What do you want to change here?"),
            tr("Ex.: neste ecrã quero o botão X à esquerda e uma coluna Y",
               "E.g. on this screen I want button X on the left and a Y column"),
            self.draft, save))

    def _edit_rules(self) -> None:
        from perennia.ui.health_screens import TextEditScreen

        def save(text: str) -> None:
            cr.set_rules(self.app.db, text if (text or "").strip() else None)
            self.enter()
        self.app.push(TextEditScreen(
            self.app, tr("Regras do projeto", "Project rules"),
            tr("Vão no fim de cada pedido novo · vazio volta às de origem",
               "Added at the end of each new request · empty restores the defaults"),
            cr.rules(self.app.db), save))

    def _remove_attachment(self) -> None:
        from perennia.ui.pickers import ChoicePopup

        def pick(k: int) -> None:
            if 0 <= k < len(self.attachments):
                name = self.attachments.pop(k)
                try:
                    (self.folder / name).unlink()
                except OSError:
                    pass
        self.app.push(ChoicePopup(self.app, tr("Tirar uma imagem", "Remove an image"),
                                  list(self.attachments), -1, pick))

    def on_files_dropped(self, paths: list) -> bool:
        """As imagens arrastadas para a janela juntam-se ao pedido."""
        imgs = [p for p in paths if cr.is_image(p)]
        if not imgs:
            return False
        db = self.app.db
        if self.folder is None:
            self.folder = cr.new_folder(self.app.out_dir(cr.FOLDER_KEY), "anexos")
            self._created_folder = self.chat_id is None
        added, refused = cr.add_attachments(self.folder, imgs, self.attachments,
                                            int(opt.get(db, "claude_req_max_images")),
                                            float(opt.get(db, "claude_req_max_image_mb")))
        self.attachments += added
        if refused:
            self.app.message(tr("Não entraram: {f} (só imagens, até {n} e {mb} MB cada)",
                                "Not added: {f} (images only, up to {n}, {mb} MB each)",
                                f=", ".join(refused),
                                n=int(opt.get(db, "claude_req_max_images")),
                                mb=f"{float(opt.get(db, 'claude_req_max_image_mb')):g}"))
        elif added:
            self.app.message(tr("Imagem junta ao pedido: {f}", "Image added to the request: {f}",
                                f=", ".join(added)))
        if self.app.current is self:
            self.enter()
        return True

    def _stop(self) -> None:
        t = self.app.running_task(TASK_KIND)
        if t is not None:
            t.cancel()
            self.app.message(tr("A parar o Claude Code…", "Stopping Claude Code…"))
        self.enter()

    def _send(self) -> None:
        a = self.app
        db = a.db
        text = self.draft.strip()
        if not text:
            self._edit()
            return
        if self.busy():
            a.message(tr("O Claude Code ainda está a trabalhar noutro pedido.",
                         "Claude Code is still working on another request."))
            return
        first = self._first()
        if self.dest == "claude_code" and cr.why_not_cli(db):
            a.message(cr.why_not_cli(db))
            self.dest = "folder"
        if self.folder is None:
            self.folder = cr.new_folder(a.out_dir(cr.FOLDER_KEY), text)
        images = (["ecra.png"] if first and self.with_shot else []) + list(self.attachments)
        if first and not self.with_shot:
            try:
                (self.folder / "ecra.png").unlink()
            except OSError:
                pass
        if self.chat_id is None:
            self.chat_id = cr.new_chat(db, self.info, store_folder(a, self.folder), self.dest,
                                       self.mode)
        else:
            cr.update_chat(db, self.chat_id, dest=self.dest, mode=self.mode)
        md = cr.write_request(self.folder, text, self.info,
                              self.context if (first and self.with_context) else None,
                              images, cr.rules(db), self.repo, followup=not first)
        cr.add_message(db, self.chat_id, "user", text, images)
        self.draft = ""
        self.attachments = []
        if self.dest != "claude_code":
            cr.update_chat(db, self.chat_id, status="saved")
            rel = _rel_folder(a, md)
            cr.add_message(db, self.chat_id, "note", tr(
                "Pedido guardado em {p}. Abre o Claude Code na pasta do projeto e diz: «lê {p} "
                "e faz o pedido».", "Request saved in {p}. Open Claude Code in the project "
                "folder and say: “read {p} and do the request”.", p=rel))
            a.message(tr("Pedido guardado: {p}", "Request saved: {p}", p=rel))
            self.enter()
            return
        self._start(md, first)
        self.enter()

    def _start(self, md: Path, first: bool) -> None:
        a = self.app
        db = a.db
        c = cr.chat(db, self.chat_id) or {}
        sid = c.get("session_id") or None
        extra = []
        if self.repo is not None:
            try:
                self.folder.resolve().relative_to(self.repo.resolve())
            except ValueError:
                extra.append(self.folder)
        try:
            argv = cr.command(db, cr.find_cli(db), self.mode, None if first else sid, extra)
        except ValueError:
            argv = cr.command(db, cr.find_cli(db), self.mode, None, extra)
        run = cr.Run(argv, cr.prompt_for(md, self.repo), self.repo,
                     timeout_s=60.0 * float(opt.get(db, "claude_req_timeout_min")))
        run.chat_id = self.chat_id
        run.started = time.monotonic()
        cr.update_chat(db, self.chat_id, status="running")
        chat_id = self.chat_id
        task = a.start_task(TASK_KIND, tr("Pedido ao Claude Code", "Claude Code request"), run,
                            finish=lambda app, t: finish_run(app, t, chat_id, run),
                            short="Claude", open_fn=lambda app: open_chat(app, chat_id),
                            cancel_fn=run.cancel)
        if task is not None:
            task.claude_run = run

    def update(self, dt: float) -> None:
        run = self.run
        if run is None:
            if getattr(self, "_was_running", False):
                self._was_running = False
                self.enter()
            return
        self._was_running = True
        n = len(run.events)
        self._tick = getattr(self, "_tick", 0.0) + dt
        if n != getattr(self, "_seen", -1) or self._tick >= 1.0:
            self._seen = n
            self._tick = 0.0
            self.enter()


def finish_run(app, task, chat_id: int, run: "cr.Run") -> None:
    """Na thread da janela, quando o `claude` acaba: guarda a resposta na conversa."""
    db = app.db
    steps = [e["text"] for e in run.events if e["kind"] == "tool"]
    if steps:
        keep = steps[-60:]
        more = len(steps) - len(keep)
        cr.add_message(db, chat_id, "steps", "\n".join(
            ([tr("… e mais {n} antes", "… and {n} more before", n=more)] if more else []) + keep))
    if run.session_id:
        cr.update_chat(db, chat_id, session_id=run.session_id)
    if run.cost_usd:
        cr.add_cost(db, chat_id, run.cost_usd)
    ok = bool(run.result) and not run.is_error and not run.error
    if run.result:
        cr.add_message(db, chat_id, "assistant", run.result)
    if run.error or run.is_error:
        cr.add_message(db, chat_id, "note", run.error or tr("o Claude Code deu erro",
                                                            "Claude Code reported an error"))
    if run.edited:
        cr.add_message(db, chat_id, "note", tr(
            "Ficheiros alterados: {f}. Reabre a Perennia para veres as alterações.",
            "Files changed: {f}. Reopen Perennia to see the changes.",
            f=", ".join(Path(f).name for f in run.edited)))
    cr.update_chat(db, chat_id, status="done" if ok else ("stopped" if run.cancelled
                                                            else "failed"))
    task.ok = ok
    task.summary = (tr("respondeu", "replied") if ok else (run.error or "erro"))
    cur = app.current
    if isinstance(cur, ClaudeChatScreen) and cur.chat_id == chat_id:
        cur.enter()
        cur.focus("draft")
    elif ok:
        app.message(tr("O Claude Code respondeu ao teu pedido (F6 → Pedidos anteriores)",
                       "Claude Code answered your request (F6 → Earlier requests)"))
    else:
        app.message(tr("Pedido ao Claude Code: {e}", "Claude Code request: {e}",
                       e=task.summary))


class ClaudeHistoryScreen(Screen):
    """Os pedidos anteriores: abrir (e continuar a conversa) ou apagar."""

    SEARCH = False
    AGENT = False

    def __init__(self, app):
        super().__init__(app)
        self.list.max_columns = 1

    STATUS = {"draft": ("rascunho", "draft"), "saved": ("pasta guardada", "folder saved"),
              "running": ("a trabalhar", "working"), "done": ("respondido", "answered"),
              "failed": ("falhou", "failed"), "stopped": ("parado", "stopped")}

    def enter(self) -> None:
        a = self.app
        lim = int(opt.get(a.db, "claude_req_history"))
        rows: list[Item] = []
        items = cr.chats(a.db, lim)
        if not items:
            rows.append(Item(tr("Ainda não há pedidos: carrega em F6 num ecrã",
                                "No requests yet: press F6 on a screen"), enabled=False))
        for c in items:
            st = tr(*self.STATUS.get(c["status"], (c["status"], c["status"])))
            cost = f" · US$ {c['cost_usd']:.2f}" if c.get("cost_usd") else ""
            rows.append(Item(fit_text((c.get("first_text") or "—").replace("\n", " "),
                                      self.list.width * 0.55, 14),
                             value=f"{c['updated_at'][:16].replace('T', ' ')}",
                             detail=f"{c.get('screen_title') or c.get('screen')} · {st}{cost}",
                             action=lambda cid=c["id"]: self._ask(cid), data=("chat", c["id"])))
        self.chrome.set(tr("Pedidos ao Claude Code", "Claude Code requests"),
                        tr("{n} conversas · as pastas ficam em data/out/pedidos",
                           "{n} conversations · folders stay in data/out/pedidos", n=len(items)),
                        tr("Enter abrir ou apagar · Esc voltar", "Enter open or delete · Esc back"))
        self.list.set_items(rows, keep_index=True)

    def _ask(self, cid: int) -> None:
        from perennia.ui.pickers import ChoicePopup
        a = self.app

        def pick(k: int) -> None:
            if k == 0:
                open_chat(a, cid)
            elif k == 1:
                r = running_run(a)
                if r is not None and getattr(r, "chat_id", None) == cid:
                    a.message(tr("Este pedido ainda está a correr.", "This request is still "
                                 "running."))
                    return
                cr.delete_chat(a.db, cid)
                self.enter()
        a.push(ChoicePopup(a, tr("Pedido", "Request"),
                           [tr("Abrir a conversa", "Open the conversation"),
                            tr("Apagar da lista (a pasta fica)", "Delete from the list "
                               "(the folder stays)")], 0, pick))
