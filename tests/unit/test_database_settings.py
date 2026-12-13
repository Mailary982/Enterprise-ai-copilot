import pytest
from pydantic import ValidationError

from app.config.settings import Settings


def test_database_pool_defaults() -> None:

    settings = Settings(
        database_url="postgresql://test",
        gemini_api_key="test-key",
        jwt_secret_key=(
            "test-secret-key-that-is-long-enough-"
            "for-development-testing"
        ),
    )

    assert (
        settings.database_pool_size
        == 5
    )

    assert (
        settings.database_max_overflow
        == 10
    )

    assert (
        settings.database_pool_timeout
        == 30
    )

    assert (
        settings.database_pool_recycle
        == 1800
    )


def test_database_pool_size_must_be_positive() -> None:

    with pytest.raises(
        ValidationError
    ):

        Settings(
            database_url="postgresql://test",
            gemini_api_key="test-key",
            jwt_secret_key=(
                "test-secret-key-that-is-long-enough-"
                "for-development-testing"
            ),
            database_pool_size=0,
        )


def test_database_max_overflow_allows_zero() -> None:

    settings = Settings(
        database_url="postgresql://test",
        gemini_api_key="test-key",
        jwt_secret_key=(
            "test-secret-key-that-is-long-enough-"
            "for-development-testing"
        ),
        database_max_overflow=0,
    )

    assert (
        settings.database_max_overflow
        == 0
    )


def test_database_pool_timeout_must_be_positive() -> None:

    with pytest.raises(
        ValidationError
    ):

        Settings(
            database_url="postgresql://test",
            gemini_api_key="test-key",
            jwt_secret_key=(
                "test-secret-key-that-is-long-enough-"
                "for-development-testing"
            ),
            database_pool_timeout=0,
        )


def test_database_pool_recycle_must_be_positive() -> None:

    with pytest.raises(
        ValidationError
    ):

        Settings(
            database_url="postgresql://test",
            gemini_api_key="test-key",
            jwt_secret_key=(
                "test-secret-key-that-is-long-enough-"
                "for-development-testing"
            ),
            database_pool_recycle=0,
        )