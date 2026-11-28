from fastapi import APIRouter, Request, Response, status

from app.api.deps import Auth, DbSession
from app.schemas.auth import ChangePasswordIn, LoginIn, LoginOut, MeOut
from app.schemas.business import BusinessOut, UserOut
from app.services import auth as svc

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=LoginOut,
    summary="Sign in",
    description="Returns a session token. Repeated failures for one email are temporarily "
    "blocked (429). The error never reveals whether the email exists.",
)
def login(body: LoginIn, request: Request, session: DbSession) -> LoginOut:
    token, record, user = svc.login(
        session,
        body.email,
        body.password,
        user_agent=request.headers.get("user-agent"),
        ip=request.client.host if request.client else None,
    )
    return LoginOut(token=token, expires_at=record.expires_at, user=UserOut.model_validate(user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Sign out")
def logout(auth: Auth, session: DbSession) -> Response:
    svc.logout(session, auth.session)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=MeOut, summary="The signed-in user and their business")
def me(auth: Auth) -> MeOut:
    return MeOut(
        user=UserOut.model_validate(auth.user),
        business=BusinessOut.model_validate(auth.user.business),
        session_expires_at=auth.session.expires_at,
    )


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Change password",
    description="Signs out all of the user's other sessions.",
)
def change_password(body: ChangePasswordIn, auth: Auth, session: DbSession) -> Response:
    svc.change_password(session, auth.user, auth.session, body.current_password, body.new_password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
