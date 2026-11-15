from langchain_core.messages import HumanMessage, SystemMessage
from langchain_tavily import TavilySearch #Para búsquedas web
from langchain.agents import create_agent #es la nueva versión de create_react
from pydantic import BaseModel

from app.config import get_llm, _env
from app.state import OrchestratorState, PriceFindings

RESEARCHER_AGENT_PROMPT = (
    "Buscas precios actuales del producto en Chile con Tavily. "
    "Cita tiendas, montos y URLs. No calcules promedios."
    "Solo interesa monto total del producto, no el precio de sus cuotas"
)

tavily_search = TavilySearch(
    max_results=5,
    tavily_api_key=_env("TAVILY_API_KEY"),
)

researcher = create_agent(
    get_llm(),
    tools=[tavily_search],
    system_prompt=RESEARCHER_AGENT_PROMPT,
)


class PriceExtraction(BaseModel):
    prices: list[PriceFindings]


extractor = get_llm().with_structured_output(PriceExtraction)


def _research_text(result: dict) -> str:
    """Concatena el contenido de los mensajes del agente researcher."""
    chunks: list[str] = []
    for msg in result["messages"]:
        content = getattr(msg, "content", None)
        if content:
            chunks.append(content if isinstance(content, str) else str(content))
    return "\n\n".join(chunks)


def researcher_node(state: OrchestratorState):
    """Busca precios con Tavily y los extrae como PriceFindings."""
    product = state["product"]
    hint = state.get("search_hint") or ""
    query = f"Precio actual en Chile de: {product}. {hint}".strip()

    run = researcher.invoke({"messages": [HumanMessage(content=query)]})
    raw = _research_text(run)

    extracted = extractor.invoke([
        SystemMessage(
            content=(
                "Del texto, extraé todos los precios encontrados. "
                "amount=numérico, currency=CLP salvo evidencia contraria, "
                "source=nombre de tienda, url si hay."
            )
        ),
        HumanMessage(content=raw),
    ])

    return {
        "messages": [HumanMessage(content=raw, name="researcher")],
        "prices": extracted.prices,
    }
