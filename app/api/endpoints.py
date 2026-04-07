from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db, verify_api_key
from app.db.models import Payment
from app.schemas.payment import PaymentCreate, PaymentResponse
from app.services.payment_service import IdempotencyCollisionError, create_payment_logic

router = APIRouter(dependencies=[Depends(verify_api_key)])


@router.post(
    "/payments", status_code=status.HTTP_202_ACCEPTED, response_model=PaymentResponse
)
async def create_payment(
    payment_in: PaymentCreate,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
):
    try:
        payment = await create_payment_logic(payment_in, idempotency_key, db)
        return payment
    except IdempotencyCollisionError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        )
