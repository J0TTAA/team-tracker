import os
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN: str = os.getenv("DISCORD_TOKEN", "")
DISCORD_GUILD_ID: int = int(os.getenv("DISCORD_GUILD_ID", "0"))
DISCORD_CHANNEL_ID: int = int(os.getenv("DISCORD_CHANNEL_ID", "0"))

RIOT_API_KEY: str = os.getenv("RIOT_API_KEY", "")
RIOT_REGION: str = os.getenv("RIOT_REGION", "la1")
RIOT_ROUTING: str = os.getenv("RIOT_ROUTING", "americas")

POSTGRES_HOST: str = os.getenv("POSTGRES_HOST", "db")
POSTGRES_PORT: int = int(os.getenv("POSTGRES_PORT", "5432"))
POSTGRES_DB: str = os.getenv("POSTGRES_DB", "valorant_bot")
POSTGRES_USER: str = os.getenv("POSTGRES_USER", "botuser")
POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "")

TRACKER_INTERVAL_MINUTES: int = int(os.getenv("TRACKER_INTERVAL_MINUTES", "8"))
PREMIER_QUEUE_ID: str = os.getenv("PREMIER_QUEUE_ID", "")


def _load_roster() -> list[dict]:
    players = []
    i = 1
    while True:
        raw = os.getenv(f"ROSTER_PLAYER_{i}")
        if not raw:
            break
        parts = raw.split("|")
        if len(parts) == 3:
            players.append({
                "riot_name": parts[0].strip(),
                "tag": parts[1].strip(),
                "discord_id": parts[2].strip() or None,
            })
        i += 1
    return players


TEAM_ROSTER: list[dict] = _load_roster()

DATABASE_URL: str = (
    f"postgresql+asyncpg://{POSTGRES_USER}:{POSTGRES_PASSWORD}"
    f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
)
