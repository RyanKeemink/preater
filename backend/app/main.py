from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response
from starlette.types import Scope

from app.constants import MIN_VALIDATION_FIELD_LOCATION_LENGTH
from app.database import initialize_database
from app.routes.auth import router as auth_router
from app.routes.battery import router as battery_router
from app.routes.production import router as production_router
from app.routes.sites import router as sites_router
from app.schemas import SiteInput

ROOT_DIR = Path(__file__).resolve().parents[2]
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"


class SPAStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404 or Path(path).suffix:
                raise
            return await super().get_response("index.html", scope)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize persistent data before serving requests.

    Args:
        _app: FastAPI application entering its lifespan.
    """
    initialize_database()
    yield


app = FastAPI(title="Praeter Solar Sites", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(sites_router)
app.include_router(production_router)
app.include_router(battery_router)


@app.api_route("/api", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
@app.api_route("/api/{unknown_path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
def unknown_api_route():
    """Return JSON 404 for an unknown API path instead of the SPA fallback."""
    raise HTTPException(status_code=404, detail="API route not found")


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Add browser security headers to every application response.

    Args:
        request: Incoming HTTP request.
        call_next: ASGI handler for the next middleware or route.

    Returns:
        Response with defensive browser headers added.
    """
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(HTTPException)
async def http_error_handler(_request: Request, exc: HTTPException):
    """Convert HTTP exceptions into the API's message-shaped JSON response.

    Args:
        _request: Incoming request associated with the exception.
        exc: HTTP exception containing the status and detail.

    Returns:
        JSON response with the original status code and a safe message.
    """
    detail = exc.detail
    message = detail if isinstance(detail, str) else "Request failed"
    return JSONResponse(status_code=exc.status_code, content={"message": message})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError):
    """Map request validation failures to field-specific API errors.

    Args:
        _request: Incoming request associated with the validation error.
        exc: Pydantic/FastAPI request validation exception.

    Returns:
        HTTP 422 JSON response with a message and fieldErrors object.
    """
    aliases = {
        field.alias or name: field.alias or name
        for name, field in SiteInput.model_fields.items()
    }
    field_errors: dict[str, str] = {}
    for error in exc.errors():
        location = error.get("loc", ())
        if len(location) < MIN_VALIDATION_FIELD_LOCATION_LENGTH:
            field = "request"
        else:
            field = str(location[-1])
            field = aliases.get(field, field)
        field_errors.setdefault(field, error.get("msg", "Invalid value"))
    return JSONResponse(
        status_code=422,
        content={"message": "Validation failed", "fieldErrors": field_errors},
    )


if FRONTEND_DIST.is_dir():
    app.mount("/", SPAStaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
