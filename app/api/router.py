from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.api.routes import extract, validate, health

app = FastAPI(
    title="DarsenAI",
    description="Document intelligence for Algerian port logistics",
    version="1.0.0"
)

app.mount("/static", StaticFiles(directory="frontend"), name="static")

app.include_router(health.router)
app.include_router(extract.router)
app.include_router(validate.router)

@app.get("/")
def root():
    return FileResponse("frontend/index.html")