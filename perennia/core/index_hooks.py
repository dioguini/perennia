"""(Ronda 50) Quando recalcular o índice de longevidade.

* depois de cada atividade (fim de uma sessão, um resultado de teste) → `activity_done(db)`;
* (ronda 57) e também a exportação para o cofre do Obsidian (o período recente);
* numa importação (GarminDB, TrainingPeaks, histórico, upload…) só uma vez, no fim: a função
  que importa leva `@once_at_end` (ou `with longevity.batch(db)`) e o que estiver no meio só
  marca que falta recalcular.

Sem importações no topo: os módulos do núcleo usam isto sem ciclos."""
from __future__ import annotations

import functools


def activity_done(db) -> None:
    try:
        from . import longevity as lg
        lg.activity_done(db)
    except Exception:            # o índice nunca impede gravar uma sessão
        pass
    thresholds_dirty(db)
    vault_export(db)


def vault_export(db) -> None:
    """(Ronda 57) O cofre do Obsidian recebe o período recente (se estiver ligado)."""
    try:
        from . import vault
        vault.after_activity(db)
    except Exception:
        pass


def thresholds_dirty(db) -> None:
    """(Ronda 55) Há atividades ou testes novos: as sugestões de limiares refazem-se."""
    try:
        from . import thresholds
        thresholds.mark_dirty(db)
    except Exception:
        pass


def once_at_end(fn):
    """O primeiro argumento da função é a base de dados."""
    @functools.wraps(fn)
    def wrapper(db, *args, **kwargs):
        from . import longevity as lg
        try:
            with lg.batch(db, always=False):
                return fn(db, *args, **kwargs)
        finally:
            thresholds_dirty(db)         # (ronda 55) uma importação traz atividades
            vault_export(db)             # (ronda 57) e o cofre também
    return wrapper
