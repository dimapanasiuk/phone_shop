from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from api.v1.schemas.order import CheckoutRequest, OrderRead
from auth.dependencies import CurrentUser
from db.session import get_db
from services.order_service import OrderService
from utils.exceptions import AppError

router = APIRouter(prefix="/orders", tags=["orders"])


def require_idempotency_key(
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> str:
    if idempotency_key is None or not idempotency_key.strip():
        raise AppError(
            "Idempotency-Key header is required",
            status_code=422,
            code="validation_error",
        )
    key = idempotency_key.strip()
    if len(key) > 128:
        raise AppError(
            "Idempotency-Key is too long",
            status_code=422,
            code="validation_error",
        )
    return key


@router.post("", status_code=201)
async def checkout(
    payload: CheckoutRequest,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str, Depends(require_idempotency_key)],
) -> JSONResponse:
    status_code, body = await OrderService(session).checkout(
        user=current_user,
        payload=payload,
        idempotency_key=idempotency_key,
        method=request.method,
        path=request.url.path,
    )
    return JSONResponse(status_code=status_code, content=body)


@router.get("", response_model=list[OrderRead])
async def list_orders(
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> list[OrderRead]:
    orders = await OrderService(session).list_own_orders(current_user.id)
    return [OrderRead.model_validate(order) for order in orders]


@router.get("/{order_id}", response_model=OrderRead)
async def get_order(
    order_id: UUID,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> OrderRead:
    order = await OrderService(session).get_own_order(current_user.id, order_id)
    return OrderRead.model_validate(order)


@router.post("/{order_id}/pay")
async def pay_order(
    order_id: UUID,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str, Depends(require_idempotency_key)],
) -> JSONResponse:
    status_code, body = await OrderService(session).pay(
        user=current_user,
        order_id=order_id,
        idempotency_key=idempotency_key,
        method=request.method,
        path=request.url.path,
    )
    return JSONResponse(status_code=status_code, content=body)


@router.post("/{order_id}/cancel", response_model=OrderRead)
async def cancel_order(
    order_id: UUID,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> OrderRead:
    order = await OrderService(session).cancel(current_user, order_id)
    return OrderRead.model_validate(order)
