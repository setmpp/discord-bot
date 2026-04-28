import os
from dataclasses import dataclass
from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    token: str
    db_path: str


def load_config() -> Config:
    load_dotenv()
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN is not set in environment / .env")
    return Config(
        token=token,
        db_path=os.getenv("DB_PATH", "bot.db"),
    )
