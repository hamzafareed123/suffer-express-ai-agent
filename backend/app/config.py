"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration for Safar Express Phase 1."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = "postgresql://safarai:safarai_dev_pw@localhost:5433/safarai"
    TEST_DATABASE_URL: str = "postgresql://safarai:safarai_dev_pw@localhost:5433/safarai_test"

    LLM_PROVIDER: str = "ai_studio"
    GOOGLE_API_KEY: str = ""
    GOOGLE_CLOUD_PROJECT: str = ""
    GOOGLE_CLOUD_LOCATION: str = "global"
    GEMINI_MODEL: str = "gemini-2.5-flash"

    SEAT_HOLD_MINUTES: int = 5
    MAX_SEATS_PER_BOOKING: int = 4

    RECEIPTS_DIR: str = "./storage/receipts"
    PUBLIC_BASE_URL: str = "http://localhost:8000"
    FRONTEND_BASE_URL: str = "http://localhost:3000"
    CORS_ORIGINS: str = "http://localhost:3000"
    TIMEZONE: str = "Asia/Karachi"

    COMPANY_NAME: str = "Safar Express"
    COMPANY_PHONE: str = "0300-0000000"
    COMPANY_WHATSAPP: str = "+923000000000"
    COMPANY_EMAIL: str = "support@example.com"

    WHATSAPP_VERIFY_TOKEN: str = ""
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_APP_SECRET: str = ""
    WHATSAPP_GRAPH_API_VERSION: str = "v21.0"
    TWILIO_AUTH_TOKEN: str = ""

    SMTP_HOST: str = "smtp-relay.brevo.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "Safar Express"
    SMTP_USE_STARTTLS: bool = True
    SMTP_AUTH_REQUIRED: bool = True
    INTERNAL_API_TOKEN: str = ""

    SAFEPAY_ENV: str = "sandbox"
    SAFEPAY_MERCHANT_API_KEY: str = ""
    SAFEPAY_SECRET_KEY: str = ""
    SAFEPAY_WEBHOOK_SECRET: str = ""
    PAYMENT_PROVIDER: str = "safepay"
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    DEMO_PAYMENTS_ENABLED: bool = False

    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD_HASH: str = ""
    ADMIN_SESSION_SECRET: str = ""
    ADMIN_SESSION_COOKIE_SECURE: bool = False
    ADMIN_SESSION_TTL_MINUTES: int = 480

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def safepay_api_base(self) -> str:
        return "https://api.getsafepay.com" if self.SAFEPAY_ENV == "production" else "https://sandbox.api.getsafepay.com"

    @property
    def safepay_checkout_environment(self) -> str:
        return "production" if self.SAFEPAY_ENV == "production" else "sandbox"

    @property
    def safepay_is_configured(self) -> bool:
        return bool(
            self.SAFEPAY_ENV in {"sandbox", "production"}
            and self.SAFEPAY_MERCHANT_API_KEY
            and self.SAFEPAY_SECRET_KEY
            and self.SAFEPAY_WEBHOOK_SECRET
        )

    @property
    def demo_payments_available(self) -> bool:
        return (
            self.DEMO_PAYMENTS_ENABLED
            and self.SAFEPAY_ENV != "production"
            and self.PAYMENT_PROVIDER != "stripe"
        )

    @property
    def stripe_is_configured(self) -> bool:
        return self.PAYMENT_PROVIDER == "stripe" and self.STRIPE_SECRET_KEY.startswith("sk_test_") and bool(self.STRIPE_WEBHOOK_SECRET)

    @property
    def payment_checkout_provider(self) -> str | None:
        if self.PAYMENT_PROVIDER == "stripe" and self.stripe_is_configured:
            return "stripe"
        if self.PAYMENT_PROVIDER == "safepay" and self.safepay_is_configured:
            return "safepay"
        return None

    @property
    def whatsapp_cloud_configured(self) -> bool:
        return bool(self.WHATSAPP_ACCESS_TOKEN and self.WHATSAPP_PHONE_NUMBER_ID)

    @property
    def company_whatsapp_digits(self) -> str:
        return "".join(ch for ch in self.COMPANY_WHATSAPP if ch.isdigit())


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
