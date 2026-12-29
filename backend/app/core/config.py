from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(default="Little Nonya API", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_version: str = Field(default="1.0.0", alias="APP_VERSION")
    database_url: str = Field(..., alias="DATABASE_URL")
    cors_origins: str = Field(
        default="http://localhost:8000,http://127.0.0.1:8000,http://localhost:5500,http://127.0.0.1:5500",
        alias="CORS_ORIGINS",
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    db_pool_size: int = Field(default=5, alias="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=5, alias="DB_MAX_OVERFLOW")
    db_pool_timeout: int = Field(default=30, alias="DB_POOL_TIMEOUT")
    db_pool_recycle: int = Field(default=1800, alias="DB_POOL_RECYCLE")
    database_ssl_require: bool = Field(default=False, alias="DATABASE_SSL_REQUIRE")
    db_disable_statement_cache: bool = Field(default=False, alias="DB_DISABLE_STATEMENT_CACHE")
    admin_session_cookie_name: str = Field(
        default="little_nonya_admin_session", alias="ADMIN_SESSION_COOKIE_NAME"
    )
    admin_csrf_cookie_name: str = Field(
        default="little_nonya_admin_csrf", alias="ADMIN_CSRF_COOKIE_NAME"
    )
    admin_csrf_header_name: str = Field(
        default="X-CSRF-Token", alias="ADMIN_CSRF_HEADER_NAME"
    )
    admin_cookie_secure: bool = Field(default=False, alias="ADMIN_COOKIE_SECURE")
    admin_cookie_samesite: Literal["lax", "strict", "none"] = Field(
        default="lax", alias="ADMIN_COOKIE_SAMESITE"
    )
    admin_cookie_path: str = Field(default="/api/v1/admin", alias="ADMIN_COOKIE_PATH")
    admin_csrf_cookie_path: str = Field(default="/", alias="ADMIN_CSRF_COOKIE_PATH")
    admin_cookie_domain: str | None = Field(default=None, alias="ADMIN_COOKIE_DOMAIN")
    admin_session_duration_seconds: int = Field(
        default=3600, ge=300, le=86400, alias="ADMIN_SESSION_DURATION_SECONDS"
    )
    admin_session_idle_timeout_seconds: int = Field(
        default=1800, ge=30, le=86400, alias="ADMIN_SESSION_IDLE_TIMEOUT_SECONDS"
    )
    admin_allowed_origins: str = Field(
        default="http://localhost:5500,http://127.0.0.1:5500",
        alias="ADMIN_ALLOWED_ORIGINS",
    )
    admin_lockout_threshold: int = Field(default=5, ge=3, le=20, alias="ADMIN_LOCKOUT_THRESHOLD")
    admin_lockout_duration_seconds: int = Field(
        default=900, ge=60, le=86400, alias="ADMIN_LOCKOUT_DURATION_SECONDS"
    )
    admin_password_reset_token_ttl_minutes: int = Field(
        default=20, ge=5, le=120, alias="ADMIN_PASSWORD_RESET_TOKEN_TTL_MINUTES"
    )
    admin_password_reset_frontend_url: str = Field(
        default="http://localhost:5500/admin/reset-password.html",
        alias="ADMIN_PASSWORD_RESET_FRONTEND_URL",
    )
    admin_rate_limit_login_ip: int = Field(default=20, ge=1, le=1000, alias="ADMIN_RATE_LIMIT_LOGIN_IP")
    admin_rate_limit_login_account: int = Field(default=5, ge=1, le=1000, alias="ADMIN_RATE_LIMIT_LOGIN_ACCOUNT")
    admin_rate_limit_forgot_ip: int = Field(default=10, ge=1, le=1000, alias="ADMIN_RATE_LIMIT_FORGOT_IP")
    admin_rate_limit_forgot_account: int = Field(default=3, ge=1, le=1000, alias="ADMIN_RATE_LIMIT_FORGOT_ACCOUNT")
    admin_rate_limit_reset_ip: int = Field(default=10, ge=1, le=1000, alias="ADMIN_RATE_LIMIT_RESET_IP")
    admin_rate_limit_reset_account: int = Field(default=5, ge=1, le=1000, alias="ADMIN_RATE_LIMIT_RESET_ACCOUNT")
    admin_rate_limit_window_seconds: int = Field(default=900, ge=60, le=86400, alias="ADMIN_RATE_LIMIT_WINDOW_SECONDS")
    public_form_rate_limit: int = Field(default=10, ge=1, le=200, alias="PUBLIC_FORM_RATE_LIMIT")
    public_form_rate_limit_window_seconds: int = Field(
        default=900, ge=60, le=86400, alias="PUBLIC_FORM_RATE_LIMIT_WINDOW_SECONDS"
    )
    admin_password: str = Field(default="", alias="ADMIN_PASSWORD")
    admin_email: str = Field(default="yorkyork9898@163.com", alias="ADMIN_EMAIL")
    site_overrides_path: str = Field(default="", alias="SITE_OVERRIDES_PATH")
    uploads_dir: str = Field(default="", alias="UPLOADS_DIR")
    uploads_public_base_url: str = Field(default="", alias="UPLOADS_PUBLIC_BASE_URL")
    uploads_max_bytes: int = Field(default=8 * 1024 * 1024, ge=1024, le=25 * 1024 * 1024, alias="UPLOADS_MAX_BYTES")
    smtp_host: str = Field(default="", alias="SMTP_HOST")
    smtp_port: int = Field(default=465, ge=1, le=65535, alias="SMTP_PORT")
    smtp_username: str = Field(default="", alias="SMTP_USERNAME")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    smtp_from: str = Field(default="", alias="SMTP_FROM")
    smtp_use_tls: bool = Field(default=False, alias="SMTP_USE_TLS")
    smtp_use_ssl: bool = Field(default=True, alias="SMTP_USE_SSL")
    oss_endpoint: str = Field(default="", alias="OSS_ENDPOINT")
    oss_bucket: str = Field(default="", alias="OSS_BUCKET")
    oss_access_key_id: str = Field(default="", alias="OSS_ACCESS_KEY_ID")
    oss_access_key_secret: str = Field(default="", alias="OSS_ACCESS_KEY_SECRET")
    oss_public_base_url: str = Field(default="", alias="OSS_PUBLIC_BASE_URL")
    oss_region: str = Field(default="oss-cn-hongkong", alias="OSS_REGION")
    oss_prefix: str = Field(default="uploads", alias="OSS_PREFIX")
    dianping_url: str = Field(default="", alias="DIANPING_URL")
    map_query_zh: str = Field(default="", alias="MAP_QUERY_ZH")
    map_amap_url: str = Field(default="", alias="MAP_AMAP_URL")
    map_baidu_url: str = Field(default="", alias="MAP_BAIDU_URL")
    address_zh: str = Field(default="", alias="ADDRESS_ZH")

    @field_validator("app_env")
    @classmethod
    def validate_app_env(cls, value: str) -> str:
        normalized = value.strip().lower()
        allowed = {"development", "test", "staging", "production"}
        if normalized not in allowed:
            raise ValueError(f"APP_ENV must be one of: {', '.join(sorted(allowed))}")
        return normalized

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        allowed = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}
        if normalized not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of: {', '.join(sorted(allowed))}")
        return normalized

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, value: str) -> str:
        origins = [origin.strip() for origin in value.split(",") if origin.strip()]
        if not origins:
            raise ValueError("CORS_ORIGINS must contain at least one origin")
        return ",".join(origins)

    @field_validator("admin_allowed_origins")
    @classmethod
    def validate_admin_allowed_origins(cls, value: str) -> str:
        origins = [origin.strip() for origin in value.split(",") if origin.strip()]
        if not origins or "*" in origins:
            raise ValueError("ADMIN_ALLOWED_ORIGINS must contain explicit origins")
        return ",".join(origins)

    @field_validator("admin_cookie_path", "admin_csrf_cookie_path")
    @classmethod
    def validate_admin_cookie_path(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized.startswith("/"):
            raise ValueError("Cookie paths must start with '/'")
        return normalized

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        url = value.strip()
        if not url:
            raise ValueError("DATABASE_URL must not be empty")
        if url.startswith("postgres://"):
            url = "postgresql+asyncpg://" + url[len("postgres://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+asyncpg://" + url[len("postgresql://"):]
        if not url.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL must use the postgresql+asyncpg:// scheme")
        return url

    @field_validator("admin_password_reset_frontend_url")
    @classmethod
    def validate_password_reset_frontend_url(cls, value: str) -> str:
        normalized = value.strip()
        parsed = urlsplit(normalized)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.fragment:
            raise ValueError("ADMIN_PASSWORD_RESET_FRONTEND_URL must be an HTTP(S) URL without a fragment")
        return normalized.rstrip("#")

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def admin_allowed_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.admin_allowed_origins.split(",") if origin.strip()]

    def validate_for_environment(self) -> None:
        if self.app_env == "production":
            if any("localhost" in origin or "127.0.0.1" in origin for origin in self.cors_origins_list):
                raise ValueError("CORS_ORIGINS must not contain localhost origins in production")
            if any("localhost" in origin or "127.0.0.1" in origin for origin in self.admin_allowed_origins_list):
                raise ValueError("ADMIN_ALLOWED_ORIGINS must not contain localhost origins in production")
            if self.log_level == "DEBUG":
                raise ValueError("LOG_LEVEL must not be DEBUG in production")
            if not self.admin_cookie_secure:
                raise ValueError("ADMIN_COOKIE_SECURE must be true in production")
            if self.admin_cookie_samesite == "none" and not self.admin_cookie_secure:
                raise ValueError("ADMIN_COOKIE_SAMESITE=none requires secure cookies")
            reset_url = urlsplit(self.admin_password_reset_frontend_url)
            if reset_url.scheme != "https" or "localhost" in reset_url.netloc or "127.0.0.1" in reset_url.netloc:
                raise ValueError("ADMIN_PASSWORD_RESET_FRONTEND_URL must be an HTTPS non-localhost URL in production")
            email = (self.admin_email or "").strip().lower()
            if not email or "@" not in email or "." not in email.split("@")[-1] or email.endswith("@local"):
                raise ValueError("ADMIN_EMAIL must be a real administrator email address in production")
            if not (self.smtp_host or "").strip() or not (self.smtp_from or "").strip():
                raise ValueError("SMTP_HOST and SMTP_FROM must be set in production so password-reset email can be sent")


settings = Settings()
