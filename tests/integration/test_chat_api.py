import uuid
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.auth.schemas import AuthenticatedUser
from app.db.session import get_db
from app.main import app
from app.rag.schemas import Citation


client = TestClient(app)


USER_ID = uuid.UUID(
    "11111111-1111-1111-1111-111111111111"
)

TENANT_ID = uuid.UUID(
    "00000000-0000-0000-0000-000000000001"
)


CURRENT_USER = AuthenticatedUser(
    user_id=USER_ID,
    tenant_id=TENANT_ID,
    email="test@example.com",
    is_admin=False,
)


async def override_get_current_user() -> AuthenticatedUser:
    return CURRENT_USER


async def override_get_db():
    yield None


app.dependency_overrides[
    get_current_user
] = override_get_current_user

app.dependency_overrides[
    get_db
] = override_get_db


def make_citation(
    document_name: str,
) -> Citation:

    return Citation(
        document_id=uuid.uuid4(),
        document_name=document_name,
        chunk_id=uuid.uuid4(),
        page_number=1,
        vector_distance=0.15,
        lexical_score=0.8,
        rrf_score=0.03,
        rerank_score=0.95,
    )


def test_chat_returns_answer_and_citations() -> None:

    citation = make_citation(
        "02_Support_SLA_Policy.pdf"
    )

    mock_answer = AsyncMock(
        return_value=(
            "The P1 response target is "
            "30 minutes [Evidence 1].",
            [citation],
        )
    )

    with patch(
        "app.api.routes.chat.RAGService"
    ) as mock_service_class:

        mock_service = (
            mock_service_class.return_value
        )

        mock_service.answer = mock_answer

        response = client.post(
            "/chat",
            params={
                "question": (
                    "What is the P1 support "
                    "response target?"
                )
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert (
        data["answer"]
        == (
            "The P1 response target is "
            "30 minutes [Evidence 1]."
        )
    )

    assert len(
        data["citations"]
    ) == 1

    returned_citation = (
        data["citations"][0]
    )

    assert (
        returned_citation["document_name"]
        == "02_Support_SLA_Policy.pdf"
    )

    assert (
        returned_citation["page_number"]
        == 1
    )

    assert (
        returned_citation[
            "vector_distance"
        ]
        == 0.15
    )

    assert (
        returned_citation[
            "lexical_score"
        ]
        == 0.8
    )

    assert (
        returned_citation["rrf_score"]
        == 0.03
    )

    assert (
        returned_citation[
            "rerank_score"
        ]
        == 0.95
    )

    mock_answer.assert_awaited_once_with(
        question=(
            "What is the P1 support "
            "response target?"
        ),
        tenant_id=TENANT_ID,
    )


def test_chat_supports_multiple_citations() -> None:

    citation_one = make_citation(
        "02_Support_SLA_Policy.pdf"
    )

    citation_two = make_citation(
        "03_Employee_Travel_Policy.pdf"
    )

    mock_answer = AsyncMock(
        return_value=(
            (
                "The P1 response target is "
                "30 minutes [Evidence 1]. "
                "The domestic meal allowance "
                "is INR 900 per travel day "
                "[Evidence 2]."
            ),
            [
                citation_one,
                citation_two,
            ],
        )
    )

    with patch(
        "app.api.routes.chat.RAGService"
    ) as mock_service_class:

        mock_service = (
            mock_service_class.return_value
        )

        mock_service.answer = mock_answer

        response = client.post(
            "/chat",
            params={
                "question": (
                    "What is the P1 support "
                    "response target and what "
                    "is the domestic meal "
                    "allowance?"
                )
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert len(
        data["citations"]
    ) == 2

    document_names = {
        citation["document_name"]
        for citation in data["citations"]
    }

    assert (
        document_names
        == {
            "02_Support_SLA_Policy.pdf",
            "03_Employee_Travel_Policy.pdf",
        }
    )


def test_chat_with_empty_question() -> None:

    response = client.post(
        "/chat",
        params={
            "question": ""
        },
    )

    assert response.status_code == 422


def test_chat_missing_question() -> None:

    response = client.post(
        "/chat"
    )

    assert response.status_code == 422


def test_chat_rejects_tenant_id_from_client() -> None:

    mock_answer = AsyncMock(
        return_value=(
            "The P1 response target is "
            "30 minutes [Evidence 1].",
            [],
        )
    )

    client_tenant_id = uuid.uuid4()

    with patch(
        "app.api.routes.chat.RAGService"
    ) as mock_service_class:

        mock_service = (
            mock_service_class.return_value
        )

        mock_service.answer = mock_answer

        response = client.post(
            "/chat",
            params={
                "question": (
                    "What is the P1 response target?"
                )
            },
            json={
                "tenant_id": str(
                    client_tenant_id
                ),
            },
        )

    assert response.status_code == 200

    mock_answer.assert_awaited_once_with(
        question=(
            "What is the P1 response target?"
        ),
        tenant_id=TENANT_ID,
    )


def test_chat_uses_authenticated_tenant() -> None:

    mock_answer = AsyncMock(
        return_value=(
            "The P1 response target is "
            "30 minutes [Evidence 1].",
            [],
        )
    )

    with patch(
        "app.api.routes.chat.RAGService"
    ) as mock_service_class:

        mock_service = (
            mock_service_class.return_value
        )

        mock_service.answer = mock_answer

        response = client.post(
            "/chat",
            params={
                "question": (
                    "What is the P1 support "
                    "response target?"
                )
            },
        )

    assert response.status_code == 200

    mock_answer.assert_awaited_once_with(
        question=(
            "What is the P1 support "
            "response target?"
        ),
        tenant_id=TENANT_ID,
    )