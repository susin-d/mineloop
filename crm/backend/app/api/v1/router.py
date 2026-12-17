from fastapi import APIRouter

from app.api.v1 import (
    admin,
    assistant,
    auth,
    batches,
    blocks,
    buyers_orders,
    dashboard,
    edge,
    hub_events,
    public,
    site_iot,
    sites,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(admin.router)
api_router.include_router(assistant.router)
api_router.include_router(auth.router)
api_router.include_router(sites.router)
api_router.include_router(batches.router)
api_router.include_router(blocks.router)
api_router.include_router(buyers_orders.router)
api_router.include_router(edge.router)
api_router.include_router(dashboard.router)
api_router.include_router(site_iot.router)
api_router.include_router(public.router)
api_router.include_router(hub_events.router)
