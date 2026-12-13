import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.auth.dependencies import get_current_user
from app.auth.schemas import AuthenticatedUser
from app.db.session import get_db
from app.main import app
from app.models.document import (
    Document,
    DocumentStatus,
)


TENANT_A = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)

TENANT_B = uuid.UUID(
    "00000000-0000-0000-0000-000000000002"
)

USER_A = uuid.UUID(
    "00000000-0000-0000-0000-000000000011"
)


HELLO_WORLD_CHECKSUM = (
    "b94d27b9934d3e08"
    "a52e52d7da7dabfac"
    "484efe37a5380ee908"
    "8f7ace2efcde9"
)


DUPLICATE_CONSTRAINT_NAME = (
    "uq_documents_tenant_checksum"
)


class FakeAsyncSession:
    """
    Database object used only to satisfy FastAPI dependency
    resolution.

    These tests mock DocumentRepository, so the fake session
    must never reach PostgreSQL.
    """

    async def rollback(self) -> None:
        """
        Match the AsyncSession API used by the documents route.
        """

        return None


async def override_get_db():
    yield FakeAsyncSession()


def make_user() -> AuthenticatedUser:
    return AuthenticatedUser(
        user_id=USER_A,
        tenant_id=TENANT_A,
        email="test@example.com",
        is_admin=False,
    )


def make_document(
    *,
    document_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID = TENANT_A,
    name: str = "test.txt",
    status: DocumentStatus = DocumentStatus.UPLOADED,
    checksum: str = HELLO_WORLD_CHECKSUM,
    storage_uri: str = "data/uploads/storage/test.txt",
) -> Document:

    now = datetime.now(
        timezone.utc
    )

    return Document(
        id=document_id or uuid.uuid4(),
        tenant_id=tenant_id,
        name=name,
        version=1,
        storage_uri=storage_uri,
        status=status,
        checksum=checksum,
        content_type="text/plain",
        file_size=len(
            b"hello world"
        ),
        created_by=USER_A,
        created_at=now,
        updated_at=now,
    )


def make_postgres_integrity_error(
    constraint_name: str,
) -> IntegrityError:
    """
    Create an IntegrityError that resembles the important
    attributes exposed by a PostgreSQL unique-constraint error.
    """

    original_error = MagicMock()

    original_error.constraint_name = (
        constraint_name
    )

    original_error.__str__ = MagicMock(
        return_value=(
            f'duplicate key value violates '
            f'unique constraint '
            f'"{constraint_name}"'
        )
    )

    return IntegrityError(
        "duplicate",
        {},
        original_error,
    )


@pytest.fixture()
def client():
    """
    Create a completely isolated TestClient.

    Clear every dependency override before installing the
    overrides required by the current test.
    """

    app.dependency_overrides.clear()

    app.dependency_overrides[
        get_db
    ] = override_get_db

    try:

        with TestClient(
            app,
            raise_server_exceptions=False,
        ) as test_client:

            yield test_client

    finally:

        app.dependency_overrides.clear()


def test_documents_require_authentication(
    client,
) -> None:

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:

        response = client.get(
            "/documents"
        )

        assert (
            response.status_code
            == 401
        )

        repository_class.assert_not_called()


def test_list_documents_uses_authenticated_tenant(
    client,
) -> None:

    app.dependency_overrides[
        get_current_user
    ] = make_user

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:

        repository = (
            repository_class.return_value
        )

        repository.list_by_tenant = AsyncMock(
            return_value=[]
        )

        response = client.get(
            "/documents"
        )

        assert (
            response.status_code
            == 200
        )

        repository.list_by_tenant.assert_awaited_once()

        call = (
            repository.list_by_tenant.await_args
        )

        assert (
            call.kwargs["tenant_id"]
            == TENANT_A
        )

        assert (
            call.kwargs["offset"]
            == 0
        )

        assert (
            call.kwargs["limit"]
            == 20
        )


def test_list_documents_cannot_use_client_tenant_id(
    client,
) -> None:

    app.dependency_overrides[
        get_current_user
    ] = make_user

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:

        repository = (
            repository_class.return_value
        )

        repository.list_by_tenant = AsyncMock(
            return_value=[]
        )

        response = client.get(
            "/documents",
            params={
                "tenant_id": str(
                    TENANT_B
                )
            },
        )

        assert (
            response.status_code
            == 200
        )

        call = (
            repository.list_by_tenant.await_args
        )

        assert (
            call.kwargs["tenant_id"]
            == TENANT_A
        )

        assert (
            call.kwargs["tenant_id"]
            != TENANT_B
        )


def test_get_document_uses_authenticated_tenant(
    client,
) -> None:

    document_id = uuid.uuid4()

    app.dependency_overrides[
        get_current_user
    ] = make_user

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:

        repository = (
            repository_class.return_value
        )

        repository.get_by_id = AsyncMock(
            return_value=None
        )

        response = client.get(
            f"/documents/{document_id}"
        )

        assert (
            response.status_code
            == 404
        )

        repository.get_by_id.assert_awaited_once()

        call = (
            repository.get_by_id.await_args
        )

        assert (
            call.kwargs["document_id"]
            == document_id
        )

        assert (
            call.kwargs["tenant_id"]
            == TENANT_A
        )


def test_get_document_does_not_use_other_tenant(
    client,
) -> None:

    document_id = uuid.uuid4()

    app.dependency_overrides[
        get_current_user
    ] = make_user

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:

        repository = (
            repository_class.return_value
        )

        repository.get_by_id = AsyncMock(
            return_value=None
        )

        response = client.get(
            f"/documents/{document_id}",
            params={
                "tenant_id": str(
                    TENANT_B
                )
            },
        )

        assert (
            response.status_code
            == 404
        )

        call = (
            repository.get_by_id.await_args
        )

        assert (
            call.kwargs["tenant_id"]
            == TENANT_A
        )

        assert (
            call.kwargs["tenant_id"]
            != TENANT_B
        )


def test_duplicate_document_returns_409(
    client,
) -> None:

    app.dependency_overrides[
        get_current_user
    ] = make_user

    existing_document = make_document()

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:

        repository = (
            repository_class.return_value
        )

        repository.get_by_checksum = AsyncMock(
            return_value=existing_document
        )

        with patch(
            "app.api.routes.documents.storage"
        ) as mock_storage:

            response = client.post(
                "/documents",
                files={
                    "file": (
                        "test.txt",
                        b"hello world",
                        "text/plain",
                    )
                },
            )

            assert (
                response.status_code
                == 409
            )

            assert (
                response.json()["detail"]
                == (
                    "A document with the same "
                    "content already exists."
                )
            )

            repository.get_by_checksum.assert_awaited_once()

            call = (
                repository.get_by_checksum.await_args
            )

            assert (
                call.kwargs["tenant_id"]
                == TENANT_A
            )

            assert (
                call.kwargs["checksum"]
                == HELLO_WORLD_CHECKSUM
            )

            mock_storage.save.assert_not_called()

            repository.create.assert_not_called()


def test_new_document_is_saved(
    client,
) -> None:

    app.dependency_overrides[
        get_current_user
    ] = make_user

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:

        repository = (
            repository_class.return_value
        )

        repository.get_by_checksum = AsyncMock(
            return_value=None
        )

        document = make_document()

        repository.create = AsyncMock(
            return_value=document
        )

        with patch(
            "app.api.routes.documents.storage"
        ) as mock_storage:

            mock_storage.save = AsyncMock(
                return_value=(
                    "data/uploads/"
                    "storage/test.txt"
                )
            )

            response = client.post(
                "/documents",
                files={
                    "file": (
                        "test.txt",
                        b"hello world",
                        "text/plain",
                    )
                },
            )

            assert (
                response.status_code
                == 201
            )

            body = response.json()

            assert (
                body["id"]
                == str(document.id)
            )

            assert (
                body["tenant_id"]
                == str(TENANT_A)
            )

            assert (
                body["name"]
                == "test.txt"
            )

            assert (
                body["status"]
                == "uploaded"
            )

            assert (
                body["content_type"]
                == "text/plain"
            )

            repository.get_by_checksum.assert_awaited_once()

            checksum_call = (
                repository
                .get_by_checksum
                .await_args
            )

            assert (
                checksum_call.kwargs[
                    "tenant_id"
                ]
                == TENANT_A
            )

            assert (
                checksum_call.kwargs[
                    "checksum"
                ]
                == HELLO_WORLD_CHECKSUM
            )

            mock_storage.save.assert_awaited_once()

            repository.create.assert_awaited_once()


def test_database_duplicate_is_converted_to_409_and_storage_is_cleaned(
    client,
) -> None:

    app.dependency_overrides[
        get_current_user
    ] = make_user

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:

        repository = (
            repository_class.return_value
        )

        repository.get_by_checksum = AsyncMock(
            return_value=None
        )

        repository.create = AsyncMock(
            side_effect=make_postgres_integrity_error(
                DUPLICATE_CONSTRAINT_NAME
            )
        )

        with patch(
            "app.api.routes.documents.storage"
        ) as mock_storage:

            mock_storage.save = AsyncMock(
                return_value=(
                    "data/uploads/"
                    "storage/test.txt"
                )
            )

            mock_storage.delete = AsyncMock()

            response = client.post(
                "/documents",
                files={
                    "file": (
                        "test.txt",
                        b"hello world",
                        "text/plain",
                    )
                },
            )

            assert (
                response.status_code
                == 409
            )

            assert (
                response.json()["detail"]
                == (
                    "A document with the same "
                    "content already exists."
                )
            )

            mock_storage.save.assert_awaited_once()

            mock_storage.delete.assert_awaited_once()


def test_unrelated_integrity_error_is_not_converted_to_409(
    client,
) -> None:

    app.dependency_overrides[
        get_current_user
    ] = make_user

    unrelated_constraint = (
        "some_other_constraint"
    )

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:

        repository = (
            repository_class.return_value
        )

        repository.get_by_checksum = AsyncMock(
            return_value=None
        )

        repository.create = AsyncMock(
            side_effect=make_postgres_integrity_error(
                unrelated_constraint
            )
        )

        with patch(
            "app.api.routes.documents.storage"
        ) as mock_storage:

            mock_storage.save = AsyncMock(
                return_value=(
                    "data/uploads/"
                    "storage/test.txt"
                )
            )

            mock_storage.delete = AsyncMock()

            response = client.post(
                "/documents",
                files={
                    "file": (
                        "test.txt",
                        b"hello world",
                        "text/plain",
                    )
                },
            )

            assert (
                response.status_code
                == 500
            )

            mock_storage.save.assert_awaited_once()

            mock_storage.delete.assert_awaited_once()


def test_duplicate_check_is_tenant_specific(
    client,
) -> None:

    app.dependency_overrides[
        get_current_user
    ] = make_user

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:

        repository = (
            repository_class.return_value
        )

        repository.get_by_checksum = AsyncMock(
            return_value=None
        )

        document = make_document(
            tenant_id=TENANT_A
        )

        repository.create = AsyncMock(
            return_value=document
        )

        with patch(
            "app.api.routes.documents.storage"
        ) as mock_storage:

            mock_storage.save = AsyncMock(
                return_value=(
                    "data/uploads/"
                    "tenant-a/test.txt"
                )
            )

            response = client.post(
                "/documents",
                files={
                    "file": (
                        "test.txt",
                        b"hello world",
                        "text/plain",
                    )
                },
            )

            assert (
                response.status_code
                == 201
            )

            call = (
                repository
                .get_by_checksum
                .await_args
            )

            assert (
                call.kwargs["tenant_id"]
                == TENANT_A
            )

            assert (
                call.kwargs["tenant_id"]
                != TENANT_B
            )


def test_delete_document_uses_authenticated_tenant_and_removes_storage(
    client,
) -> None:
    document_id = uuid.uuid4()

    app.dependency_overrides[
        get_current_user
    ] = make_user

    document = make_document(
        document_id=document_id,
        tenant_id=TENANT_A,
    )

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:
        repository = repository_class.return_value

        repository.get_by_id = AsyncMock(
            return_value=document
        )
        repository.delete_document = AsyncMock(
            return_value=document
        )

        with patch(
            "app.api.routes.documents.storage"
        ) as mock_storage:
            mock_storage.delete = AsyncMock()

            response = client.delete(
                f"/documents/{document_id}"
            )

            assert response.status_code == 204
            assert response.content == b""

            repository.get_by_id.assert_awaited_once_with(
                document_id=document_id,
                tenant_id=TENANT_A,
            )

            repository.delete_document.assert_awaited_once_with(
                document_id=document_id,
                tenant_id=TENANT_A,
            )

            mock_storage.delete.assert_awaited_once_with(
                document.storage_uri
            )


def test_delete_document_cannot_delete_other_tenant_document(
    client,
) -> None:
    document_id = uuid.uuid4()

    app.dependency_overrides[
        get_current_user
    ] = make_user

    with patch(
        "app.api.routes.documents.DocumentRepository"
    ) as repository_class:
        repository = repository_class.return_value
        repository.get_by_id = AsyncMock(
            return_value=None
        )

        with patch(
            "app.api.routes.documents.storage"
        ) as mock_storage:
            response = client.delete(
                f"/documents/{document_id}",
                params={
                    "tenant_id": str(TENANT_B)
                },
            )

            assert response.status_code == 404

            call = repository.get_by_id.await_args

            assert call.kwargs["tenant_id"] == TENANT_A
            assert call.kwargs["tenant_id"] != TENANT_B

            repository.delete_document.assert_not_called()
            mock_storage.delete.assert_not_called()


def test_unsupported_extension_returns_400(
    client,
) -> None:

    app.dependency_overrides[
        get_current_user
    ] = make_user

    response = client.post(
        "/documents",
        files={
            "file": (
                "malware.exe",
                b"hello world",
                "text/plain",
            )
        },
    )

    assert (
        response.status_code
        == 400
    )

    assert (
        "Unsupported file extension"
        in response.json()["detail"]
    )


def test_empty_file_returns_400(
    client,
) -> None:

    app.dependency_overrides[
        get_current_user
    ] = make_user

    response = client.post(
        "/documents",
        files={
            "file": (
                "empty.txt",
                b"",
                "text/plain",
            )
        },
    )

    assert (
        response.status_code
        == 400
    )

    assert (
        response.json()["detail"]
        == "Uploaded file is empty."
    )


def test_invalid_pdf_returns_400(
    client,
) -> None:

    app.dependency_overrides[
        get_current_user
    ] = make_user

    response = client.post(
        "/documents",
        files={
            "file": (
                "document.pdf",
                b"this is not a pdf",
                "application/pdf",
            )
        },
    )

    assert (
        response.status_code
        == 400
    )

    assert (
        response.json()["detail"]
        == "Uploaded file is not a valid PDF."
    )