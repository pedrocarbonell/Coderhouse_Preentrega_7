import operator
from typing import Annotated, Literal

from langgraph.graph import MessagesState
from pydantic import BaseModel

MAX_STEPS = 10


class PriceFindings(BaseModel):
    amount: float
    currency: str = "CLP"
    source: str
    url: str | None = None


def coerce_price(p) -> PriceFindings:
    """Normaliza PriceFindings o dict (incl. envelope lc/kwargs del checkpointer)."""
    if isinstance(p, PriceFindings):
        return p
    if isinstance(p, dict):
        data = p["kwargs"] if isinstance(p.get("kwargs"), dict) and "amount" in p["kwargs"] else p
        return PriceFindings(
            amount=float(data["amount"]),
            currency=data.get("currency", "CLP"),
            source=data.get("source", "unknown"),
            url=data.get("url"),
        )
    return PriceFindings(
        amount=float(getattr(p, "amount")),
        currency=getattr(p, "currency", "CLP"),
        source=getattr(p, "source", "unknown"),
        url=getattr(p, "url", None),
    )


def distinct_unique_prices(prices: list) -> int:
    """Cuenta montos distintos, redondeados a dos decimales."""
    return len({round(coerce_price(p).amount, 2) for p in prices})


class OrchestratorState(MessagesState):
    product: str
    prices: Annotated[list[PriceFindings], operator.add]
    insights: dict | None
    search_hint: str
    next: Literal["researcher", "analyst", "FINISH"]
    steps: int
    detail_asked: bool
