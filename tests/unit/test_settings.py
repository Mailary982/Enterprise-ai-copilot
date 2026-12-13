import pytest
from pydantic import ValidationError

from app.config.settings import Settings


def make_settings(**overrides) -> Settings:
    """
    Create valid baseline settings for testing.

    Individual tests override only the setting they
    are trying to validate.
    """

    values = {
        "database_url": "postgresql://test",
        "gemini_api_key": "test-key",
        "jwt_secret_key": (
            "test-secret-key-that-is-long-enough-"
            "for-development-testing"
        ),
    }

    values.update(overrides)

    return Settings(**values)


def test_hybrid_retrieval_defaults() -> None:

    settings = make_settings()

    assert settings.rag_vector_candidates == 20

    assert settings.rag_lexical_candidates == 20

    assert settings.rag_final_top_k == 10

    assert settings.rag_rrf_k == 60


def test_valid_development_configuration() -> None:

    settings = make_settings(
        app_env="development",
        debug=True,
    )

    assert settings.app_env == "development"

    assert settings.debug is True


def test_valid_testing_configuration() -> None:

    settings = make_settings(
        app_env="testing",
        debug=True,
    )

    assert settings.app_env == "testing"

    assert settings.debug is True


def test_invalid_app_environment_is_rejected() -> None:

    with pytest.raises(
        ValidationError,
        match="APP_ENV must be one of",
    ):
        make_settings(
            app_env="staging",
        )


def test_invalid_log_level_is_rejected() -> None:

    with pytest.raises(
        ValidationError,
        match="LOG_LEVEL must be one of",
    ):
        make_settings(
            log_level="INVALID",
        )


def test_valid_log_levels_are_accepted() -> None:

    for level in (
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    ):
        settings = make_settings(
            log_level=level,
        )

        assert settings.log_level == level


def test_log_level_is_normalized() -> None:

    settings = make_settings(
        log_level="info",
    )

    assert settings.log_level == "INFO"


def test_unsupported_jwt_algorithm_is_rejected() -> None:

    with pytest.raises(
        ValidationError,
        match="JWT_ALGORITHM must be one of",
    ):
        make_settings(
            jwt_algorithm="RS256",
        )


def test_valid_jwt_algorithms_are_accepted() -> None:

    for algorithm in (
        "HS256",
        "HS384",
        "HS512",
    ):
        settings = make_settings(
            jwt_algorithm=algorithm,
        )

        assert (
            settings.jwt_algorithm
            == algorithm
        )


def test_short_jwt_secret_is_rejected() -> None:

    with pytest.raises(
        ValidationError,
        match="JWT_SECRET_KEY must contain at least",
    ):
        make_settings(
            jwt_secret_key="short-secret",
        )


def test_empty_gemini_api_key_is_rejected() -> None:

    with pytest.raises(
        ValidationError,
        match="GEMINI_API_KEY must not be empty",
    ):
        make_settings(
            gemini_api_key="",
        )


def test_empty_database_url_is_rejected() -> None:

    with pytest.raises(
        ValidationError,
        match="DATABASE_URL must not be empty",
    ):
        make_settings(
            database_url="",
        )


def test_non_postgresql_database_url_is_rejected() -> None:

    with pytest.raises(
        ValidationError,
        match="DATABASE_URL must use PostgreSQL",
    ):
        make_settings(
            database_url="sqlite:///test.db",
        )


def test_production_debug_mode_is_rejected() -> None:

    settings = make_settings(
        app_env="production",
        debug=True,
        jwt_secret_key=(
            "production-secret-key-that-is-"
            "definitely-long-enough-for-testing-"
            "1234567890"
        ),
    )

    with pytest.raises(
        ValueError,
        match="DEBUG must be false in production",
    ):
        Settings.validate_production_config(
            settings
        )


def test_production_requires_longer_jwt_secret() -> None:

    settings = make_settings(
        app_env="production",
        debug=False,
        jwt_secret_key=(
            "development-secret-that-is-long-enough"
        ),
    )

    with pytest.raises(
        ValueError,
        match="JWT_SECRET_KEY must contain at least",
    ):
        Settings.validate_production_config(
            settings
        )


def test_production_debug_log_level_is_rejected() -> None:

    settings = make_settings(
        app_env="production",
        debug=False,
        log_level="DEBUG",
        jwt_secret_key=(
            "production-secret-key-that-is-"
            "definitely-long-enough-for-testing-"
            "1234567890"
        ),
    )

    with pytest.raises(
        ValueError,
        match="LOG_LEVEL=DEBUG is not allowed",
    ):
        Settings.validate_production_config(
            settings
        )


def test_valid_production_configuration() -> None:

    settings = make_settings(
        app_env="production",
        debug=False,
        log_level="INFO",
        jwt_secret_key=(
            "production-secret-key-that-is-"
            "definitely-long-enough-for-testing-"
            "1234567890"
        ),
    )

    validated = (
        Settings.validate_production_config(
            settings
        )
    )

    assert validated is settings

    assert validated.app_env == "production"

    assert validated.debug is False

    assert validated.log_level == "INFO"