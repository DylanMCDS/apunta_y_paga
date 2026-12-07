"""Settings come from the environment only. Never serialize them to a response."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # env_ignore_empty: `.env.example` ships `DEMO_MODE=` and `SEED_DEMO=`; an empty value means "unset", not a parse error.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    pey_api_key: str = ""
    pey_webhook_secret: str = ""
    pey_base_url: str = ""
    database_url: str = "sqlite:///./apunta.db"
    demo_mode: bool = False
    seed_demo: bool = False
    whatsapp_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_public_number: str = ""  # optional, public: only builds wa.me links

    def __repr__(self) -> str:
        return f"Settings(demo_mode={self.demo_mode!r}, pey_base_url={self.pey_base_url!r})"

    __str__ = __repr__


@lru_cache
def get_settings() -> Settings:
    return Settings()
