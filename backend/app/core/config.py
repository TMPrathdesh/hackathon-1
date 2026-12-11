from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Odisha Rooftop Solar Acceleration Platform"
    app_env: str = "development"
    log_level: str = "INFO"
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    raw_data_dir: str = str(BACKEND_DIR / "data" / "raw")
    processed_data_dir: str = str(BACKEND_DIR / "data" / "processed")
    synthetic_data_dir: str = str(BACKEND_DIR / "data" / "synthetic")
    public_data_dir: str = str(ROOT_DIR / "data" / "public")
    models_dir: str = str(BACKEND_DIR / "models")

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def resolve_path(self, configured_path: str) -> Path:
        path = Path(configured_path)
        return path if path.is_absolute() else (BACKEND_DIR / path).resolve()


settings = Settings()
