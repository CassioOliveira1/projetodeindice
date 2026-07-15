from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.database.connection import engine, Base
from app.routers.indicators import router as indicators_router
from app.services.scheduler import start_scheduler, stop_scheduler

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="API de Rastreamento de Indicadores Econômicos",
    description="Armazenamento, consulta e comparação de cotações históricas de indicadores financeiros brasileiros.",
    version="1.0.0",
)

app.include_router(indicators_router)


@app.on_event("startup")
def on_startup():
    start_scheduler()


@app.on_event("shutdown")
def on_shutdown():
    stop_scheduler()


@app.get("/health")
def health_check():
    return {"status": "ok"}


static_dir = Path(__file__).resolve().parent.parent / "static"
app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
