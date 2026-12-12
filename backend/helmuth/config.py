from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = ""
    forge_app_id: str = ""
    judge_base_url: str = "https://openrouter.ai/api/v1"
    judge_model: str = ""
    judge_api_key: str = ""
    judge_price_in: float = 0.0
    judge_price_out: float = 0.0
    embed_base_url: str = "https://openrouter.ai/api/v1"
    embed_model: str = "openai/text-embedding-3-small"
    embed_api_key: str = ""
    embed_price: float = 0.0
    token_encryption_key: str = ""
    tile_assign_high: float = 0.55
    tile_assign_low: float = 0.1
    dedupe_threshold: float = 0.9
    retrieval_top_k: int = 8
    new_decision_threshold: float = 0.3
    grouping_window_days: int = 14
    worker_concurrency: int = 4
    model_concurrency: int = 8
    tenant_daily_budget_usd: float = 0.5
    global_daily_budget_usd: float = 2.0
    purge_inactive_enabled: bool = False
    confluence_write_enabled: bool = True
    twg_repo_pull_requests_query: str = ""
    twg_issue_pages_query: str = ""
    twg_issue_people_query: str = ""


def get_settings() -> Settings:
    return Settings()
