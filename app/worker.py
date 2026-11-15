"""Ejecuta el grafo y actualiza el estado del job en Redis."""

from langgraph.errors import GraphInterrupt
from langgraph.types import Command

from app import jobs
from app.graph import graph


def _config(job_id: str) -> dict:
    """Config de LangGraph que aísla el checkpoint de cada job."""
    return {"configurable": {"thread_id": job_id}}


def _serialize_result(values: dict) -> dict:
    """Arma el resultado del job a partir del estado final del grafo."""
    from app.state import coerce_price

    prices = [coerce_price(p).model_dump() for p in values.get("prices") or []]
    return {
        "product": values.get("product"),
        "prices": prices,
        "insights": values.get("insights"),
        "search_hint": values.get("search_hint"),
        "steps": values.get("steps"),
        "detail_asked": values.get("detail_asked"),
    }


def _after_run(job_id: str) -> None:
    """Marca el job como WAITING_APPROVAL o DONE según el estado del grafo."""
    state = graph.get_state(_config(job_id))
    interrupts = getattr(state, "interrupts", None) or ()
    if interrupts:
        payload = interrupts[0].value
        jobs.update_job(
            job_id,
            status=jobs.STATUS_WAITING,
            interrupt=payload,
        )
        return

    jobs.update_job(
        job_id,
        status=jobs.STATUS_DONE,
        result=_serialize_result(state.values),
        interrupt="",
    )


def _invoke(job_id: str, payload) -> None:
    """Invoca el grafo y persiste el estado resultante del job."""
    try:
        graph.invoke(payload, _config(job_id))
    except GraphInterrupt:
        pass
    _after_run(job_id)


def run_task(job_id: str, product: str) -> None:
    """Arranca el grafo para un producto y deja el job en DONE o FAILED."""
    try:
        jobs.update_job(job_id, status=jobs.STATUS_RUNNING)
        _invoke(
            job_id,
            {
                "product": product,
                "prices": [],
                "insights": None,
                "search_hint": "",
                "steps": 0,
                "detail_asked": False,
            },
        )
    except Exception as exc:
        jobs.update_job(job_id, status=jobs.STATUS_FAILED, error=str(exc))


def resume_task(job_id: str, detail: str) -> None:
    """Reanuda un job en espera con el detalle que envió el usuario."""
    try:
        jobs.update_job(job_id, status=jobs.STATUS_RUNNING, interrupt="")
        _invoke(job_id, Command(resume=detail))
    except Exception as exc:
        jobs.update_job(job_id, status=jobs.STATUS_FAILED, error=str(exc))
