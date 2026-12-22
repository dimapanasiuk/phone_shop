from fastapi import APIRouter

from api.v1 import admin_catalog, admin_orders, auth, cart, catalog, health, orders

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router)
api_v1_router.include_router(catalog.router)
api_v1_router.include_router(cart.router)
api_v1_router.include_router(orders.router)
api_v1_router.include_router(admin_catalog.router)
api_v1_router.include_router(admin_orders.router)

health_router = health.router
