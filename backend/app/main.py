from fastapi import FastAPI

app = FastAPI(
    title="AI Software Engineering Workspace",
    description="Agentic AI platform for software engineering",
    version="0.1.0"
)


@app.get("/")
def root():
    return {
        "message": "AI Software Engineering Workspace API is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "ok"
    }