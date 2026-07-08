from pydantic_settings import BaseSettings
import os


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env file."""

    # Database -- defaults to SQLite for zero-setup dev; set DATABASE_URL for MySQL/Postgres in prod
    DATABASE_URL: str = "sqlite:///./recommendation.db"

    # JWT Authentication
    JWT_SECRET_KEY: str = "CHANGE_THIS_IN_PRODUCTION_USE_OPENSSL_RAND"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ML Model Configuration
    MODEL_DIR: str = os.path.join(os.path.dirname(os.path.dirname(__file__)), "trained_models")
    RETRAIN_INTERVAL_MINUTES: int = 60
    SVD_N_FACTORS: int = 100
    SVD_N_EPOCHS: int = 20
    FM_N_COMPONENTS: int = 64
    FM_N_EPOCHS: int = 30
    FM_LEARNING_RATE: float = 0.05
    TOP_N_RECOMMENDATIONS: int = 20

    # Implicit rating weights derived from event types
    WEIGHT_VIEW: float = 1.0
    WEIGHT_CLICK: float = 2.0
    WEIGHT_CART: float = 3.5
    WEIGHT_PURCHASE: float = 5.0

    # A/B Testing
    MIN_SAMPLE_SIZE: int = 30
    SIGNIFICANCE_LEVEL: float = 0.05

    # Server
    HOST: str = "::"
    PORT: int = 8000
    WORKERS: int = 4

    # CORS -- allow Flutter dev server and localhost
    CORS_ORIGINS: list[str] = ["*"]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
