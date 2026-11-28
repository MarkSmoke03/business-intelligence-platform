from fastapi import APIRouter, Response

from app.api.deps import CurrentBusiness, CurrentUser, DbSession, Period, Today
from app.schemas.common import ApiModel
from app.services import reports as svc

router = APIRouter(tags=["reports"])


class ReportOut(ApiModel):
    key: str
    title: str
    description: str
    uses_period: bool


@router.get("/reports", response_model=list[ReportOut], summary="Available reports")
def list_reports(_: CurrentUser) -> list[ReportOut]:
    return [
        ReportOut(key=r.key, title=r.title, description=r.description, uses_period=r.uses_period)
        for r in svc.REPORTS.values()
    ]


@router.get(
    "/businesses/{business_id}/reports/{report_key}.csv",
    summary="Download a report as CSV",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}},
)
def download_report(
    report_key: str,
    session: DbSession,
    business: CurrentBusiness,
    period: Period,
    today: Today,
) -> Response:
    context = svc.ReportContext(session, business.id, period.period, period.preset, today)
    filename, body = svc.render(report_key, context)
    return Response(
        content=body.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
