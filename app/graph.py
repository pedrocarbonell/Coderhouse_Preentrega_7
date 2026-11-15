from typing import Literal, TypedDict

from langchain_core.messages import SystemMessage
from langgraph.checkpoint.redis import RedisSaver
from langgraph.graph import END, StateGraph
from redis import Redis

from app.agents.analyst import analyst_node
from app.agents.researcher import researcher_node
from app.config import _env, get_llm
from app.hitl import hitl_node, needs_hitl
from app.state import MAX_STEPS, OrchestratorState, distinct_unique_prices

llm = get_llm()

SYSTEM_PROMPT = (
    "Eres el supervisor. Especialistas: researcher (precios en la web vía Tavily), "
    "analyst (min/max/promedio sobre state.prices)."
    "Objetivo: reunir al menos 3 precios distintos para el producto."
    "Usa el resumen de prices e insights que se te pasa (además de messages)."
    "- Pocos hallazgos o última búsqueda sin precios nuevos → researcher "
    "(refinar search_hint si hace falta)."
    "- Hay precios nuevos desde la última vez que corrió analyst → analyst."
    "- Si ya hay insights pero aún no hay 3 precios únicos → researcher otra vez."
    "No elijas FINISH aquí si el código no lo indicó; FINISH lo marcan los "
    "guardrails (3 precios únicos o límite de pasos)."
    "Responde solo next: researcher | analyst | FINISH."
)


class Route(TypedDict):
    next: Literal["researcher", "analyst", "FINISH"]


router = llm.with_structured_output(Route)


def supervisor_role(state: OrchestratorState):
    """Elige el siguiente nodo, o FINISH, según pasos, precios y el LLM."""
    steps = state.get("steps", 0) + 1

    if steps >= MAX_STEPS:
        return {"next": "FINISH", "steps": steps}

    msgs = state.get("messages", [])
    if msgs and getattr(msgs[-1], "name", None) == "researcher":
        return {"next": "analyst", "steps": steps}

    if distinct_unique_prices(state.get("prices", [])) >= 3:
        return {"next": "FINISH", "steps": steps}

    decision = router.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        *msgs,
    ])
    return {"next": decision["next"], "steps": steps}


def route_next(state: OrchestratorState) -> Literal["researcher", "analyst", "FINISH"]:
    """Devuelve el destino que escribió el supervisor."""
    return state["next"]


def after_analyst(state: OrchestratorState) -> Literal["hitl", "supervisor"]:
    """Manda a HITL si el mínimo supera el umbral; si no, vuelve al supervisor."""
    return "hitl" if needs_hitl(state) else "supervisor"


def build_graph(checkpointer: RedisSaver):
    """Compila el grafo supervisor, researcher, analyst y HITL."""
    builder = StateGraph(OrchestratorState)
    builder.set_entry_point("supervisor")
    builder.add_node("supervisor", supervisor_role)
    builder.add_node("analyst", analyst_node)
    builder.add_node("researcher", researcher_node)
    builder.add_node("hitl", hitl_node)

    builder.add_conditional_edges(
        "supervisor",
        route_next,
        {
            "researcher": "researcher",
            "analyst": "analyst",
            "FINISH": END,
        },
    )
    builder.add_conditional_edges(
        "analyst",
        after_analyst,
        {"hitl": "hitl", "supervisor": "supervisor"},
    )
    builder.add_edge("hitl", "researcher")
    builder.add_edge("researcher", "supervisor")

    return builder.compile(checkpointer=checkpointer)


def init_checkpointer() -> RedisSaver:
    """Crea el checkpointer de Redis y corre su setup."""
    redis_url = _env("REDIS_URL")
    client = Redis.from_url(redis_url, decode_responses=False)
    saver = RedisSaver(redis_client=client)
    saver.setup()
    return saver


checkpointer = init_checkpointer()
graph = build_graph(checkpointer)
