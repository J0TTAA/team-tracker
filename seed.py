"""
Script de inicialización del equipo.
Registra todos los jugadores definidos en app/roster.py.

Uso (una sola vez, antes o después de levantar Docker):
    python seed.py
"""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from app.config import DATABASE_URL
from app.database.db import init_db, AsyncSessionLocal
from app.database.models import Player
from app.roster import TEAM_ROSTER
from app.services.match_service import get_latest_match_id
from app.services.riot_service import RiotService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


async def seed() -> None:
    logger.info("Inicializando base de datos…")
    await init_db()

    riot = RiotService()

    async with AsyncSessionLocal() as session:
        for entry in TEAM_ROSTER:
            riot_name: str = entry["riot_name"]
            tag: str = entry["tag"]
            discord_id: str | None = entry.get("discord_id")

            logger.info("Procesando %s#%s…", riot_name, tag)

            # Consultar Riot API
            account = await riot.get_account(riot_name, tag)
            if not account:
                logger.warning("  ✗ No se encontró la cuenta %s#%s en Riot. Verifica nombre y TAG.", riot_name, tag)
                continue

            puuid: str = account.get("puuid", "")
            real_name: str = account.get("gameName", riot_name)
            real_tag: str = account.get("tagLine", tag)

            # Verificar si ya existe
            result = await session.execute(select(Player).where(Player.puuid == puuid))
            existing = result.scalar_one_or_none()
            if existing:
                logger.info("  ℹ  %s#%s ya está registrado. Se omite.", real_name, real_tag)
                continue

            # Guardar último match conocido para no re-postear partidas viejas
            last_match_id = await get_latest_match_id(puuid)

            player = Player(
                riot_name=real_name,
                tag=real_tag,
                puuid=puuid,
                discord_id=str(discord_id) if discord_id else None,
                last_match_id=last_match_id,
            )
            session.add(player)
            await session.flush()
            logger.info("  ✓ %s#%s registrado. (last_match_id=%s)", real_name, real_tag, last_match_id or "ninguno")

        await session.commit()

    logger.info("Seed completado.")


if __name__ == "__main__":
    asyncio.run(seed())
