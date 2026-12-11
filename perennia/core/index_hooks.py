"""(Ronda 50) Quando recalcular o índice de longevidade.

* depois de cada atividade (fim de uma sessão, um resultado de teste) → `activity_done(db)`;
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


def once_at_end(fn):
    """O primeiro argumento da função é a base de dados."""
    @functools.wraps(fn)
    def wrapper(db, *args, **kwargs):
        from . import longevity as lg
        with lg.batch(db, always=False):
            return fn(db, *args, **kwargs)
    return wrapper
