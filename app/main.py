from fastapi import FastAPI

app = FastAPI(
    title="Market News Assistant",
    description=(
        "A reliable, evidence-grounded company news intelligence "
        "and conversational assistant API."
    ),
    version="0.1.0",
)


@app.get("/", tags=["System"])
def root():
    return {
        "service": "Market News Assistant",
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "healthy"}