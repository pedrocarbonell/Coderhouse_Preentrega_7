from langchain_core.messages import HumanMessage
from langgraph.types import interrupt

from app.config import hitl_min_price
from app.state import OrchestratorState


def needs_hitl(state: OrchestratorState) -> bool:
    """True si el mínimo supera el umbral y aún no se pidió detalle."""
    if state.get("detail_asked"):
        return False
    insights = state.get("insights") or {}
    minimo = insights.get("minimo")
    if minimo is None:
        return False
    return float(minimo) > hitl_min_price()


def hitl_node(state: OrchestratorState):
    """Pausa el grafo, pide detalle y lo agrega al search_hint."""
    insights = state.get("insights") or {}
    minimo = insights.get("minimo")
    product = state["product"]
    threshold = hitl_min_price()

    detail = interrupt({
        "reason": "precio_minimo_alto",
        "product": product,
        "minimo": minimo,
        "threshold": threshold,
        "message": (
            f"El precio mínimo ({minimo} CLP) supera el umbral ({threshold} CLP). "
            "Indicá más detalle del producto para refinar la búsqueda."
        ),
    })

    detail_text = detail if isinstance(detail, str) else str(detail)
    hint = state.get("search_hint") or ""
    new_hint = f"{hint} {detail_text}".strip()

    return {
        "search_hint": new_hint,
        "detail_asked": True,
        "messages": [
            HumanMessage(content=f"Detalle del usuario: {detail_text}", name="hitl")
        ],
    }
