from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
from app.api.routes import extract, validate, health
from app.services.glm_ocr_service import load_glm_ocr_model

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Preload the 2.5GB GLM model to GPU on startup
    load_glm_ocr_model()
    yield
    # Cleanup resources on shutdown if needed
    import gc, torch
    torch.cuda.empty_cache()
    gc.collect()

app = FastAPI(
    title="DarsenAI",
    description="Document intelligence for Algerian port logistics",
    version="1.0.0",
    lifespan=lifespan
)

app.mount("/static", StaticFiles(directory="frontend"), name="static")

app.include_router(health.router)
app.include_router(extract.router)
app.include_router(validate.router)

@app.get("/")
def root():
    return FileResponse("frontend/index.html")