# LearnFlow AI - Shared Configuration
# Wave 0.6/0.8 compliant: Pydantic Settings with environment-driven config

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "LearnFlow AI"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = Field(default="development", description="development|staging|production")
    DEBUG: bool = Field(default=True, description="Enable debug mode")

    # API
    API_HOST: str = "0.0.0.0"  # nosec B104 - standard for containerized apps
    API_PORT: int = 8000
    API_WORKERS: int = 1
    API_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/learnflow",
        description="PostgreSQL async connection string",
    )
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_POOL_TIMEOUT: int = 30
    DATABASE_ECHO: bool = False

    # Redis
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0", description="Redis connection string"
    )
    REDIS_MAX_CONNECTIONS: int = 50

    # AWS
    AWS_REGION: str = Field(default="ap-south-1", description="AWS region (Mumbai)")
    AWS_ACCESS_KEY_ID: str | None = None
    AWS_SECRET_ACCESS_KEY: str | None = None

    # Cognito
    COGNITO_USER_POOL_ID: str | None = None
    COGNITO_CLIENT_ID: str | None = None
    COGNITO_CLIENT_SECRET: str | None = None
    COGNITO_REGION: str = Field(default="ap-south-1")
    COGNITO_JWKS_URL: str | None = None

    # Local development auth mode (LEARNFLOW-22).
    # Opt-in only: enables an in-process signup/login provider so the dev stack
    # works without AWS Cognito. Must never be enabled in production; startup
    # validation fails fast if it is (see validate_auth_configuration).
    AUTH_LOCAL_DEV_MODE: bool = Field(
        default=False, description="Enable local-development auth provider (default OFF)"
    )

    # JWT
    JWT_ALGORITHM: str = "RS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # Provider Selection
    # Independent selectors for generation and embedding providers
    LLM_PROVIDER: str = Field(
        default="ollama", description="Generation provider: ollama|openai|gemini"
    )
    EMBEDDING_PROVIDER: str = Field(
        default="ollama", description="Embedding provider: ollama|openai"
    )

    # OpenAI (optional cloud provider)
    OPENAI_API_KEY: str | None = None
    OPENAI_ORGANIZATION: str | None = None
    OPENAI_DEFAULT_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_EMBEDDING_DIMENSIONS: int = 1536

    # Ollama (local provider - default for both generation and embeddings)
    OLLAMA_BASE_URL: str = Field(
        default="http://host.docker.internal:11434", description="Ollama API base URL"
    )
    OLLAMA_MODEL: str = Field(default="qwen2.5:3b", description="Ollama generation model")
    OLLAMA_EMBED_MODEL: str = Field(
        default="nomic-embed-text", description="Ollama embedding model"
    )

    # Gemini (optional cloud provider - requires explicit enable)
    GEMINI_ENABLED: bool = Field(
        default=False, description="Enable Gemini provider (requires API key)"
    )
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = Field(default="gemini-1.5-flash", description="Gemini generation model")

    # S3
    S3_BUCKET_NAME: str | None = None
    S3_REGION: str = Field(default="ap-south-1")
    S3_PRESIGNED_URL_EXPIRY: int = 3600

    # SQS
    SQS_INGEST_QUEUE_URL: str | None = None
    SQS_AI_QUEUE_URL: str | None = None
    SQS_REGION: str = Field(default="ap-south-1")

    # EventBridge
    EVENTBRIDGE_BUS_NAME: str | None = None

    # Rate Limiting
    RATE_LIMIT_FREE_RPM: int = 60
    RATE_LIMIT_PRO_RPM: int = 200
    RATE_LIMIT_REDIS_PREFIX: str = "ratelimit"

    # Usage Limits (per day)
    USAGE_LIMIT_FREE_NOTES: int = 20
    USAGE_LIMIT_PRO_NOTES: int = 300
    USAGE_LIMIT_FREE_MINDMAPS: int = 5
    USAGE_LIMIT_PRO_MINDMAPS: int = 100
    USAGE_LIMIT_FREE_EXERCISES: int = 5
    USAGE_LIMIT_PRO_EXERCISES: int = 100

    # Storage Limits (bytes)
    STORAGE_LIMIT_FREE: int = 500 * 1024 * 1024  # 500 MB
    STORAGE_LIMIT_PRO: int = 10 * 1024 * 1024 * 1024  # 10 GB

    # Pricing
    PRICE_PRO_MONTHLY_INR: int = 149
    PRICE_PRO_ANNUAL_INR: int | None = None

    # Payment (Razorpay)
    RAZORPAY_KEY_ID: str | None = None
    RAZORPAY_KEY_SECRET: str | None = None
    RAZORPAY_WEBHOOK_SECRET: str | None = None

    # Feature Flags
    FEATURE_VISUAL_STUDIO: bool = False
    FEATURE_APPLICATION_COACH: bool = False
    FEATURE_EXPANDED_ANALYTICS: bool = False
    FEATURE_DARK_MODE: bool = False

    # Monitoring
    LOG_LEVEL: str = "INFO"
    OTEL_EXPORTER_OTLP_ENDPOINT: str | None = None
    OTEL_SERVICE_NAME: str = "learnflow-api"

    # CORS
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: ["http://localhost:8501", "http://localhost:3000"]
    )

    # Email (for notifications)
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    EMAIL_FROM: str = "noreply@learnflow.ai"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Export commonly used settings
settings = get_settings()
