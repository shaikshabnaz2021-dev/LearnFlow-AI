# LearnFlow AI - Shared Configuration
# Wave 0.6/0.8 compliant: Pydantic Settings with environment-driven config

from functools import lru_cache
from typing import Optional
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
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_WORKERS: int = 1
    API_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/learnflow",
        description="PostgreSQL async connection string"
    )
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_POOL_TIMEOUT: int = 30
    DATABASE_ECHO: bool = False

    # Redis
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection string"
    )
    REDIS_MAX_CONNECTIONS: int = 50

    # AWS
    AWS_REGION: str = Field(default="ap-south-1", description="AWS region (Mumbai)")
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None

    # Cognito
    COGNITO_USER_POOL_ID: Optional[str] = None
    COGNITO_CLIENT_ID: Optional[str] = None
    COGNITO_CLIENT_SECRET: Optional[str] = None
    COGNITO_REGION: str = Field(default="ap-south-1")
    COGNITO_JWKS_URL: Optional[str] = None

    # JWT
    JWT_ALGORITHM: str = "RS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # Model Gateway (OpenAI)
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_ORGANIZATION: Optional[str] = None
    OPENAI_DEFAULT_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_EMBEDDING_DIMENSIONS: int = 1536

    # Ollama (optional, for private inference)
    OLLAMA_BASE_URL: Optional[str] = None
    OLLAMA_MODEL: str = "llama3.1:8b"

    # S3
    S3_BUCKET_NAME: Optional[str] = None
    S3_REGION: str = Field(default="ap-south-1")
    S3_PRESIGNED_URL_EXPIRY: int = 3600

    # SQS
    SQS_INGEST_QUEUE_URL: Optional[str] = None
    SQS_AI_QUEUE_URL: Optional[str] = None
    SQS_REGION: str = Field(default="ap-south-1")

    # EventBridge
    EVENTBRIDGE_BUS_NAME: Optional[str] = None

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
    PRICE_PRO_ANNUAL_INR: Optional[int] = None

    # Payment (Razorpay)
    RAZORPAY_KEY_ID: Optional[str] = None
    RAZORPAY_KEY_SECRET: Optional[str] = None
    RAZORPAY_WEBHOOK_SECRET: Optional[str] = None

    # Feature Flags
    FEATURE_VISUAL_STUDIO: bool = False
    FEATURE_APPLICATION_COACH: bool = False
    FEATURE_EXPANDED_ANALYTICS: bool = False
    FEATURE_DARK_MODE: bool = False

    # Monitoring
    LOG_LEVEL: str = "INFO"
    OTEL_EXPORTER_OTLP_ENDPOINT: Optional[str] = None
    OTEL_SERVICE_NAME: str = "learnflow-api"

    # CORS
    CORS_ORIGINS: list[str] = Field(default_factory=lambda: ["http://localhost:8501", "http://localhost:3000"])

    # Email (for notifications)
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    EMAIL_FROM: str = "noreply@learnflow.ai"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Export commonly used settings
settings = get_settings()