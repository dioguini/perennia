"""De onde vem o conselho do Treinador e do Assistente de saúde.

Três modos, escolhidos no próprio ecrã (e guardados por figura):

* **rules** — as regras da Perennia: offline, sem rede, sem IA. Funciona já.
* **local** — um LLM a correr no teu computador (Ollama, LM Studio, llama.cpp…): offline, nada
  sai da máquina. Fica **preparado**: o ecrã mostra o pedido e os tokens; a chamada ainda não
  está ativa nesta versão.
* **online** — um agente de um fornecedor: alguns dados teus são partilhados com ele. O
  **Claude (Anthropic)** já está ligado (ronda 51, pelo SDK oficial `anthropic`, opcional);
  ChatGPT, Gemini e «outro» continuam só em pré-visualização.

Regras de sempre: a credencial vem **só do ambiente** — a variável `ANTHROPIC_API_KEY` (ou
`ANTHROPIC_AUTH_TOKEN`), ou o perfil do `ant auth login` — e nunca se escreve nas Definições,
na base, nos registos ou nos backups; só seguem as categorias autorizadas; nada do Strava;
antes de enviar vê-se o pedido inteiro e a estimativa de tokens e custo, e cada envio pede
confirmação. A resposta fica **só em memória** (até fechares a Perennia), a menos que a
guardes num ficheiro.
"""
from __future__ import annotations

import importlib.util
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import agent, ai_guard, options
from .advice import Advice
from .db import Database
from .i18n import tr

MODES = ("rules", "local", "online")
FIGURES = ("coach", "health")
ENV_KEYS = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY",
            "gemini": "GEMINI_API_KEY", "other": "PERENNIA_AI_API_KEY"}
ENV_LOCAL_URL = "PERENNIA_LLM_URL"
CALLS_ENABLED = False            # o LLM local ainda não está ligado (só a pré-visualização)
LIVE_PROVIDERS = ("anthropic",)  # fornecedores online já ligados
DEFAULT_MODEL = {"anthropic": "claude-opus-5-5"}   # com o «modelo» vazio nas Definições
# os modelos que aceitam o recurso automático do lado da Anthropic quando recusam um pedido
FALLBACK_MODELS = ("claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5",
                   "claude-sonnet-5-5")
FALLBACK_BETA = "server-side-fallback-2026-07-01"
ANT_PROFILE_ENV = ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE")

SYSTEM = {
    "coach": (
        "És o Treinador da Perennia: acompanhas o treino de um atleta amador com foco na "
        "longevidade. Respondes em português de Portugal, de forma direta e concreta. "
        "Baseias-te só nos dados enviados (o retrato do atleta e os factos do pedido); quando "
        "faltarem dados, perguntas. Propões ajustes práticos: sessões, cargas, descanso. "
        "Respeitas a disponibilidade indicada. Não fazes diagnósticos médicos; perante dor ou "
        "sinais de doença, recomendas um profissional de saúde."),
    "health": (
        "És o Assistente de saúde da Perennia: lês os registos de saúde de um atleta amador "
        "(análises, pressão arterial, sono, FC em repouso, HRV, peso, hábitos e notas) e dás "
        "uma avaliação geral e por componente. Respondes em português de Portugal, com "
        "clareza. Não fazes diagnósticos nem prescreves medicação: apontas tendências, "
        "relações prováveis e perguntas para levar ao médico. Perante valores de alarme, "
        "dizes para contactar um médico."),
}
STYLE = (" Escreves em texto simples, sem Markdown (nada de #, ** ou tabelas): parágrafos "
         "curtos e, quando ajudar, listas com «- » no início da linha.")
SYSTEM = {k: v + STYLE for k, v in SYSTEM.items()}


def figure_name(figure: str) -> str:
    return tr("Treinador", "Coach") if figure == "coach" else tr("Assistente de saúde",
                                                                "Health assistant")


def mode_key(figure: str) -> str:
    return f"advisor_{figure}_mode"


def mode(db: Database, figure: str) -> str:
    m = options.get(db, mode_key(figure))
    return m if m in MODES else "rules"


def set_mode(db: Database, figure: str, m: str) -> None:
    if m in MODES:
        db.set(mode_key(figure), m)


def mode_name(m: str) -> str:
    return {"rules": tr("Regras da Perennia (offline)", "Perennia rules (offline)"),
            "local": tr("LLM local (offline)", "Local LLM (offline)"),
            "online": tr("Agente online", "Online agent")}.get(m, m)


def mode_detail(db: Database, m: str) -> str:
    if m == "rules":
        return tr("sem rede e sem IA: nada sai do computador", "no network, no AI: nothing "
                  "leaves the computer")
    st = status(db, m)
    if m == "local":
        return tr("um modelo no teu computador ({u}{m}): nada sai da máquina · ainda por ligar",
                  "a model on your computer ({u}{m}): nothing leaves the machine · not "
                  "connected yet", u=st["url"], m=" · " + st["model"] if st["model"] else "")
    key = (tr("ant auth login", "ant auth login") if st.get("profile") else
           tr("definida ({e})", "set ({e})", e=st["env"])) if st["has_key"] \
        else tr("falta a variável {e}", "variable {e} missing", e=st["env"])
    if not st.get("live"):
        return tr("{p}: os dados do pedido seriam partilhados com o fornecedor · chave: {k} · "
                  "ainda por ligar", "{p}: the request data would be shared with the provider "
                  "· key: {k} · not connected yet", p=st["provider_name"], k=key)
    if not st.get("sdk"):
        return tr("{p} · {m}: falta o pacote — corre «pip install anthropic»",
                  "{p} · {m}: package missing — run 'pip install anthropic'",
                  p=st["provider_name"], m=st["model"])
    return tr("{p} · {m}: os dados do pedido seguem para a Anthropic depois de confirmares · "
              "credencial: {k}", "{p} · {m}: the request data goes to Anthropic after you "
              "confirm · credential: {k}", p=st["provider_name"], m=st["model"], k=key)


def status(db: Database, m: str) -> dict:
    """O que está configurado para o modo. `ready` só é verdade quando há tudo E as chamadas
    estiverem ativas (nesta versão nunca estão: fica em pré-visualização)."""
    if m == "local":
        url = os.environ.get(ENV_LOCAL_URL) or str(options.get(db, "advisor_local_url"))
        model = str(options.get(db, "advisor_local_model") or "")
        return {"mode": m, "url": url, "model": model, "configured": bool(url and model),
                "ready": CALLS_ENABLED and bool(url and model), "local": is_local_url(url)}
    if m == "online":
        prov = str(options.get(db, "advisor_online_provider"))
        env = ENV_KEYS.get(prov, ENV_KEYS["other"])
        has = bool(os.environ.get(env))
        profile = prov == "anthropic" and not has and ant_profile()
        opt = options.BY_KEY["advisor_online_provider"]
        live = prov in LIVE_PROVIDERS
        sdk = live and sdk_available(prov)
        return {"mode": m, "provider": prov, "provider_name": options.choice_label(opt, prov),
                "env": env, "has_key": has or profile, "profile": profile,
                "model": online_model(db, prov), "live": live, "sdk": sdk,
                "configured": has or profile, "ready": bool(sdk and (has or profile))}
    return {"mode": "rules", "configured": True, "ready": True}


def sdk_available(provider: str = "anthropic") -> bool:
    """O pacote do fornecedor está instalado? (o `anthropic` é opcional: pip install anthropic)"""
    return provider == "anthropic" and importlib.util.find_spec("anthropic") is not None


def ant_profile() -> bool:
    """Há uma sessão do `ant auth login` (ou um token) que o SDK da Anthropic usa sozinho?
    Só se vê se existe — nada se lê nem se guarda."""
    if any(os.environ.get(k) for k in ANT_PROFILE_ENV):
        return True
    homes = [Path.home() / ".config" / "anthropic"]
    if os.environ.get("XDG_CONFIG_HOME"):
        homes.append(Path(os.environ["XDG_CONFIG_HOME"]) / "anthropic")
    if os.environ.get("APPDATA"):
        homes.append(Path(os.environ["APPDATA"]) / "anthropic")
    for h in homes:
        try:
            if h.is_dir() and any(h.iterdir()):
                return True
        except OSError:
            continue
    return False


def online_model(db: Database, provider: str | None = None) -> str:
    prov = provider or str(options.get(db, "advisor_online_provider"))
    return str(options.get(db, "advisor_online_model") or "").strip() or \
        DEFAULT_MODEL.get(prov, "")


def is_local_url(url: str) -> bool:
    """O endereço do LLM «local» tem mesmo de ser deste computador (senão seria online)."""
    from urllib.parse import urlparse
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return False
    return host in ("localhost", "127.0.0.1", "::1")


def scrub(obj: Any) -> Any:
    """Tira do que seguiria para um LLM tudo o que venha do Strava (chaves ou valores)."""
    if isinstance(obj, dict):
        return {k: scrub(v) for k, v in obj.items()
                if "strava" not in str(k).lower()
                and not (isinstance(v, dict) and str(v.get("source", "")).lower() == "strava")}
    if isinstance(obj, (list, tuple)):
        return [scrub(v) for v in obj
                if not (isinstance(v, dict) and str(v.get("source", "")).lower() == "strava")]
    return obj


def build_request(db: Database, figure: str, advice: Advice, question: str = "",
                  with_context: bool = True) -> dict:
    """O pedido que seguiria para o LLM: as instruções da figura, o pedido, os factos em que
    as regras se basearam e (se quiseres) o retrato do atleta nas categorias autorizadas.
    Tem o mesmo formato do pedido do agente (F1/F2), para os tokens se contarem igual.

    (Ronda 60) Se há atividades do ficheiro do Strava (e a opção não as deixa), o conselho
    refaz-se dentro do âmbito da IA (`advice.remake`), para os factos não as contarem."""
    remake = getattr(advice, "remake", None)
    if callable(remake) and ai_guard.needs_cleaning(db):
        try:
            with ai_guard.scope(db):
                clean = remake()
            clean.remake = remake
            advice = clean
        except Exception:              # sem o conselho limpo, não seguem factos nenhuns
            advice = Advice(advice.title)
    facts = scrub(json.loads(json.dumps(advice.data, default=str, ensure_ascii=False)))
    page = {"figura": figure_name(figure), "tema": advice.title, "factos": facts,
            "leitura_das_regras": {"veredicto": advice.verdict,
                                   "seccoes": [{"titulo": t, "texto": x}
                                               for t, x in advice.sections]}}
    if question.strip():
        page["pergunta_do_atleta"] = question.strip()
    content: dict[str, Any] = {"pedido": advice.title, "pagina": page}
    if with_context:
        content["contexto"] = scrub(agent.athlete_context(db))
    instr = tr("Com estes dados, dá o teu conselho sobre «{t}»: o que vês, o que recomendas "
               "para os próximos dias e que perguntas farias ao atleta.",
               "With this data, give your advice on '{t}': what you see, what you recommend "
               "for the coming days and what you would ask the athlete.", t=advice.title)
    text = json.dumps(content, ensure_ascii=False, default=str, indent=1)
    out = {"system": SYSTEM[figure], "instruction": instr, "content": content, "text": text,
           "figure": figure}
    out["approx_tokens"] = agent.token_report(out, db)["total"]
    return out


def report(db: Database, request: dict, m: str) -> dict:
    """Os tokens do pedido para o modo: no local não há custo, mas há a janela de contexto."""
    rep = agent.token_report(request, db)
    rep["mode"] = m
    if m == "online" and str(options.get(db, "advisor_online_provider")) in LIVE_PROVIDERS:
        # o limite da resposta é o do agente online (inclui o raciocínio do modelo)
        out = int(options.get(db, "advisor_online_max_tokens"))
        rep["max_output"] = out
        if rep["priced"]:
            p_out = float(agent.setting(db, "agent_price_out_per_mtok"))
            rep["cost_out_max"] = out * p_out / 1e6
            rep["max_cost"] = rep["cost_in"] + rep["cost_out_max"]
    if m == "local":
        window = int(options.get(db, "advisor_local_context_tokens"))
        rep.update(priced=False, max_cost=None, cost_in=None, cost_out_max=None,
                   window=window, fits=rep["total"] + rep["max_output"] <= window)
        rep["warn"] = not rep["fits"]
    return rep


# ================================================================== a chamada ao Claude


class AdvisorError(Exception):
    """Uma falha da chamada, já com o texto para mostrar (sem a chave, nunca)."""


@dataclass
class Reply:
    """A resposta do agente online. Fica só em memória (`LAST`)."""
    figure: str
    title: str
    text: str
    model: str
    stop_reason: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    fallback: bool = False
    cost: float | None = None
    currency: str = ""
    at: datetime = field(default_factory=datetime.now)
    request_id: str = ""

    @property
    def cut(self) -> bool:
        return self.stop_reason == "max_tokens"

    @property
    def refused(self) -> bool:
        return self.stop_reason == "refusal"

    def as_text(self) -> str:
        head = tr("{f} · {t} · {m} · {d}", "{f} · {t} · {m} · {d}", f=figure_name(self.figure),
                  t=self.title, m=self.model, d=self.at.strftime("%d/%m/%Y %H:%M"))
        return head + "\n\n" + self.text.strip() + "\n"


LAST: dict[tuple[str, str], Reply] = {}      # (figura, tema) → a última resposta, só em memória


def last_reply(figure: str, title: str) -> Reply | None:
    return LAST.get((figure, title))


def call_params(db: Database, request: dict) -> dict:
    """Tudo o que a chamada precisa, lido da base **antes** de ir para a thread (a chamada em
    si não toca na base). Sem a chave: essa o SDK lê do ambiente."""
    prov = str(options.get(db, "advisor_online_provider"))
    if prov not in LIVE_PROVIDERS:
        raise AdvisorError(tr("O fornecedor «{p}» ainda não está ligado: escolhe o Claude "
                              "(Anthropic) nas Definições.", "The provider '{p}' is not "
                              "connected yet: choose Claude (Anthropic) in Settings.", p=prov))
    model = online_model(db, prov)
    p_in = float(agent.setting(db, "agent_price_in_per_mtok"))
    p_out = float(agent.setting(db, "agent_price_out_per_mtok"))
    return {
        "provider": prov, "model": model, "figure": request.get("figure", "coach"),
        "title": str(request.get("content", {}).get("pedido", "")),
        "system": request["system"],
        "user": request["instruction"] + "\n\n" + request["text"],
        "max_tokens": int(options.get(db, "advisor_online_max_tokens")),
        "effort": str(options.get(db, "advisor_online_effort")),
        "fallback": bool(options.get(db, "advisor_online_fallback")) and model in FALLBACK_MODELS,
        "timeout": float(options.get(db, "advisor_online_timeout_s")),
        "price_in": p_in, "price_out": p_out,
        "currency": str(agent.setting(db, "agent_currency")),
    }


def _anthropic_client(timeout: float):
    try:
        import anthropic
    except ImportError as e:
        raise AdvisorError(tr("Falta o pacote do Claude: corre «pip install anthropic» e abre "
                              "a Perennia de novo.", "The Claude package is missing: run 'pip "
                              "install anthropic' and open Perennia again.")) from e
    # sem argumentos de chave: o SDK lê ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN / ant auth login
    return anthropic.Anthropic(timeout=timeout, max_retries=2)


CLIENT_FACTORY: Callable[[float], Any] = _anthropic_client     # os testes trocam por um falso


def _error_text(e: Exception, model: str) -> str:
    """O erro do SDK em português, sem nada da credencial."""
    try:
        import anthropic
    except ImportError:                                  # pragma: no cover - já verificado
        anthropic = None
    if isinstance(e, TypeError) and "authentication" in str(e).lower():
        return tr("Sem credencial do Claude: define a variável ANTHROPIC_API_KEY ou corre «ant "
                  "auth login» e abre a Perennia de novo.", "No Claude credential: set the "
                  "ANTHROPIC_API_KEY variable or run 'ant auth login' and open Perennia again.")
    if anthropic is not None:
        if isinstance(e, anthropic.AuthenticationError):
            return tr("A Anthropic não aceitou a credencial (chave inválida ou expirada).",
                      "Anthropic did not accept the credential (invalid or expired key).")
        if isinstance(e, anthropic.PermissionDeniedError):
            return tr("A credencial não tem acesso a este modelo ou serviço.",
                      "The credential has no access to this model or service.")
        if isinstance(e, anthropic.NotFoundError):
            return tr("O modelo «{m}» não existe: corrige-o nas Definições → Treinador.",
                      "The model '{m}' does not exist: fix it in Settings → Coach.", m=model)
        if isinstance(e, anthropic.RateLimitError):
            return tr("Limite de pedidos da Anthropic atingido: tenta daqui a pouco.",
                      "Anthropic rate limit reached: try again shortly.")
        if isinstance(e, anthropic.BadRequestError):
            return tr("A Anthropic recusou o pedido: {t}", "Anthropic rejected the request: {t}",
                      t=_short(getattr(e, "message", str(e))))
        if isinstance(e, anthropic.APITimeoutError):
            return tr("O Claude não respondeu a tempo (aumenta o tempo máximo nas Definições).",
                      "Claude did not answer in time (raise the timeout in Settings).")
        if isinstance(e, anthropic.APIConnectionError):
            return tr("Sem ligação à Anthropic: verifica a internet.",
                      "No connection to Anthropic: check the internet.")
        if isinstance(e, anthropic.APIStatusError):
            return tr("A Anthropic devolveu um erro ({c}): tenta mais tarde.",
                      "Anthropic returned an error ({c}): try later.",
                      c=getattr(e, "status_code", "?"))
    return tr("A chamada falhou: {t}", "The call failed: {t}", t=_short(str(e) or
                                                                        type(e).__name__))


def _short(text: str, n: int = 240) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 1] + "…"


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def call(params: dict, client_factory: Callable[[float], Any] | None = None) -> Reply:
    """Envia o pedido ao Claude e devolve a resposta. Corre numa thread: não toca na base."""
    if params.get("provider") != "anthropic":
        raise AdvisorError(tr("Só o Claude está ligado.", "Only Claude is connected."))
    client = (client_factory or CLIENT_FACTORY)(params["timeout"])
    kw: dict[str, Any] = {
        "model": params["model"], "max_tokens": params["max_tokens"],
        "system": params["system"],
        "messages": [{"role": "user", "content": params["user"]}],
        "output_config": {"effort": params["effort"]},
    }
    try:
        if params.get("fallback"):
            msg = client.beta.messages.create(betas=[FALLBACK_BETA], fallbacks="default", **kw)
        else:
            msg = client.messages.create(**kw)
    except AdvisorError:
        raise
    except Exception as e:                       # o SDK tem muitos tipos: traduz-se para texto
        raise AdvisorError(_error_text(e, params["model"])) from None
    content = _get(msg, "content", []) or []
    text = "\n\n".join(_get(b, "text", "") for b in content
                        if _get(b, "type") == "text" and _get(b, "text"))
    usage = _get(msg, "usage")
    t_in = int(_get(usage, "input_tokens", 0) or 0) + \
        int(_get(usage, "cache_read_input_tokens", 0) or 0) + \
        int(_get(usage, "cache_creation_input_tokens", 0) or 0)
    t_out = int(_get(usage, "output_tokens", 0) or 0)
    iters = _get(usage, "iterations", None) or []
    fallback = any(_get(i, "type") == "fallback_message" for i in iters) or \
        any(_get(b, "type") == "fallback" for b in content)
    stop = str(_get(msg, "stop_reason", "") or "")
    priced = params.get("price_in", 0) > 0 or params.get("price_out", 0) > 0
    if stop == "refusal" and not text:
        text = tr("O Claude não respondeu a este pedido (recusa por segurança). Tenta "
                  "reformular a pergunta.", "Claude did not answer this request (safety "
                  "refusal). Try rephrasing the question.")
    return Reply(figure=params["figure"], title=params["title"], text=text,
                 model=str(_get(msg, "model", params["model"]) or params["model"]),
                 stop_reason=stop, input_tokens=t_in, output_tokens=t_out, fallback=fallback,
                 cost=(t_in * params["price_in"] + t_out * params["price_out"]) / 1e6
                 if priced else None, currency=params.get("currency", ""),
                 request_id=str(_get(msg, "_request_id", "") or ""))


def remember(reply: Reply) -> None:
    LAST[(reply.figure, reply.title)] = reply
