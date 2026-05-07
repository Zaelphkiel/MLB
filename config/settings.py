from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://mlb:mlb@localhost:5432/mlb_analysis"
    database_url_sync: str = "postgresql+psycopg2://mlb:mlb@localhost:5432/mlb_analysis"

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # External APIs
    the_odds_api_key: str = ""
    weather_api_key: str = ""

    # Proxy
    http_proxy: str = ""
    https_proxy: str = ""

    # App
    log_level: str = "INFO"
    env: str = "development"

    # Scraping delays (seconds)
    scrape_delay_min: float = 1.0
    scrape_delay_max: float = 3.0
    scrape_timeout: int = 30
    scrape_retries: int = 3

    # Cache TTL (seconds)
    cache_ttl_lineups: int = 300        # 5 min — lineups change fast
    cache_ttl_injuries: int = 600       # 10 min
    cache_ttl_weather: int = 900        # 15 min
    cache_ttl_stats: int = 3600         # 1 hour
    cache_ttl_schedule: int = 7200      # 2 hours

    # Chrome browser (user's real Chrome for BetBoom + X.com)
    # Mode 1 — CDP: launch Chrome with --remote-debugging-port=9222 first
    chrome_cdp_url: str = "http://localhost:9222"
    # Mode 2 — Profile: path to Chrome User Data directory
    # Windows example: C:/Users/Name/AppData/Local/Google/Chrome/User Data
    # macOS example: /Users/Name/Library/Application Support/Google/Chrome
    chrome_profile_path: str = ""
    chrome_profile_name: str = "Default"

    # BetBoom
    betboom_base_url: str = "https://betboom.ru"
    betboom_mlb_url: str = "https://betboom.ru/sport/baseball"

    # X.com search
    twitter_search_accounts: str = (
        "mlbtraderumors,rotowire,Ken_Rosenthal,JonHeyman,Feinsand,"
        "Buster_ESPN,MattWiner,CespedesFamily,hoodietommy"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
