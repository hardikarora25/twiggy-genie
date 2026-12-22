# Twiggy Genie

Twiggy Genie is a food-ordering project for India AI Open Round 2 (AI Engineer, Build). The current implementation is a Python 3.12 FastAPI service with a health endpoint. Catalogue import, commerce, authentication, MCP, Genie chat and end-to-end evaluation are pending.

## Run locally

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the repository root.

```bash
uv python install 3.12
uv sync --locked
uv run --locked uvicorn app.main:app
```

In another terminal, run:

```bash
curl -fsS http://127.0.0.1:8000/health
```

Expected response: HTTP 200 with `{"status":"ok"}`. Interactive API docs are at `http://127.0.0.1:8000/docs`.

## Configuration

The service starts with defaults and requires no credentials. To override the host or port locally, copy the template to the ignored `.env` file and edit `UVICORN_HOST` and `UVICORN_PORT`. The template sets `127.0.0.1` and `8000`.

```bash
cp -n .env.example .env
uv run --locked --env-file .env uvicorn app.main:app
```

For a hosted runtime, set `UVICORN_HOST` and `UVICORN_PORT` in the hosting environment, install with `uv sync --locked --no-dev`, and start with `uv run --locked --no-dev uvicorn app.main:app`.

## Tests

```bash
uv run --locked pytest -q
```

## Dataset and submission

Extract the official Twiggy Genie v1 files from the India AI Open Round 2 portal into `data/raw/`. The directory is Git-ignored. The health endpoint runs independently of the data. See the [schema audit](docs/DATA.md), [competition checklist](docs/BRIEF.md), [architecture](ARCHITECTURE.md) and [evaluation plan](docs/EVALS.md).

The organizer's published rules list a 26 December deadline at 11:59 p.m. IST. Round 2 requires a fresh repository, a live link, a short project summary and an AI walkthrough. Confirm the active deadline in the participant portal. [India AI Open rules](https://acciojob.com/aiopen/rules)
