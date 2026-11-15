from langchain_core.messages import HumanMessage

from app.state import OrchestratorState, coerce_price


def analyst_node(state: OrchestratorState):
    """Calcula mínimo, máximo y promedio de los precios acumulados."""
    amounts = [coerce_price(p).amount for p in state.get("prices") or []]

    if amounts:
        insights = {
            "minimo": min(amounts),
            "maximo": max(amounts),
            "promedio": round(sum(amounts) / len(amounts), 2),
            "n": len(amounts),
        }
    else:
        insights = {"minimo": None, "maximo": None, "promedio": None, "n": 0}

    text = (
        f"Análisis de {insights['n']} precios: "
        f"mínimo={insights['minimo']}, máximo={insights['maximo']}, "
        f"promedio={insights['promedio']}."
    )
    return {
        "messages": [HumanMessage(content=text, name="analyst")],
        "insights": insights,
    }
