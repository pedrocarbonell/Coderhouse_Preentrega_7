import uuid

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.observability import tracer_provider  
from app import jobs
from app.worker import resume_task, run_task

app = FastAPI(title="API orquestador de precios", version="1.0.0")


class TaskCreate(BaseModel):
    product: str = Field(..., min_length=1)


class ApproveBody(BaseModel):
    detail: str = Field(..., min_length=1)


@app.post("/tasks", status_code=202)
async def create_task(body: TaskCreate, background: BackgroundTasks):
    """Crea un job y lanza el grafo en segundo plano."""
    job_id = str(uuid.uuid4())
    await run_in_threadpool(jobs.create_job, job_id, body.product)
    # BackgroundTasks corre funciones sync en threadpool (no bloquea el event loop)
    background.add_task(run_task, job_id, body.product)
    return {"job_id": job_id, "status": jobs.STATUS_PENDING}


@app.get("/tasks/{job_id}")
async def get_task(job_id: str):
    """Devuelve el estado actual de un job."""
    data = await run_in_threadpool(jobs.get_job, job_id)
    if data is None:
        raise HTTPException(status_code=404, detail="job no encontrado")
    return data


@app.post("/tasks/{job_id}/approve")
async def approve_task(job_id: str, body: ApproveBody, background: BackgroundTasks):
    """Reanuda un job en WAITING_APPROVAL con el detalle del producto."""
    data = await run_in_threadpool(jobs.get_job, job_id)
    if data is None:
        raise HTTPException(status_code=404, detail="job no encontrado")
    if data["status"] != jobs.STATUS_WAITING:
        raise HTTPException(
            status_code=409,
            detail=f"job en estado {data['status']}, se espera WAITING_APPROVAL",
        )
    background.add_task(resume_task, job_id, body.detail)
    return JSONResponse(
        status_code=202,
        content={"job_id": job_id, "status": jobs.STATUS_RUNNING},
    )


@app.get("/health")
async def health():
    """Comprueba que la API responde."""
    return {"ok": True}
