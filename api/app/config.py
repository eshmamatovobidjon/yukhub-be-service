from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://yukhub:yukhub@localhost:5432/yukhub"
    JWT_SECRET: str = "change-me-to-a-real-secret-at-least-32-chars"
    JWT_EXPIRE_HOURS: int = 8
    POSTS_WINDOW_DAYS: int = 15
    CORS_ORIGIN: str = "http://localhost:5173"
    ADMIN_KEY: str = "change-me-admin-key"
    COOKIE_SECURE: bool = False
    LOG_LEVEL: str = "INFO"

    @property
    def DATABASE_URL_RAW(self) -> str:
        """asyncpg-compatible DSN (plain postgresql://)."""
        return self.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
