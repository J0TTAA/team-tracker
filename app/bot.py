from __future__ import annotations

import asyncio
import logging

import discord
from discord.ext import commands

from app.commands.match import MatchCommands
from app.commands.player import PlayerCommands
from app.commands.team import TeamCommands
from app.config import DISCORD_GUILD_ID, DISCORD_TOKEN
from app.database.db import init_db
from app.services.riot_service import RiotService
from app.tasks.tracker_task import TrackerTask

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

_GUILD = discord.Object(id=DISCORD_GUILD_ID)


@bot.event
async def on_ready() -> None:
    logger.info("Bot conectado como %s (ID: %s)", bot.user, bot.user.id if bot.user else "?")

    # Sincroniza slash commands solo en el servidor configurado (instantáneo)
    bot.tree.copy_global_to(guild=_GUILD)
    synced = await bot.tree.sync(guild=_GUILD)
    logger.info("Sincronizados %d slash commands en el servidor.", len(synced))


async def main() -> None:
    # 1. Crear tablas en PostgreSQL
    await init_db()
    logger.info("Base de datos inicializada.")

    # 2. Pre-cargar nombres de agentes desde Riot API
    riot = RiotService()
    await riot.load_agent_names()

    # 3. Registrar Cogs (comandos + tarea automática)
    await bot.add_cog(MatchCommands(bot))
    await bot.add_cog(PlayerCommands(bot))
    await bot.add_cog(TeamCommands(bot))
    await bot.add_cog(TrackerTask(bot))

    # 4. Arrancar el bot
    await bot.start(DISCORD_TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
