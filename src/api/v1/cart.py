from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.v1.schemas.cart import CartItemQuantityUpdate, CartItemWrite, CartRead
from auth.dependencies import CurrentUser
from db.session import get_db
from services.cart_service import CartService

router = APIRouter(prefix="/cart", tags=["cart"])


@router.get("", response_model=CartRead)
async def get_cart(
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> CartRead:
    return await CartService(session).get_cart(current_user.id)


@router.post("/items", response_model=CartRead)
async def add_item(
    payload: CartItemWrite,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> CartRead:
    return await CartService(session).add_item(
        current_user.id,
        payload.variant_id,
        payload.quantity,
    )


@router.patch("/items/{variant_id}", response_model=CartRead)
async def update_item(
    variant_id: UUID,
    payload: CartItemQuantityUpdate,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> CartRead:
    return await CartService(session).update_item(current_user.id, variant_id, payload.quantity)


@router.delete("/items/{variant_id}", response_model=CartRead)
async def remove_item(
    variant_id: UUID,
    current_user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> CartRead:
    return await CartService(session).remove_item(current_user.id, variant_id)
