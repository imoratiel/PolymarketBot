import os

class Settings:
    gamma_api_url: str = "https://gamma-api.polymarket.com"
    clob_api_url: str = "https://clob.polymarket.com"
    initial_balance: float = float(os.getenv("INITIAL_BALANCE", "10000"))
    bot_interval_seconds: int = int(os.getenv("BOT_INTERVAL", "60"))
    max_positions: int = int(os.getenv("MAX_POSITIONS", "5"))
    max_position_size: float = float(os.getenv("MAX_POSITION_SIZE", "200"))
    db_path: str = os.getenv("DB_PATH", "polymarket.db")

settings = Settings()
