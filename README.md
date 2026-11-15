# API orquestador de precios (Pre-entrega 7)

FastAPI asíncrona sobre el multi-agente de precios del Módulo 6: Redis para estado de jobs y checkpoints de LangGraph, Phoenix para trazas, y Human-in-the-loop cuando el precio mínimo supera un umbral.

## Requisitos

- Python 3.12+
- Docker (Redis Stack + Phoenix)

## Levantar infraestructura

```bash
docker compose up -d
```

- Redis Stack: `localhost:6379` (RedisJSON + RediSearch; recomendado para `RedisSaver`)
- Phoenix UI: http://localhost:6006

Sin Docker: Redis 8 local (`brew install redis && brew services start redis`) alcanza para desarrollo con la versión actual de `langgraph-checkpoint-redis`. Phoenix puede correr aparte o con la imagen del compose.
## Configurar la API

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Completá en `.env`:

- `OPEN_AI_KEY`
- `TAVILY_API_KEY`
- `REDIS_URL=redis://localhost:6379`
- `PHOENIX_COLLECTOR_ENDPOINT=http://localhost:6006`
- `HITL_MIN_PRICE` (CLP; default `50000`) — si el mínimo del analyst supera este valor, el grafo pausa y pide más detalle del producto

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Health: `GET http://localhost:8000/health`

## Endpoints

| Método | Path | Qué hace |
|--------|------|----------|
| `POST` | `/tasks` | Body `{"product": "..."}`. Encola y responde `202` con `job_id` sin esperar al grafo. |
| `GET` | `/tasks/{id}` | Estado: `PENDING` / `RUNNING` / `WAITING_APPROVAL` / `DONE` / `FAILED`. En `WAITING_APPROVAL` incluye el payload del interrupt (mínimo, umbral, mensaje). |
| `POST` | `/tasks/{id}/approve` | Body `{"detail": "..."}`. Reanuda el grafo; el detalle se concatena a `search_hint` y sigue al researcher. |

## Flujo HITL

1. Supervisor → researcher (Tavily) → analyst.
2. Si `insights.minimo > HITL_MIN_PRICE` y aún no se pidió detalle → nodo `hitl` hace `interrupt`.
3. El job queda en `WAITING_APPROVAL`.
4. `POST /approve` con más detalle del producto → resume → researcher otra vez → supervisor (hasta 3 precios distintos o `MAX_STEPS`).

## 5 peticiones concurrentes

Con la API levantada:

```bash
python scripts/load_test.py
# o: python scripts/load_test.py http://127.0.0.1:8000
```

El script lanza 5 `POST /tasks` en paralelo, hace polling, aprueba con un detalle corto si hay HITL, y espera `DONE`/`FAILED`.

Después abrí Phoenix (proyecto `precios`) y capturá:

1. Trazas de las corridas
2. Costo por ejecución (tokens → costo)
3. Latencia p95

Guardá las capturas en `screenshots/`.

Si el costo aparece en 0, cargá la tarifa del modelo en el dashboard de Phoenix; el modelo `gpt-6.1-terra` puede no tener precio por defecto.

## Grafo

```mermaid
flowchart TD
    inicio([inicio]) --> supervisor
    supervisor -->|researcher| researcher
    supervisor -->|analyst| analyst
    supervisor -->|FINISH| fin([fin])
    researcher --> supervisor
    analyst -->|minimo alto| hitl
    analyst -->|ok| supervisor
    hitl -->|detalle| researcher
```

## Estructura

```
app/
  main.py            # FastAPI
  graph.py           # orquestador + RedisSaver
  worker.py          # background: RUNNING / WAITING / DONE / FAILED
  jobs.py            # hash Redis job:{id}
  hitl.py            # interrupt por umbral de precio mínimo
  observability.py   # Phoenix OTEL
  agents/            # researcher + analyst (Módulo 6)
scripts/load_test.py
screenshots/
docker-compose.yml
```
