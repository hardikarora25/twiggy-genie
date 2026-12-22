from fastapi import FastAPI

app = FastAPI(title="Twiggy Genie")


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
