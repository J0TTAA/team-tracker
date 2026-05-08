from __future__ import annotations

import logging

import discord
from discord.ext import commands, tasks
from sqlalchemy import select

from app.config import DISCORD_CHANNEL_ID, TRACKER_INTERVAL_MINUTES
from app.database.db import AsyncSessionLocal
from app.database.models import Player, PlayerStats
from app.embeds.match_embed import make_match_embed
from app.services.match_service import detect_new_match, save_match
from app.services.stats_service import get_match_stats

logger = logging.getLogger(__name__)


class TrackerTask(commands.Cog):
    """
    Tarea en background que se ejecuta cada TRACKER_INTERVAL_MINUTES minutos.
    Flujo por ciclo:
      1. Obtener todos los jugadores registrados.
      2. Para cada jugador, consultar Riot API y detectar si hay partida nueva.
      3. Deduplicar (varios jugadores en el mismo match).
      4. Guardar en DB y publicar embed en el canal configurado.
    """

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.tracker_loop.change_interval(minutes=TRACKER_INTERVAL_MINUTES)
        self.tracker_loop.start()

    def cog_unload(self) -> None:
        self.tracker_loop.cancel()

    # ------------------------------------------------------------------
    # Loop principal
    # ------------------------------------------------------------------

    @tasks.loop(minutes=8)  # el intervalo real lo sobreescribe change_interval()
    async def tracker_loop(self) -> None:
        logger.info("Tracker: iniciando ciclo de revisión…")

        channel = self.bot.get_channel(DISCORD_CHANNEL_ID)
        if not channel or not isinstance(channel, discord.TextChannel):
            logger.warning("Tracker: canal %s no encontrado o no es texto.", DISCORD_CHANNEL_ID)
            return

        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Player))
            players: list[Player] = result.scalars().all()

            if not players:
                logger.info("Tracker: no hay jugadores registrados, nada que revisar.")
                return

            # match_id → datos crudos de Riot (deduplicados)
            new_matches: dict[str, dict] = {}

            for player in players:
                try:
                    match_data = await detect_new_match(player)
                    if match_data:
                        mid = match_data.get("matchInfo", {}).get("matchId", "")
                        if mid and mid not in new_matches:
                            new_matches[mid] = match_data
                            logger.info("Tracker: nueva partida detectada → %s (via %s)", mid, player.riot_name)
                except Exception as exc:
                    logger.error("Tracker: error revisando a %s: %s", player.riot_name, exc)

            if not new_matches:
                logger.info("Tracker: sin partidas nuevas en este ciclo.")
                return

            for match_id, match_data in new_matches.items():
                try:
                    match = await save_match(session, match_data, players)
                    if not match:
                        continue

                    stats_list = await get_match_stats(session, match.match_id)

                    player_ids = [s.player_id for s in stats_list]
                    players_in_match = [p for p in players if p.id in player_ids]

                    embed = make_match_embed(match, stats_list, players_in_match)
                    await channel.send(embed=embed)
                    logger.info("Tracker: match %s publicado en Discord.", match_id)

                except Exception as exc:
                    logger.error("Tracker: error guardando/publicando match %s: %s", match_id, exc)

    # ------------------------------------------------------------------
    # Esperar a que el bot esté listo antes de arrancar
    # ------------------------------------------------------------------

    @tracker_loop.before_loop
    async def before_tracker(self) -> None:
        logger.info("Tracker: esperando que el bot esté listo…")
        await self.bot.wait_until_ready()
        logger.info("Tracker: arrancando con intervalo de %d min.", TRACKER_INTERVAL_MINUTES)
