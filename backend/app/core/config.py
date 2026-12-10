import secrets
import warnings
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import (
    AnyUrl,
    BeforeValidator,
    EmailStr,
    Field,
    HttpUrl,
    PostgresDsn,
    computed_field,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing_extensions import Self


def parse_cors(v: Any) -> list[str] | str:
    if isinstance(v, str) and not v.startswith("["):
        return [i.strip() for i in v.split(",") if i.strip()]
    elif isinstance(v, list | str):
        return v
    raise ValueError(v)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Use top level .env file (one level above ./backend/)
        env_file="../.env",
        env_ignore_empty=True,
        extra="ignore",
    )
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = secrets.token_urlsafe(32)
    # 60 minutes * 24 hours * 8 days = 8 days
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8
    FRONTEND_HOST: str = "http://localhost:5173"
    ENVIRONMENT: Literal["local", "staging", "production"] = "local"
    ALLOW_PUBLIC_SIGNUP: bool = False
    ENABLE_TEST_ROUTES: bool = False

    BACKEND_CORS_ORIGINS: Annotated[
        list[AnyUrl] | str, BeforeValidator(parse_cors)
    ] = []

    @computed_field  # type: ignore[prop-decorator]
    @property
    def all_cors_origins(self) -> list[str]:
        return [str(origin).rstrip("/") for origin in self.BACKEND_CORS_ORIGINS] + [
            self.FRONTEND_HOST
        ]

    PROJECT_NAME: str
    SENTRY_DSN: HttpUrl | None = None
    POSTGRES_SERVER: str
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str = ""
    POSTGRES_DB: str = ""

    @computed_field  # type: ignore[prop-decorator]
    @property
    def SQLALCHEMY_DATABASE_URI(self) -> PostgresDsn:
        return PostgresDsn.build(
            scheme="postgresql+psycopg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_SERVER,
            port=self.POSTGRES_PORT,
            path=self.POSTGRES_DB,
        )

    # Donde se guardan los ficheros subidos (imagenes de features, CAD, planos).
    # Docker explicitly sets /app/uploads; local execution defaults to backend/uploads.
    UPLOADS_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 50
    AUTO_MEASUREMENT_MAX_FILE_MB: int = Field(default=32, gt=0)
    AUTO_MEASUREMENT_MAX_TOTAL_MB: int = Field(default=256, gt=0)
    FILE_ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    EVIDENCE_WORKER_ENABLED: bool = True
    PREVIEW_WORKER_ENABLED: bool = True
    PREVIEW_TIMEOUT_SECONDS: int = Field(default=900, ge=10, le=3600)
    PREVIEW_MEMORY_MB: int = Field(default=8192, ge=1024, le=32768)
    # Optional read-only external source. Its key identifies the dataset, not the PC path.
    ASSETS_ROOT: str | None = None
    METROLOGY_REFERENCE_ONLY: bool = True
    ASSETS_FOLDER_LAYOUT: Literal["legacy", "structured"] = "legacy"
    ASSETS_SOURCE_ID: str = "local-assets"
    ASSETS_SOURCE_NAME: str = "Archivos de referencia"
    # The same dataset read through Microsoft Graph instead of the local folder.
    # Users sign in with Microsoft and the files are read with their permissions.
    SHAREPOINT_ENABLED: bool = False
    SHAREPOINT_DRIVE_ID: str | None = None  # Empty: the signed-in user's OneDrive.
    SHAREPOINT_ROOT_PATH: str = ""  # Folder inside the drive, e.g. ".../Exemples".
    MICROSOFT_TENANT_ID: str | None = None
    MICROSOFT_CLIENT_ID: str | None = None
    MICROSOFT_CLIENT_SECRET: str | None = None
    MICROSOFT_REDIRECT_URI: str | None = None
    MICROSOFT_SCOPES: str = "https://graph.microsoft.com/.default"
    COPILOT_API_CLIENT_ID: UUID | None = None
    COPILOT_CONNECTOR_CLIENT_ID: UUID | None = None
    COPILOT_API_ORIGIN: HttpUrl | None = None
    COPILOT_AGENT_URL: HttpUrl | None = None

    @field_validator("COPILOT_AGENT_URL")
    @classmethod
    def published_agent_link(cls, url: HttpUrl | None) -> HttpUrl | None:
        channel_hosts = {
            "teams.microsoft.com",
            "teams.cloud.microsoft",
            "m365.cloud.microsoft",
        }
        if url and (
            url.scheme != "https"
            or url.username
            or url.password
            or url.port != 443
            or url.host not in channel_hosts
            or (url.path in ("", "/") and not url.query)
        ):
            raise ValueError(
                "Use the HTTPS sharing link from Teams or Microsoft 365 Copilot"
            )
        return url

    @field_validator("COPILOT_API_ORIGIN")
    @classmethod
    def copilot_https_origin(cls, origin: HttpUrl | None) -> HttpUrl | None:
        if origin and (
            origin.scheme != "https"
            or origin.username
            or origin.password
            or origin.path not in ("", "/")
            or origin.query
            or origin.fragment
        ):
            raise ValueError("COPILOT_API_ORIGIN must be an HTTPS origin")
        return origin

    @property
    def microsoft_redirect_handled(self) -> bool:
        """True when Microsoft returns to this API; otherwise the user pastes the URL."""
        return (
            bool(self.MICROSOFT_REDIRECT_URI)
            and urlsplit(self.MICROSOFT_REDIRECT_URI or "").path
            == f"{self.API_V1_STR}/login/microsoft/callback"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def uploads_path(self) -> Path:
        return Path(self.UPLOADS_DIR)

    SMTP_TLS: bool = True
    SMTP_SSL: bool = False
    SMTP_PORT: int = 587
    SMTP_HOST: str | None = None
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    EMAILS_FROM_EMAIL: EmailStr | None = None
    EMAILS_FROM_NAME: str | None = None

    @model_validator(mode="after")
    def _set_default_emails_from(self) -> Self:
        if not self.EMAILS_FROM_NAME:
            self.EMAILS_FROM_NAME = self.PROJECT_NAME
        return self

    EMAIL_RESET_TOKEN_EXPIRE_HOURS: int = 48

    @computed_field  # type: ignore[prop-decorator]
    @property
    def emails_enabled(self) -> bool:
        return bool(self.SMTP_HOST and self.EMAILS_FROM_EMAIL)

    EMAIL_TEST_USER: EmailStr = "test@example.com"
    FIRST_SUPERUSER: EmailStr
    FIRST_SUPERUSER_PASSWORD: str

    def _check_default_secret(self, var_name: str, value: str | None) -> None:
        if value == "changethis":
            message = (
                f'The value of {var_name} is "changethis", '
                "for security, please change it, at least for deployments."
            )
            if self.ENVIRONMENT == "local":
                warnings.warn(message, stacklevel=1)
            else:
                raise ValueError(message)

    @model_validator(mode="after")
    def _enforce_non_default_secrets(self) -> Self:
        self._check_default_secret("SECRET_KEY", self.SECRET_KEY)
        self._check_default_secret("POSTGRES_PASSWORD", self.POSTGRES_PASSWORD)
        self._check_default_secret(
            "FIRST_SUPERUSER_PASSWORD", self.FIRST_SUPERUSER_PASSWORD
        )

        if self.ENABLE_TEST_ROUTES and (
            self.ENVIRONMENT != "local" or not self.POSTGRES_DB.endswith("_test")
        ):
            raise ValueError(
                "Test routes require ENVIRONMENT=local and a _test database"
            )
        if self.SHAREPOINT_ENABLED:
            missing = [
                name
                for name in (
                    "MICROSOFT_TENANT_ID",
                    "MICROSOFT_CLIENT_ID",
                    "MICROSOFT_CLIENT_SECRET",
                    "MICROSOFT_REDIRECT_URI",
                )
                if not getattr(self, name)
            ]
            if missing:
                raise ValueError(f"SHAREPOINT_ENABLED requires {', '.join(missing)}")

        return self


settings = Settings()  # type: ignore
