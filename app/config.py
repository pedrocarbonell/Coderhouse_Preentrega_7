import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()


def _env(name: str) -> str:
    """Lee una variable de entorno obligatoria."""
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Falta {name} en .env")
    return value


def get_llm() -> ChatOpenAI:
    """Cliente del modelo usado por supervisor, researcher y extractor."""
    return ChatOpenAI(
        model="gpt-6.1-terra",
        api_key=_env("OPEN_AI_KEY"),
    )


def hitl_min_price() -> float:
    """Umbral en CLP a partir del cual se pide detalle al usuario."""
    return float(os.getenv("HITL_MIN_PRICE", "50000"))
