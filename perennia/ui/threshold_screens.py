"""(Ronda 55) Sugestões de limiares: o ecrã (aceitar, ignorar, o histórico) e o aviso.

O aviso aparece ao voltar ao ecrã inicial ou ao menu de um desporto quando há valores novos
que ainda não foram avisados (ver `core/thresholds.py`). Nada muda sem o «Aceitar».
"""
from __future__ import annotations

from perennia.core import thresholds as th
from perennia.core.i18n import tr
from perennia.ui.app import ConfirmScreen, Screen
from perennia.ui.widgets import Item, fit_text


def maybe_notify(app) -> bool:
    """Se há sugestões novas, abre o aviso (uma vez por sugestão). Devolve se abriu."""
    db = app.db
    try:
        items = th.to_notify(db, checked_this_run=getattr(app, "_thr_checked", False))
    except Exception:                  # as sugestões nunca estragam o menu
        return False
    app._thr_checked = True
    if not items:
        return False
    th.mark_notified(db, items)

    def later() -> None:
        app.pop()

    def see() -> None:
        app.pop()
        app.push(ThresholdScreen(app))

    title = tr("Valores novos para os limiares", "New threshold values")
    sub = tr("Dos testes e das atividades recentes · nada muda sem aceitares",
             "From tests and recent activities · nothing changes until you accept")
    app.push(ThresholdNotice(app, title, sub, [(tr("Mais tarde", "Later"), later),
                                               (tr("Ver e alterar", "See and change"), see)],
                             default=1, buttons=True, cancel=later, items=items))
    return True


class ThresholdNotice(ConfirmScreen):
    """O aviso: uma linha por valor («FTP (ciclismo): 250 W → 262 W») e os botões."""

    W, H = 720, 360
    ROWS = 5                       # mais do que isto: «e mais N» (o resto vê-se no ecrã)

    def __init__(self, app, title, sub, options, *, items: list[dict], **kw):
        self.items = items
        super().__init__(app, title, sub, options, **kw)

    def enter(self) -> None:
        super().enter()
        w = self.W - 64
        rows = [Item(fit_text(th.line(s), w, 14), enabled=False) for s in self.items[:self.ROWS]]
        if len(self.items) > self.ROWS:
            rows.append(Item(tr("e mais {n}", "and {n} more", n=len(self.items) - self.ROWS),
                             enabled=False))
        buttons = list(self.list.items)
        self.list.set_items(rows + buttons)
        self.list.index = len(rows) + self.default
        self.list._sync()


class ThresholdScreen(Screen):
    """As sugestões (Enter: aceitar ou ignorar), os valores de agora e o histórico."""

    SEARCH = False

    def __init__(self, app):
        super().__init__(app)
        self.list.max_columns = 1

    def agent_data(self) -> dict:
        return th.summary(self.app.db)

    def enter(self) -> None:
        db = self.app.db
        if db.get(th.DIRTY_SETTING, False) or db.get(th.CAND_SETTING) is None:
            th.refresh(db)
        sugg = th.suggestions(db)
        rows: list[Item] = [Item(tr("Sugestões", "Suggestions"), header=True)]
        if not sugg:
            rows.append(Item(tr("Nada a mudar: os valores estão de acordo com os testes e as "
                                "atividades", "Nothing to change: values match your tests and "
                                "activities"), enabled=False))
        for s in sugg:
            src = "" if s["source"] == "test" else tr("atividades: ", "activities: ")
            rows.append(Item(th.name(s["key"]),
                             value=f"{th.fmt(s['key'], s['current'])} → "
                                   f"{th.fmt(s['key'], s['value'])}",
                             detail=src + th.basis(s),
                             action=lambda s=s: self._ask(s), data=("sug", s["id"])))
        rows.append(Item(tr("Valores de agora", "Current values"), header=True))
        for m in th.METRICS:
            rows.append(Item(th.name(m.key), value=th.fmt(m.key, th.current(db, m.key)),
                             enabled=False))
        hist = th.history(db, 12)
        if hist:
            rows.append(Item(tr("Alterações aceites", "Accepted changes"), header=True))
            for h in hist:
                rows.append(Item(f"{h['changed_at'][:10]} · {th.name(h['key'])}",
                                 value=f"{th.fmt(h['key'], h['old_value'])} → "
                                       f"{th.fmt(h['key'], h['new_value'])}",
                                 detail=f"{h['source']}: {h['basis'] or ''}", enabled=False))
        rows.append(Item(tr("Recalcular", "Recalculate"), button=True,
                         action=self._recalc, data="recalc"))
        if sugg:
            rows.append(Item(tr("Aceitar todas", "Accept all"), button=True, primary=True,
                             action=self._accept_all, data="all"))
        self.chrome.set(tr("Sugestões de limiares", "Threshold suggestions"),
                        tr("Dos testes de aptidão e das atividades do último mês · nada muda "
                           "sem aceitares", "From fitness tests and last month's activities · "
                           "nothing changes until you accept"),
                        tr("↑↓ escolher · Enter aceitar/ignorar · Esc voltar",
                           "↑↓ pick · Enter accept/ignore · Esc back"))
        self.list.set_items(rows, keep_index=True)

    def _ask(self, s: dict) -> None:
        from perennia.ui.pickers import ChoicePopup
        opts = [tr("Aceitar: {v}", "Accept: {v}", v=th.fmt(s["key"], s["value"])),
                tr("Ignorar esta sugestão", "Ignore this suggestion")]

        def pick(k: int) -> None:
            if k == 0:
                th.accept(self.app.db, s)
                self.app.message(tr("{n}: {v}", "{n}: {v}", n=th.name(s["key"]),
                                    v=th.fmt(s["key"], s["value"])))
            else:
                th.dismiss(self.app.db, s)
            self.enter()
        self.app.push(ChoicePopup(self.app, th.name(s["key"]), opts, -1, pick,
                                  sub=f"{th.fmt(s['key'], s['current'])} → {th.fmt(s['key'], s['value'])}"))

    def _accept_all(self) -> None:
        sugg = th.suggestions(self.app.db)
        for s in sugg:
            th.accept(self.app.db, s)
        self.app.message(tr("{n} valores mudados", "{n} values changed", n=len(sugg)))
        self.enter()

    def _recalc(self) -> None:
        th.refresh(self.app.db)
        self.enter()
