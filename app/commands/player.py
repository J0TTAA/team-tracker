from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands
from sqlalchemy import select

from app.database.db import AsyncSessionLocal
from app.database.models import Player
from app.embeds.player_embed import make_player_embed
from app.services.match_service import get_latest_match_id
from app.services.riot_service import RiotService
from app.services.stats_service import get_player_stats

_riot = RiotService()


async def _find_player(session, jugador: str) -> Player | None:
    """Busca un jugador en la DB por 'Nombre#TAG' (case-insensitive)."""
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


class PlayerCommands(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # ------------------------------------------------------------------
    # /registrar
    # ------------------------------------------------------------------

    @app_commands.command(
        name="registrar",
        description="Registra un jugador en el tracker del equipo",
    )
    @app_commands.describe(
        jugador="Nombre#TAG del jugador (ej: kona#LAS)",
        discord_user="Menciona al miembro de Discord del jugador (opcional)",
    )
    async def registrar(
        self,
        interaction: discord.Interaction,
        jugador: str,
        discord_user: discord.Member | None = None,
    ) -> None:
        await interaction.response.defer()

        if "#" not in jugador:
            await interaction.followup.send("❌ Formato incorrecto. Usa `Nombre#TAG`.")
            return

        riot_name, tag = jugador.split("#", 1)

        account = await _riot.get_account(riot_name, tag)
        if not account:
            await interaction.followup.send(
                f"❌ No encontré la cuenta `{jugador}` en Riot. Verifica nombre y TAG."
            )
            return

        puuid: str = account.get("puuid", "")

        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Player).where(Player.puuid == puuid))
            if result.scalar_one_or_none():
                await interaction.followup.send(f"ℹ️ El jugador `{jugador}` ya está registrado.")
                return

            # Guardar el último matchId para que el tracker no postee partidas viejas
            last_match_id = await get_latest_match_id(puuid)

            player = Player(
                riot_name=account.get("gameName", riot_name),
                tag=account.get("tagLine", tag),
                puuid=puuid,
                discord_id=str(discord_user.id) if discord_user else None,
                last_match_id=last_match_id,
            )
            session.add(player)
            await session.commit()

        await interaction.followup.send(
            f"✅ **{player.riot_name}#{player.tag}** registrado correctamente."
            + (f" Vinculado a <@{discord_user.id}>." if discord_user else "")
        )

    # ------------------------------------------------------------------
    # /stats <jugador>
    # ------------------------------------------------------------------

    @app_commands.command(
        name="stats",
        description="Muestra las estadísticas acumuladas de un jugador",
    )
    @app_commands.describe(jugador="Nombre#TAG del jugador (ej: kona#LAS)")
    async def stats(self, interaction: discord.Interaction, jugador: str) -> None:
        await interaction.response.defer()

        if "#" not in jugador:
            await interaction.followup.send("❌ Formato incorrecto. Usa `Nombre#TAG`.")
            return

        async with AsyncSessionLocal() as session:
            player = await _find_player(session, jugador)
            if not player:
                await interaction.followup.send(
                    f"❌ Jugador `{jugador}` no registrado. Usa `/registrar` primero."
                )
                return

            agg = await get_player_stats(session, player)
            embed = make_player_embed(player, agg)
            await interaction.followup.send(embed=embed)

    # ------------------------------------------------------------------
    # /perfil <jugador>  (alias de /stats con título diferente)
    # ------------------------------------------------------------------

    @app_commands.command(
        name="perfil",
        description="Muestra el perfil completo de un jugador (igual que /stats)",
    )
    @app_commands.describe(jugador="Nombre#TAG del jugador (ej: kona#LAS)")
    async def perfil(self, interaction: discord.Interaction, jugador: str) -> None:
        await self.stats.callback(self, interaction, jugador)  # type: ignore[arg-type]

    # ------------------------------------------------------------------
    # /rank <jugador>
    # ------------------------------------------------------------------

    @app_commands.command(
        name="rank",
        description="Muestra el rango registrado en la última partida de un jugador",
    )
    @app_commands.describe(jugador="Nombre#TAG del jugador (ej: kona#LAS)")
    async def rank(self, interaction: discord.Interaction, jugador: str) -> None:
        await interaction.response.defer()

        if "#" not in jugador:
            await interaction.followup.send("❌ Formato incorrecto. Usa `Nombre#TAG`.")
            return

        from app.database.models import PlayerStats
        from app.embeds.match_embed import COMPETITIVE_TIER

        async with AsyncSessionLocal() as session:
            player = await _find_player(session, jugador)
            if not player:
                await interaction.followup.send(
                    f"❌ Jugador `{jugador}` no registrado. Usa `/registrar` primero."
                )
                return

            result = await session.execute(
                select(PlayerStats)
                .where(PlayerStats.player_id == player.id)
                .order_by(PlayerStats.id.desc())
                .limit(1)
            )
            stat = result.scalar_one_or_none()
            if not stat:
                await interaction.followup.send("No hay partidas registradas para mostrar el rango.")
                return

            tier_name = COMPETITIVE_TIER.get(stat.competitive_tier, f"Tier {stat.competitive_tier}")
            embed = discord.Embed(
                title=f"🎯 Rango de {player.riot_name}#{player.tag}",
                description=f"**{tier_name}** *(última partida registrada)*",
                color=discord.Color.blurple(),
            )
            await interaction.followup.send(embed=embed)
