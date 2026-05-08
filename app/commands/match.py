from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands
from sqlalchemy import select

from app.database.db import AsyncSessionLocal
from app.database.models import Match, Player, PlayerStats
from app.embeds.match_embed import make_brief_match_embed, make_match_embed
from app.services.stats_service import get_match_stats, get_recent_matches


class MatchCommands(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # ------------------------------------------------------------------
    # /ultimo_match
    # ------------------------------------------------------------------

    @app_commands.command(
        name="ultimo_match",
        description="Muestra el último match registrado del equipo en la base de datos",
    )
    async def ultimo_match(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Match).order_by(Match.started_at.desc()).limit(1)
            )
            match = result.scalar_one_or_none()

            if not match:
                await interaction.followup.send("No hay partidas registradas todavía.")
                return

            stats_list = await get_match_stats(session, match.match_id)

            player_ids = [s.player_id for s in stats_list]
            if player_ids:
                players_result = await session.execute(
                    select(Player).where(Player.id.in_(player_ids))
                )
                players = players_result.scalars().all()
            else:
                players = []

            embed = make_match_embed(match, stats_list, players)
            await interaction.followup.send(embed=embed)

    # ------------------------------------------------------------------
    # /historial <jugador>
    # ------------------------------------------------------------------

    @app_commands.command(
        name="historial",
        description="Muestra las últimas 5 partidas registradas de un jugador",
    )
    @app_commands.describe(jugador="Nombre#TAG del jugador (ej: kona#LAS)")
    async def historial(self, interaction: discord.Interaction, jugador: str) -> None:
        await interaction.response.defer()

        if "#" not in jugador:
            await interaction.followup.send("❌ Formato incorrecto. Usa `Nombre#TAG`.")
            return

        riot_name, tag = jugador.split("#", 1)

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Player).where(
                    Player.riot_name.ilike(riot_name),
                    Player.tag.ilike(tag),
                )
            )
            player = result.scalar_one_or_none()

            if not player:
                await interaction.followup.send(
                    f"❌ Jugador `{jugador}` no encontrado. Regístralo con `/registrar`."
                )
                return

            matches = await get_recent_matches(session, player, limit=5)

            if not matches:
                await interaction.followup.send(
                    f"No hay partidas registradas para **{player.riot_name}#{player.tag}**."
                )
                return

            embeds: list[discord.Embed] = []
            for match in matches:
                stats_result = await session.execute(
                    select(PlayerStats).where(
                        PlayerStats.match_id == match.match_id,
                        PlayerStats.player_id == player.id,
                    )
                )
                stat = stats_result.scalar_one_or_none()
                if stat:
                    embeds.append(make_brief_match_embed(match, stat, player))

            await interaction.followup.send(embeds=embeds)
