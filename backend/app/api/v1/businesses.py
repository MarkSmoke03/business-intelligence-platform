from fastapi import APIRouter

from app.api.deps import Admin, CurrentBusiness, CurrentUser, DbSession
from app.models import Business
from app.schemas.business import BusinessOut, BusinessUpdateIn

router = APIRouter(prefix="/businesses", tags=["businesses"])


@router.get("", response_model=list[BusinessOut], summary="Businesses you can access")
def list_businesses(session: DbSession, user: CurrentUser) -> list[Business]:
    business = session.get(Business, user.business_id)
    return [business] if business else []


@router.get("/{business_id}", response_model=BusinessOut, summary="Get a business")
def get_business(business: CurrentBusiness) -> Business:
    return business


@router.patch(
    "/{business_id}", response_model=BusinessOut, summary="Update business settings (owner only)"
)
def update_business(
    body: BusinessUpdateIn, business: CurrentBusiness, _: Admin, session: DbSession
) -> Business:
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(business, field, value)
    session.commit()
    session.refresh(business)
    return business
