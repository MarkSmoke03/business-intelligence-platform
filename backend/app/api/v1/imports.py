import uuid
from typing import Annotated

from fastapi import APIRouter, File, Response, UploadFile, status

from app.api.deps import CurrentBusiness, DbSession, Today, get_demo_user
from app.schemas.imports import (
    DataImportDetail,
    DataImportSummary,
    ImportTargetOut,
    ValidateImportIn,
)
from app.services import imports as svc

router = APIRouter(tags=["imports"])
PREFIX = "/businesses/{business_id}/imports"


@router.get("/import-targets", response_model=list[ImportTargetOut], summary="Import schemas")
def import_targets() -> list[ImportTargetOut]:
    """The record types that can be imported and the fields each one expects."""
    return svc.list_targets()


@router.post(
    PREFIX,
    response_model=DataImportDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a file",
    description="Stores the file, parses it and profiles its columns. A file that cannot be "
    "parsed is still recorded (status `failed`) so the problem is visible in import history.",
)
async def upload(
    session: DbSession,
    business: CurrentBusiness,
    file: Annotated[UploadFile, File(description="CSV file")],
) -> DataImportDetail:
    content = await file.read()
    user = get_demo_user(session, business)
    record = svc.create_import(session, business, user, file.filename or "upload.csv", content)
    return svc.to_detail(session, record)


@router.get(PREFIX, response_model=list[DataImportSummary], summary="Import history")
def list_imports(session: DbSession, business: CurrentBusiness) -> list[DataImportSummary]:
    return [DataImportSummary.model_validate(r) for r in svc.list_imports(session, business.id)]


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
) -> DataImportDetail:
    record = svc.get_import(session, business.id, import_id)
    record = svc.validate_import(
        session, business, record, body.target_entity, body.column_mapping, today
    )
    return svc.to_detail(session, record)


@router.delete(
    f"{PREFIX}/{{import_id}}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an import"
)
def delete_import(session: DbSession, business: CurrentBusiness, import_id: uuid.UUID) -> Response:
    svc.delete_import(session, svc.get_import(session, business.id, import_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
