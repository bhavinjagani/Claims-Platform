"""Creates the app. Routes live in app/api, business rules in app/services."""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api.router import api_router
from .database import Base, engine
from .observability import RequestContextMiddleware, setup_logging
from .services.errors import Conflict, Forbidden, NotFound, RuleViolation, Unavailable

setup_logging()
Base.metadata.create_all(bind=engine)

app = FastAPI(title="ERISA Claims Platform")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
# Added last, so it runs first: every request, including CORS preflights and errors, gets an ID and a log line.
app.add_middleware(RequestContextMiddleware)


# Services raise domain errors; this is the one place they become HTTP status codes.
@app.exception_handler(NotFound)
def not_found(_: Request, exc: NotFound):
    return JSONResponse(status_code=404, content={"detail": exc.message})


@app.exception_handler(RuleViolation)
def rule_violation(_: Request, exc: RuleViolation):
    return JSONResponse(status_code=400, content={"detail": exc.message})


@app.exception_handler(Forbidden)
def forbidden(_: Request, exc: Forbidden):
    return JSONResponse(status_code=403, content={"detail": exc.message})


@app.exception_handler(Conflict)
def conflict(_: Request, exc: Conflict):
    return JSONResponse(status_code=409, content={"detail": exc.message})


@app.exception_handler(Unavailable)
def unavailable(_: Request, exc: Unavailable):
    return JSONResponse(status_code=503, content={"detail": exc.message})


app.include_router(api_router)
