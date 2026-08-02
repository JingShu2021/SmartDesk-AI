"""Environment/config loader. All secrets come from the environment — never hardcoded."""

from __future__ import annotations

from functools import lru_cache

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""
    org_email_domain: str = "example.com"

    jira_base_url: str = ""
    jira_email: str = ""
    jira_api_token: str = ""
    jira_project_key: str = "HELPDESK"
    jira_requester_email_field: str = "customfield_10050"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_address: str = "helpdesk@example.com"

    chroma_persist_dir: str = ".data/chroma"
    sqlite_db_path: str = ".data/smartdesk.db"

    otp_expiry_minutes: int = Field(default=10)
    otp_max_attempts_per_hour: int = Field(default=5)


@lru_cache
def get_settings() -> Settings:
    load_dotenv()
    return Settings()
