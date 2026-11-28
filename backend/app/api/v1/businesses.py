from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import CurrentBusiness, DbSession, get_demo_user
from app.core.errors import NotFoundError
from app.models import Business
from app.schemas.business import BusinessOut, SessionOut, UserOut

router = APIRouter(prefix="/businesses", tags=["businesses"])


@router.get("", response_model=list[BusinessOut], summary="List businesses")
def list_businesses(session: DbSession) -> list[Business]:
    return list(session.scalars(select(Business).order_by(Business.name)))


@router.get("/{business_id}", response_model=BusinessOut, summary="Get a business")
def get_business(business: CurrentBusiness) -> Business:
    return business


@router.get(
    "/{business_id}/session",
    response_model=SessionOut,
    summary="Current user (demo mode)",
    description="Authentication is not implemented yet. This returns the business owner as a "
    "fixed demo user so the UI can display who is signed in.",
)
def current_session(session: DbSession, business: CurrentBusiness) -> SessionOut:
    user = get_demo_user(session, business)
    if user is None:
        raise NotFoundError("This business has no owner user.")
    return SessionOut(auth_mode="demo", user=UserOut.model_validate(user))
