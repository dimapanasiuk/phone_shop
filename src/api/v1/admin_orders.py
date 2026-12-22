from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.v1.schemas.order import OrderRead, OrderStatusUpdate
from auth.dependencies import CurrentAdmin
from db.session import get_db
from services.order_service import OrderService

router = APIRouter(prefix="/admin/orders", tags=["admin-orders"])


@router.get("", response_model=list[OrderRead])
async def list_orders(
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> list[OrderRead]:
    orders = await OrderService(session).list_admin_orders()
    return [OrderRead.model_validate(order) for order in orders]


@router.get("/{order_id}", response_model=OrderRead)
async def get_order(
    order_id: UUID,
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> OrderRead:
    order = await OrderService(session).get_admin_order(order_id)
    return OrderRead.model_validate(order)


@router.post("/{order_id}/status", response_model=OrderRead)
async def update_status(
    order_id: UUID,
    payload: OrderStatusUpdate,
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> OrderRead:
    order = await OrderService(session).update_status(order_id, payload.status)
    return OrderRead.model_validate(order)
