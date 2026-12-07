"""Every API route, and the one place that decides which ones are public.

Routes are protected by default: a router added to `protected` requires a valid
session for every endpoint it has. Only routes that must work signed out go on
`public`. tests/test_auth.py checks that nothing else is reachable without a session.

To add an area of the app: create app/api/routes/<area>.py with a `router`, then
include it in `protected` below.
"""

from fastapi import APIRouter, Depends

from .deps import get_current_user
from .routes import accounts, activities, auth, claims, dashboard, health, imports, worklist

public = APIRouter()
public.include_router(health.router)
public.include_router(auth.public_router)

protected = APIRouter(dependencies=[Depends(get_current_user)])
protected.include_router(auth.router)
protected.include_router(accounts.router)
protected.include_router(worklist.router)
protected.include_router(claims.router)
protected.include_router(activities.router)
protected.include_router(imports.router)
protected.include_router(dashboard.router)

api_router = APIRouter(prefix="/api")
api_router.include_router(public)
api_router.include_router(protected)
