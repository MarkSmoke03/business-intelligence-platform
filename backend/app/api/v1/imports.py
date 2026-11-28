import uuid
from typing import Annotated

from fastapi import APIRouter, File, Response, UploadFile, status

from app.api.deps import CurrentBusiness, CurrentUser, DbSession, Today, Writer
from app.schemas.imports import (
    DataImportDetail,
    DataImportSummary,
    ImportPlanOut,
    ImportTargetOut,
    PlanImportIn,
    ProcessImportIn,
    ValidateImportIn,
)
from app.services import imports as svc

router = APIRouter(tags=["imports"])
PREFIX = "/businesses/{business_id}/imports"


@router.get("/import-targets", response_model=list[ImportTargetOut], summary="Import schemas")
def import_targets(_: CurrentUser) -> list[ImportTargetOut]:
    """The record types that can be imported and the fields each one expects."""
    return svc.list_targets()


@router.post(
    PREFIX,
    response_model=DataImportDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a file",
    description="Accepts CSV or Excel (.xlsx, first sheet). Stores the file, parses it and "
    "profiles its columns. A file that cannot be "
    "parsed is still recorded (status `failed`) so the problem is visible in import history.",
)
async def upload(
    session: DbSession,
    business: CurrentBusiness,
    file: Annotated[UploadFile, File(description="CSV or .xlsx file")],
    user: Writer,
) -> DataImportDetail:
    content = await file.read()
    record = svc.create_import(session, business, user, file.filename or "upload.csv", content)
    return svc.to_detail(session, record)


@router.get(PREFIX, response_model=list[DataImportSummary], summary="Import history")
def list_imports(session: DbSession, business: CurrentBusiness) -> list[DataImportSummary]:
    return [svc.to_summary(r) for r in svc.list_imports(session, business.id)]


@router.get(f"{PREFIX}/{{import_id}}", response_model=DataImportDetail, summary="Import detail")
def get_import(
    session: DbSession, business: CurrentBusiness, import_id: uuid.UUID
) -> DataImportDetail:
    return svc.to_detail(session, svc.get_import(session, business.id, import_id))


@router.post(
    f"{PREFIX}/{{import_id}}/validate",
    response_model=DataImportDetail,
    summary="Map columns and validate",
    description="Validates every row against the chosen target using the given column "
    "mapping. Replaces any previous validation results. Does not write business data.",
)
def validate(
    session: DbSession,
    business: CurrentBusiness,
    import_id: uuid.UUID,
    body: ValidateImportIn,
    today: Today,
    _: Writer,
) -> DataImportDetail:
    record = svc.get_import(session, business.id, import_id)
    record = svc.validate_import(
        session, business, record, body.target_entity, body.column_mapping, today
    )
    return svc.to_detail(session, record)


@router.post(
    f"{PREFIX}/{{import_id}}/plan",
    response_model=ImportPlanOut,
    summary="Preview the outcome (dry run)",
    description="Re-validates the file and reports, row by row, what processing would do "
    "right now: create, update, leave unchanged, or skip as a duplicate. Writes nothing.",
)
def plan(
    session: DbSession,
    business: CurrentBusiness,
    import_id: uuid.UUID,
    body: PlanImportIn,
    today: Today,
) -> ImportPlanOut:
    record = svc.get_import(session, business.id, import_id)
    return svc.plan_import(session, business, record, body.duplicate_policy, today)


@router.post(
    f"{PREFIX}/{{import_id}}/process",
    response_model=DataImportDetail,
    summary="Process the import",
    description="Writes the valid rows into business records in a single transaction (all or "
    "nothing). If any rows failed validation, `skip_invalid_rows` must be true. An import can "
    "be processed only once.",
)
def process(
    session: DbSession,
    business: CurrentBusiness,
    import_id: uuid.UUID,
    body: ProcessImportIn,
    today: Today,
    _: Writer,
) -> DataImportDetail:
    record = svc.process_import(
        session, business, import_id, body.duplicate_policy, body.skip_invalid_rows, today
    )
    return svc.to_detail(session, record)


@router.delete(
    f"{PREFIX}/{{import_id}}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an import"
)
def delete_import(
    session: DbSession, business: CurrentBusiness, import_id: uuid.UUID, _: Writer
) -> Response:
    svc.delete_import(session, svc.get_import(session, business.id, import_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
