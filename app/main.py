import logging

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.config import config
from app.grader import Grader
from app.k8s_client import K8sClient
from app.models import ConfigResponse, GradingResponse, UserResult

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="OCP4 Workshop Grader", version="1.0.0")

grader: Grader | None = None


@app.on_event("startup")
def startup():
    global grader
    logger.info("Initializing K8s client (in_cluster=%s)", config.in_cluster)
    k8s = K8sClient(in_cluster=config.in_cluster)
    grader = Grader(config, k8s)
    logger.info("Grader initialized with %d modules, namespace prefix '%s'", len(config.modules), config.namespace_prefix)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/grades", response_model=GradingResponse)
def get_grades():
    return grader.get_grades()


@app.get("/api/grades/{username}", response_model=UserResult)
def get_user_grades(username: str):
    result = grader.get_user_grades(username)
    if not result:
        raise HTTPException(status_code=404, detail=f"User '{username}' not found")
    return result


@app.get("/api/config", response_model=ConfigResponse)
def get_config():
    return ConfigResponse(
        modules=[{"module": m["module"], "name": m["name"]} for m in config.modules],
        refresh_interval_seconds=config.refresh_interval_seconds,
    )


@app.get("/api/health")
def health():
    return {"status": "ok"}
