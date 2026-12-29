from fastapi import FastAPI

app = FastAPI(title="RE:SOURCE API")


@app.get("/health")
def health():
    return {"status": "ok"}
