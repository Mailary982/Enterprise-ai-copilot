from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


class Settings(BaseSettings):

    app_name: str = (
        "enterprise-ai-copilot"
    )

    app_env: str = (
        "development"
    )

    debug: bool = True

    # -----------------------------------------
    # Database
    # -----------------------------------------

    database_url: str

    database_pool_size: int = Field(
        default=5,
        gt=0,
    )

    database_max_overflow: int = Field(
        default=10,
        ge=0,
    )

    database_pool_timeout: int = Field(
        default=30,
        gt=0,
    )

    database_pool_recycle: int = Field(
        default=1800,
        gt=0,
    )

    # -----------------------------------------
    # Logging
    # -----------------------------------------

    log_level: str = "INFO"

    # -----------------------------------------
    # Gemini
    # -----------------------------------------

    gemini_api_key: str

    gemini_model: str = (
        "gemini-3.6-flash"
    )

    gemini_embedding_model: str = (
        "gemini-embedding-001"
    )

    gemini_embedding_dimension: int = Field(
        default=768,
        gt=0,
    )

    # -----------------------------------------
    # RAG configuration
    # -----------------------------------------

    rag_top_k: int = Field(
        default=5,
        gt=0,
    )

    rag_max_cosine_distance: float = Field(
        default=0.35,
        gt=0,
    )

    rag_max_context_chunks: int = Field(
        default=5,
        gt=0,
    )

    # -----------------------------------------
    # Hybrid retrieval
    # -----------------------------------------

    rag_vector_candidates: int = Field(
        default=20,
        gt=0,
    )

    rag_lexical_candidates: int = Field(
        default=20,
        gt=0,
    )

    rag_final_top_k: int = Field(
        default=10,
        gt=0,
    )

    rag_rrf_k: int = Field(
        default=60,
        gt=0,
    )

    # -----------------------------------------
    # Reranking
    # -----------------------------------------

    rag_rerank_top_k: int = Field(
        default=5,
        gt=0,
    )

    # -----------------------------------------
    # Document limits
    # -----------------------------------------

    max_document_size_mb: int = Field(
        default=10,
        gt=0,
    )

    # -----------------------------------------
    # JWT authentication
    # -----------------------------------------

    jwt_secret_key: str

    jwt_algorithm: str = "HS256"

    jwt_access_token_expire_minutes: int = Field(
        default=60,
        gt=0,
    )

    # -----------------------------------------
    # Object storage
    # -----------------------------------------

    storage_backend: str = "local"

    local_storage_path: str = "data/uploads"

    s3_bucket: str | None = None

    s3_region: str = "us-east-1"

    s3_endpoint_url: str | None = None

    s3_prefix: str = "tenants"

    # -----------------------------------------
    # Redis cache and state
    # -----------------------------------------

    redis_url: str | None = None

    cache_ttl_seconds: int = Field(
        default=300,
        gt=0,
    )

    # -----------------------------------------
    # Agent orchestration and tool safety
    # -----------------------------------------

    agent_max_iterations: int = Field(
        default=6,
        gt=0,
    )

    agent_max_retries: int = Field(
        default=2,
        ge=0,
    )

    sql_query_timeout_seconds: int = Field(
        default=5,
        gt=0,
    )

    sql_max_rows: int = Field(
        default=100,
        gt=0,
    )

    # -----------------------------------------
    # Observability and cost estimation
    # -----------------------------------------

    gemini_input_cost_per_1m: float = Field(
        default=0.15,
        ge=0.0,
    )

    gemini_output_cost_per_1m: float = Field(
        default=0.60,
        ge=0.0,
    )

    # -----------------------------------------
    # Pydantic Settings configuration
    # -----------------------------------------

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # -----------------------------------------
    # Field validators
    # -----------------------------------------

    @field_validator("app_name")
    @classmethod
    def validate_app_name(
        cls,
        value: str,
    ) -> str:

        value = value.strip()

        if not value:
            raise ValueError(
                "APP_NAME must not be empty."
            )

        return value

    @field_validator("app_env")
    @classmethod
    def validate_app_env(
        cls,
        value: str,
    ) -> str:

        value = value.strip().lower()

        allowed = {
            "development",
            "testing",
            "production",
        }

        if value not in allowed:

            raise ValueError(
                "APP_ENV must be one of: "
                "development, testing, production."
            )

        return value

    @field_validator("log_level")
    @classmethod
    def validate_log_level(
        cls,
        value: str,
    ) -> str:

        value = value.strip().upper()

        allowed = {
            "DEBUG",
            "INFO",
            "WARNING",
            "ERROR",
            "CRITICAL",
        }

        if value not in allowed:

            raise ValueError(
                "LOG_LEVEL must be one of: "
                "DEBUG, INFO, WARNING, ERROR, CRITICAL."
            )

        return value

    @field_validator("jwt_algorithm")
    @classmethod
    def validate_jwt_algorithm(
        cls,
        value: str,
    ) -> str:

        value = value.strip()

        allowed = {
            "HS256",
            "HS384",
            "HS512",
        }

        if value not in allowed:

            raise ValueError(
                "JWT_ALGORITHM must be one of: "
                "HS256, HS384, HS512."
            )

        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret_key(
        cls,
        value: str,
    ) -> str:

        value = value.strip()

        if len(value) < 32:

            raise ValueError(
                "JWT_SECRET_KEY must contain at least "
                "32 characters."
            )

        return value

    @field_validator("gemini_api_key")
    @classmethod
    def validate_gemini_api_key(
        cls,
        value: str,
    ) -> str:

        value = value.strip()

        if not value:

            raise ValueError(
                "GEMINI_API_KEY must not be empty."
            )

        return value

    @field_validator("gemini_model")
    @classmethod
    def validate_gemini_model(
        cls,
        value: str,
    ) -> str:

        value = value.strip()

        if not value:

            raise ValueError(
                "GEMINI_MODEL must not be empty."
            )

        return value

    @field_validator("gemini_embedding_model")
    @classmethod
    def validate_gemini_embedding_model(
        cls,
        value: str,
    ) -> str:

        value = value.strip()

        if not value:

            raise ValueError(
                "GEMINI_EMBEDDING_MODEL "
                "must not be empty."
            )

        return value

    @field_validator("database_url")
    @classmethod
    def validate_database_url(
        cls,
        value: str,
    ) -> str:

        value = value.strip()

        if not value:

            raise ValueError(
                "DATABASE_URL must not be empty."
            )

        if not value.startswith(
            "postgresql"
        ):

            raise ValueError(
                "DATABASE_URL must use PostgreSQL."
            )

        return value

    # -----------------------------------------
    # Production configuration validation
    # -----------------------------------------

    @classmethod
    def validate_production_config(
        cls,
        values: "Settings",
    ) -> "Settings":

        if values.app_env == "production":

            if values.debug:

                raise ValueError(
                    "DEBUG must be false in production."
                )

            if len(
                values.jwt_secret_key
            ) < 64:

                raise ValueError(
                    "JWT_SECRET_KEY must contain at least "
                    "64 characters in production."
                )

            if values.log_level == "DEBUG":

                raise ValueError(
                    "LOG_LEVEL=DEBUG is not allowed "
                    "in production."
                )

        return values

    # -----------------------------------------
    # Database pool configuration validation
    # -----------------------------------------

    @classmethod
    def validate_database_pool_config(
        cls,
        values: "Settings",
    ) -> "Settings":

        if (
            values.database_max_overflow
            < 0
        ):

            raise ValueError(
                "DATABASE_MAX_OVERFLOW must be "
                "greater than or equal to zero."
            )

        if (
            values.database_pool_timeout
            <= 0
        ):

            raise ValueError(
                "DATABASE_POOL_TIMEOUT must be "
                "greater than zero."
            )

        if (
            values.database_pool_recycle
            <= 0
        ):

            raise ValueError(
                "DATABASE_POOL_RECYCLE must be "
                "greater than zero."
            )

        return values


@lru_cache
def get_settings() -> Settings:

    settings = Settings()

    settings = (
        Settings.validate_production_config(
            settings
        )
    )

    return (
        Settings.validate_database_pool_config(
            settings
        )
    )