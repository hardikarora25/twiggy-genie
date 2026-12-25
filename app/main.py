import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.routing import Route

from app.auth import router as auth_router
from app.chat_api import router as chat_router
from app.commerce_api import router as commerce_router
from app.commerce_rules import CommerceError
from app.mcp_server import MCPRoute, lifespan
from app.order_api import router as order_router

app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
cors_origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "").split(",") if origin.strip()]
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
app.router.routes.append(Route("/mcp", MCPRoute(), methods=["GET", "POST", "DELETE"]))
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(commerce_router)
app.include_router(order_router)


@app.exception_handler(CommerceError)
async def commerce_error(_: Request, exc: CommerceError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status,
        content={"error": {"code": exc.code, "message": exc.message}, "detail": exc.message},
    )


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
    codes = {401: "unauthorized", 404: "not_found", 405: "method_not_allowed", 409: "conflict"}
    return JSONResponse(
        status_code=exc.status_code,
        headers=exc.headers,
        content={
            "error": {"code": codes.get(exc.status_code, "http_error"), "message": str(exc.detail)},
            "detail": exc.detail,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Validation errors must not echo credentials or other submitted values.
    errors = [{key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()]
    return JSONResponse(
        status_code=422,
        content={
            "error": {"code": "validation_error", "message": "Request validation failed."},
            "detail": errors,
        },
    )


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
