from fastapi import FastAPI

from app.api.router import router

app = FastAPI(
    title="AI Software Engineering Workspace",
    description=(
        "Codebase ingestion and static analysis backend foundation for an "
        "agentic AI software engineering workspace."
    ),
    version="0.2.0",
)

app.include_router(router)


@app.get("/")
def root():
    return {"message": "AI Software Engineering Workspace API is running"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
