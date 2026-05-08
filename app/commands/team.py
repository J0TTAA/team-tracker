from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands
from sqlalchemy import select

from app.database.db import AsyncSessionLocal
from app.database.models import Player
from app.embeds.player_embed import make_comparison_embed, make_leaderboard_embed
from app.services.stats_service import get_leaderboard, get_player_stats


async def _find_player(session, jugador: str) -> Player | None:
    if "#" not in jugador:
        return None
    riot_name, tag = jugador.split("#", 1)
    result = await session.execute(
        select(Player).where(
            Player.riot_name.ilike(riot_name),
            Player.tag.ilike(tag),
        )
    )
    return result.scalar_one_or_none()


class TeamCommands(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # ------------------------------------------------------------------
    # /leaderboard
    # ------------------------------------------------------------------

    @app_commands.command(
        name="leaderboard",
        description="Muestra el ranking del equipo ordenado por ACS promedio",
    )
    async def leaderboard(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()

        async with AsyncSessionLocal() as session:
            board = await get_leaderboard(session)

        embed = make_leaderboard_embed(board)
        await interaction.followup.send(embed=embed)

    # ------------------------------------------------------------------
    # /roster
    # ------------------------------------------------------------------

    @app_commands.command(
        name="roster",
        description="Lista todos los jugadores registrados en el equipo",
    )
    async def roster(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()

        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Player))
            players: list[Player] = result.scalars().all()

        if not players:
            await interaction.followup.send(
                "No hay jugadores registrados. Usa `/registrar` para añadir miembros."
            )
            return

        embed = discord.Embed(
            title="👥 Roster del Equipo",
            color=discord.Color.blurple(),
        )
        lines = []
        for p in players:
            mention = f" (<@{p.discord_id}>)" if p.discord_id else ""
            lines.append(f"• **{p.riot_name}#{p.tag}**{mention}")

        embed.description = "\n".join(lines)
        embed.set_footer(text=f"{len(players)} jugador(es) registrado(s)")
        await interaction.followup.send(embed=embed)

    # ------------------------------------------------------------------
    # /comparar <j1> <j2>
    # ------------------------------------------------------------------

    @app_commands.command(
        name="comparar",
        description="Compara las estadísticas de dos jugadores cara a cara",
    )
    @app_commands.describe(
        jugador1="Nombre#TAG del primer jugador",
        jugador2="Nombre#TAG del segundo jugador",
    )
    async def comparar(
        self,
        interaction: discord.Interaction,
        jugador1: str,
        jugador2: str,
    ) -> None:
        await interaction.response.defer()

        async with AsyncSessionLocal() as session:
            p1 = await _find_player(session, jugador1)
            p2 = await _find_player(session, jugador2)

            if not p1:
                await interaction.followup.send(
                    f"❌ Jugador `{jugador1}` no encontrado. Regístralo con `/registrar`."
                )
                return
            if not p2:
                await interaction.followup.send(
                    f"❌ Jugador `{jugador2}` no encontrado. Regístralo con `/registrar`."
                )
                return

            s1 = await get_player_stats(session, p1)
            s2 = await get_player_stats(session, p2)

        embed = make_comparison_embed(p1, s1, p2, s2)
        await interaction.followup.send(embed=embed)
