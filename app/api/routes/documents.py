import uuid

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import (
    require_permission,
)
from app.auth.rbac import Permission
from app.auth.schemas import (
    AuthenticatedUser,
)
from app.db.session import get_db
from app.ingestion.storage.factory import (
    get_object_storage,
)
from app.models.document import (
    Document,
    DocumentStatus,
)
from app.repositories.document_repository import (
    DocumentRepository,
)
from app.schemas.document import (
    DocumentResponse,
)
from app.services.document_service import (
    DocumentService,
    DocumentValidationError,
)
from app.services.ingestion_service import (
    IngestionService,
)


router = APIRouter(
    prefix="/documents",
    tags=["documents"],
)


storage = get_object_storage()


# -------------------------------------------------------------
# Database constraint used to protect against duplicate
# document content inside the same tenant.
#
# This must match the UNIQUE constraint defined in the
# database/model migration.
# -------------------------------------------------------------

DOCUMENT_CHECKSUM_CONSTRAINT = (
    "uq_documents_tenant_checksum"
)


def is_duplicate_document_integrity_error(
    exc: IntegrityError,
) -> bool:
    """
    Return True only when the IntegrityError was caused by
    the tenant + checksum uniqueness constraint.

    Other IntegrityErrors must NOT be converted into HTTP 409.
    """

    original_exception = exc.orig

    constraint_name = getattr(
        original_exception,
        "constraint_name",
        None,
    )

    if constraint_name is not None:

        return (
            constraint_name
            == DOCUMENT_CHECKSUM_CONSTRAINT
        )

    error_message = str(
        original_exception
    )

    return (
        DOCUMENT_CHECKSUM_CONSTRAINT
        in error_message
    )


@router.post(
    "",
    response_model=DocumentResponse,
    status_code=201,
)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(
        require_permission(Permission.DOCUMENTS_WRITE)
    ),
    db: AsyncSession = Depends(get_db),
) -> Document:

    # ---------------------------------------------------------
    # 1. Validate uploaded file and calculate checksum
    # ---------------------------------------------------------

    try:

        (
            data,
            checksum,
            filename,
        ) = await DocumentService.validate_upload(
            file
        )

    except DocumentValidationError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    # ---------------------------------------------------------
    # 2. Check whether this content already exists
    #    for the current tenant.
    # ---------------------------------------------------------

    repository = DocumentRepository(
        db
    )

    existing_document = (
        await repository.get_by_checksum(
            tenant_id=current_user.tenant_id,
            checksum=checksum,
        )
    )

    if existing_document is not None:

        raise HTTPException(
            status_code=409,
            detail=(
                "A document with the same "
                "content already exists."
            ),
        )

    # ---------------------------------------------------------
    # 3. Create document identity and storage location
    # ---------------------------------------------------------

    document_id = uuid.uuid4()

    storage_key = (
        f"{current_user.tenant_id}/"
        f"{document_id}/"
        f"{filename}"
    )

    # ---------------------------------------------------------
    # 4. Store uploaded file
    # ---------------------------------------------------------

    storage_uri = await storage.save(
        storage_key,
        data,
    )

    # ---------------------------------------------------------
    # 5. Create database record
    #
    # The database unique constraint protects us from
    # concurrent duplicate uploads.
    # ---------------------------------------------------------

    document = Document(
        id=document_id,
        tenant_id=current_user.tenant_id,
        name=filename,
        version=1,
        storage_uri=storage_uri,
        status=DocumentStatus.UPLOADED,
        checksum=checksum,
        content_type=(
            file.content_type
            or "application/octet-stream"
        ),
        file_size=len(data),
        created_by=current_user.user_id,
    )

    try:

        document = await repository.create(
            document
        )

    except IntegrityError as exc:

        await db.rollback()

        # -----------------------------------------------------
        # Only the document checksum uniqueness violation
        # represents a duplicate upload.
        # -----------------------------------------------------

        if is_duplicate_document_integrity_error(
            exc
        ):

            try:

                await storage.delete(
                    storage_uri
                )

            except Exception:

                # Never hide the original duplicate error
                # because storage cleanup failed.
                pass

            raise HTTPException(
                status_code=409,
                detail=(
                    "A document with the same "
                    "content already exists."
                ),
            ) from exc

        # -----------------------------------------------------
        # Any other IntegrityError is a genuine server-side
        # database failure.
        #
        # Storage must still be cleaned up before propagating
        # the original exception.
        # -----------------------------------------------------

        try:

            await storage.delete(
                storage_uri
            )

        except Exception:

            # Do not hide the original database exception.
            pass

        raise

    except Exception:

        await db.rollback()

        # Any unexpected database failure after storage
        # creation must also clean up the newly-created object.

        try:

            await storage.delete(
                storage_uri
            )

        except Exception:

            # Cleanup failure should not hide the original
            # database exception.
            pass

        raise

    # ---------------------------------------------------------
    # 6. Start asynchronous ingestion
    # ---------------------------------------------------------

    background_tasks.add_task(
        process_document_in_background,
        document_id,
        current_user.tenant_id,
    )

    return document


async def process_document_in_background(
    document_id: uuid.UUID,
    tenant_id: uuid.UUID,
) -> None:

    from app.db.session import (
        AsyncSessionLocal,
    )

    async with AsyncSessionLocal() as session:

        service = IngestionService(
            session=session,
            storage=storage,
        )

        try:

            await service.process(
                document_id=document_id,
                tenant_id=tenant_id,
            )

        except Exception:

            # IngestionService is responsible for
            # recording the document as FAILED.
            return


@router.get(
    "",
    response_model=list[DocumentResponse],
)
async def list_documents(
    offset: int = Query(
        default=0,
        ge=0,
    ),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
    ),
    current_user: AuthenticatedUser = Depends(
        require_permission(Permission.DOCUMENTS_READ)
    ),
    db: AsyncSession = Depends(get_db),
) -> list[Document]:

    repository = DocumentRepository(
        db
    )

    return await repository.list_by_tenant(
        tenant_id=current_user.tenant_id,
        offset=offset,
        limit=limit,
    )


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
)
async def get_document(
    document_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(
        require_permission(Permission.DOCUMENTS_READ)
    ),
    db: AsyncSession = Depends(get_db),
) -> Document:

    repository = DocumentRepository(
        db
    )

    document = await repository.get_by_id(
        document_id=document_id,
        tenant_id=current_user.tenant_id,
    )

    if document is None:

        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    return document


@router.delete(
    "/{document_id}",
    status_code=204,
)
async def delete_document(
    document_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(
        require_permission(Permission.DOCUMENTS_DELETE)
    ),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Permanently delete a tenant-scoped document."""

    repository = DocumentRepository(db)

    document = await repository.get_by_id(
        document_id=document_id,
        tenant_id=current_user.tenant_id,
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    storage_uri = document.storage_uri

    deleted_document = await repository.delete_document(
        document_id=document_id,
        tenant_id=current_user.tenant_id,
    )

    if deleted_document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    try:
        await storage.delete(storage_uri)
    except Exception as exc:
        # The database deletion is already committed. Surface the
        # storage cleanup failure instead of claiming full success.
        raise HTTPException(
            status_code=500,
            detail=(
                "Document was deleted from the database, but the "
                "stored file could not be removed."
            ),
        ) from exc

    return None


@router.post(
    "/{document_id}/retry",
    response_model=DocumentResponse,
)
async def retry_document(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    current_user: AuthenticatedUser = Depends(
        require_permission(Permission.DOCUMENTS_WRITE)
    ),
    db: AsyncSession = Depends(get_db),
) -> Document:

    repository = DocumentRepository(
        db
    )

    document = await repository.get_by_id(
        document_id=document_id,
        tenant_id=current_user.tenant_id,
    )

    if document is None:

        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    if (
        document.status
        != DocumentStatus.FAILED
    ):

        raise HTTPException(
            status_code=400,
            detail=(
                "Only failed documents "
                "can be retried."
            ),
        )

    background_tasks.add_task(
        process_document_in_background,
        document.id,
        current_user.tenant_id,
    )

    return document