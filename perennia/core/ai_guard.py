"""O guarda da IA: o que vem do Strava (e o que se calcula a partir disso) não segue para a IA.

Há duas origens do Strava na Perennia, com regras diferentes:

* **A API do Strava** — os segmentos (na rota e na biblioteca), os PR, o KOM, os teus esforços
  nesses segmentos e tudo o que se calcula a partir deles (o painel do segmento ao vivo, os
  jogos Segment Pace/KOM num segmento do Strava e as suas classificações). O acordo da API não
  deixa usar estes dados em IA: ficam **sempre** de fora, sem opção.
* **O ficheiro de exportação** («Transferir os teus dados» no site do Strava, importado como
  histórico): são os teus dados e não vêm da API, mas por prudência também ficam fora da IA,
  a menos que ligues a opção `agent_strava_export`. Quando estão fora, ficam fora também os
  valores que se calculam com eles (o índice de longevidade, as sugestões de limiares, o
  calendário, os totais…).

Como se faz: o que segue para a IA (F1/F2, o Treinador e o Assistente de saúde, os pedidos ao
Claude) é montado dentro de `scope(db)`. Dentro desse âmbito, as leituras das atividades
importadas (`keep_synced`) saltam as do ficheiro do Strava, e o ecrã volta a montar-se antes
de se ler (`refresh_for_ai`), para que os totais calculados já não as contem. Fora do âmbito
— no ecrã, nos backups, nas exportações — nada muda.
"""
from __future__ import annotations

import contextvars
import re
from contextlib import contextmanager
from typing import Any, Iterator

#: a origem das atividades importadas do ficheiro de exportação do Strava
STRAVA_SOURCE = "strava"
#: o identificador de uma atividade do ficheiro do Strava («strava:» + 16 hexadecimais); os
#: segmentos do Strava nas listas são «strava:<número>»
EXPORT_ID = re.compile(r"^strava:[0-9a-f]{16}$")

# None: fora do âmbito (o ecrã); um dicionário: a montar o que segue para a IA
_SCOPE: contextvars.ContextVar[dict | None] = contextvars.ContextVar("perennia_ai_scope",
                                                                     default=None)


def export_allowed(db) -> bool:
    """A opção «IA: incluir as atividades do ficheiro de exportação do Strava» (desligada)."""
    if db is None:
        return False
    try:
        from . import options
        return bool(options.get(db, "agent_strava_export"))
    except Exception:
        return False


def export_present(db) -> bool:
    """Há atividades do ficheiro do Strava na base?"""
    if db is None:
        return False
    try:
        return db.conn.execute("SELECT 1 FROM synced_activities WHERE source = ? LIMIT 1",
                               (STRAVA_SOURCE,)).fetchone() is not None
    except Exception:                     # a tabela nasce na primeira importação
        return False


def needs_cleaning(db) -> bool:
    """O que vai para a IA tem de ser montado de novo sem as atividades do ficheiro do Strava?"""
    return export_present(db) and not export_allowed(db)


@contextmanager
def scope(db) -> Iterator[dict]:
    """Monta o que segue para a IA. Pode aninhar-se (o de fora manda)."""
    cur = _SCOPE.get()
    if cur is not None:
        yield cur
        return
    state = {"export_ok": export_allowed(db)}
    token = _SCOPE.set(state)
    try:
        yield state
    finally:
        _SCOPE.reset(token)


def active() -> bool:
    return _SCOPE.get() is not None


def export_ok() -> bool:
    """Dentro do âmbito: a opção; fora dele (o ecrã, os pedidos sem âmbito): por prudência, não."""
    st = _SCOPE.get()
    return bool(st and st.get("export_ok"))


def keep_synced(row: Any) -> bool:
    """Uma atividade importada (linha de `synced_activities`) pode entrar nas contas? Fora do
    âmbito, sempre; dentro, não as do ficheiro do Strava (a menos que a opção o deixe)."""
    st = _SCOPE.get()
    if st is None or st.get("export_ok"):
        return True
    try:
        src = row["source"]
    except (KeyError, IndexError, TypeError):
        src = getattr(row, "source", None)
    return (src or "") != STRAVA_SOURCE


def synced_where(alias: str = "") -> tuple[str, tuple]:
    """O pedaço de SQL («AND …») que tira as atividades do ficheiro do Strava dentro do
    âmbito, e os seus argumentos. Fora do âmbito: nada."""
    st = _SCOPE.get()
    if st is None or st.get("export_ok"):
        return "", ()
    col = f"{alias}.source" if alias else "source"
    return f" AND COALESCE({col}, '') <> ?", (STRAVA_SOURCE,)


def is_export_id(value: Any) -> bool:
    return isinstance(value, str) and bool(EXPORT_ID.match(value))


def is_export_activity(db, value: Any) -> bool:
    """`value` é o identificador de uma atividade do ficheiro do Strava (pelo formato ou, se a
    base o disser, pela origem guardada)?"""
    if is_export_id(value):
        return True
    if not (isinstance(value, str) and value.startswith("strava:")) or db is None:
        return False
    try:
        r = db.conn.execute("SELECT source FROM synced_activities WHERE id = ?",
                            (value,)).fetchone()
    except Exception:
        return False
    return r is not None and (r[0] or "") == STRAVA_SOURCE


def refresh_for_ai(screen, db) -> bool:
    """Volta a montar o ecrã dentro do âmbito, para os totais deixarem de contar as atividades
    do ficheiro do Strava. Não se faz numa sessão a decorrer, nem num ecrã que o recuse
    (`AI_REFRESH = False`). Devolve True se o ecrã foi montado de novo (e tem de voltar ao que
    era com outro `enter()` depois de lido)."""
    if screen is None or not active() or export_ok() or not needs_cleaning(db):
        return False
    if getattr(screen, "IN_SESSION", False) or not getattr(screen, "AI_REFRESH", True):
        return False
    fn = getattr(screen, "enter", None)
    if not callable(fn):
        return False
    try:
        fn()
        return True
    except Exception:
        return False


def restore(screen) -> None:
    """Depois de lido o ecrã para a IA, volta a montá-lo como se vê (fora do âmbito)."""
    fn = getattr(screen, "enter", None)
    if callable(fn):
        try:
            fn()
        except Exception:
            pass
