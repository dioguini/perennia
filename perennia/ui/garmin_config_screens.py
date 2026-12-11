"""(Ronda 50) Editar a configuração do GarminDB (`GarminConnectConfig.json`) na Perennia.

Uma linha por campo, com a descrição do que faz por baixo: números (←/→ ou escrever), sim/não
e o domínio (lista pendente), datas (calendário). **Guardar** grava (com uma cópia `.bak`
antes). A palavra-passe nunca aparece nem se grava aqui; a pasta das bases é sempre a da
Perennia. Os campos estão em `perennia.core.garmin_config`."""
from __future__ import annotations

import copy
import json

from perennia.core import garmin_config as gcf
from perennia.core.i18n import tr
from perennia.ui.app import SnapshotUnsaved
from perennia.ui.sport_screens import EditScreen
from perennia.ui.widgets import Item


class GarminConfigScreen(SnapshotUnsaved, EditScreen):
    DATE_FIELDS = tuple(f.key for f in gcf.FIELDS if f.kind == "date")

    def __init__(self, app):
        super().__init__(app)
        self.cfg, self.exists = gcf.load(db=app.db)
        self._orig = copy.deepcopy(self.cfg)
        self.mark_saved()

    def snapshot_state(self):
        return json.dumps(self.cfg, sort_keys=True)

    def _f(self, key_: str) -> gcf.Field | None:
        return gcf.BY_KEY.get(key_)

    def enter(self) -> None:
        rows: list[Item] = []
        group = None
        heads = {"data": tr("— Que dados e de quando —", "— Which data and from when —"),
                 "enabled_stats": tr("— Dados ligados —", "— Enabled data —"),
                 "settings": tr("— Outros —", "— Other —")}
        for f in gcf.FIELDS:
            g = f.path[0]
            if g != group and g in heads:
                rows.append(Item(heads[g], enabled=False))
            group = g if g in heads else group
            prefix = {"int": "num:", "text": "text:"}.get(f.kind, "cyc:")
            value = gcf.value_text(self.cfg, f)
            if f.kind == "text":
                value += "▏"
            # a descrição inteira também aparece com o rato por cima (a linha corta-a com «…»)
            rows.append(Item(f.label(), value=value, detail=f.help(), data=prefix + f.key,
                             tip=f.help()))
        rows.append(Item(tr("Guardar", "Save"), button=True, primary=True, action=self.on_save))
        from perennia.core import garmin_sync as gs
        where = str(gs.config_path(self.app.db))
        self.chrome.set(tr("Configuração do GarminDB", "GarminDB config"),
                        (tr("GarminConnectConfig.json · ", "GarminConnectConfig.json · ")
                         + (tr("criada ao guardar", "created on save") if not self.exists
                            else tr("cópia .bak ao guardar", ".bak copy on save"))),
                        tr("←/→ mudar · Enter lista/calendário · escreve números · Esc voltar",
                           "←/→ change · Enter list/calendar · type numbers · Esc back"))
        self.where = where
        self.list.set_items(rows, keep_index=True)

    # ---- números

    def num_adjust(self, field: str, steps: int, big: bool) -> None:
        f = self._f(field)
        if f is None:
            return
        cur = gcf.get(self.cfg, f) or f.lo
        gcf.put(self.cfg, f, float(cur) + steps * f.step * (10 if big else 1))

    def num_set(self, field: str, value: float | None) -> None:
        f = self._f(field)
        if f is not None and value is not None:
            gcf.put(self.cfg, f, value)

    # ---- sim/não, domínio, datas

    def cycle(self, field: str, step: int) -> None:
        f = self._f(field)
        if f is None:
            return
        cur = gcf.get(self.cfg, f)
        if f.kind == "bool":
            gcf.put(self.cfg, f, not cur)
        elif f.kind == "choice":
            i = f.choices.index(cur) if cur in f.choices else 0
            gcf.put(self.cfg, f, f.choices[(i + step) % len(f.choices)])
        elif f.kind == "date":
            from datetime import date, timedelta
            base = date.fromisoformat(cur) if cur else date.today()
            gcf.put(self.cfg, f, (base + timedelta(days=step)).isoformat())

    def choice_options(self, field: str):
        f = self._f(field)
        if f is None:
            return None
        if f.kind == "bool":
            return [tr("sim", "yes"), tr("não", "no")], 0 if gcf.get(self.cfg, f) else 1
        if f.kind == "choice":
            cur = gcf.get(self.cfg, f)
            return list(f.choices), f.choices.index(cur) if cur in f.choices else 0
        return None

    def choice_pick(self, field: str, idx: int) -> None:
        f = self._f(field)
        if f is None:
            return
        if f.kind == "bool":
            gcf.put(self.cfg, f, idx == 0)
        elif f.kind == "choice":
            gcf.put(self.cfg, f, f.choices[idx])

    def date_get(self, field: str) -> str | None:
        f = self._f(field)
        return gcf.get(self.cfg, f) if f is not None else None

    def date_set(self, field: str, iso: str) -> None:
        f = self._f(field)
        if f is not None:
            gcf.put(self.cfg, f, iso)
        self.refresh()

    # ---- texto

    def text_input(self, field: str, text: str) -> None:
        f = self._f(field)
        if f is not None:
            gcf.put(self.cfg, f, (gcf.get(self.cfg, f) or "") + text)
            self.refresh()

    def text_backspace(self, field: str) -> None:
        f = self._f(field)
        if f is not None:
            gcf.put(self.cfg, f, str(gcf.get(self.cfg, f) or "")[:-1])
            self.refresh()

    # ---- gravar

    def on_save(self) -> None:
        try:
            backup = gcf.save(self.cfg, db=self.app.db)
        except OSError as e:
            self.app.message(tr("Não consegui gravar: {e}", "Couldn't save: {e}", e=str(e)))
            return
        self.exists = True
        self.mark_saved()
        self.app.message(tr("Configuração do GarminDB gravada", "GarminDB config saved")
                         + (tr(" (cópia em {b})", " (copy at {b})", b=backup.name)
                            if backup else ""))
        self.enter()
