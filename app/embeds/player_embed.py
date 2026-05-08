from __future__ import annotations

import discord

from app.database.models import Player
from app.services.stats_service import PlayerAggStats


def make_player_embed(player: Player, agg: PlayerAggStats | None) -> discord.Embed:
    """Perfil completo de un jugador con sus stats acumuladas."""
    embed = discord.Embed(
        title=f"📊 {player.riot_name}#{player.tag}",
        color=discord.Color.blurple(),
    )

    if player.discord_id:
        embed.description = f"<@{player.discord_id}>"

    if not agg:
        embed.description = (embed.description or "") + "\n\n*Sin partidas registradas todavía.*"
        return embed

    embed.add_field(name="Partidas", value=str(agg.games), inline=True)
    embed.add_field(name="K/D", value=str(agg.kd), inline=True)
    embed.add_field(name="ACS Promedio", value=str(agg.avg_acs), inline=True)

    embed.add_field(name="Kills", value=str(agg.kills), inline=True)
    embed.add_field(name="Deaths", value=str(agg.deaths), inline=True)
    embed.add_field(name="Assists", value=str(agg.assists), inline=True)

    embed.add_field(name="MVPs", value=f"👑 {agg.mvps}", inline=True)

    embed.set_footer(text="Estadísticas de las últimas 20 partidas registradas")
    return embed


def make_leaderboard_embed(board: list[dict]) -> discord.Embed:
    """Ranking del equipo ordenado por ACS promedio."""
    embed = discord.Embed(
        title="🏆 Leaderboard del Equipo",
        color=discord.Color.gold(),
    )

    if not board:
        embed.description = "No hay datos suficientes. Registra jugadores con `/registrar`."
        return embed

    medals = ["🥇", "🥈", "🥉"]
    lines: list[str] = []
    for i, entry in enumerate(board):
        pos = medals[i] if i < 3 else f"`{i + 1}.`"
        lines.append(
            f"{pos} **{entry['name']}** — "
            f"ACS `{entry['avg_acs']}` | "
            f"K/D `{entry['kd']}` | "
            f"{entry['games']} partidas | "
            f"👑 {entry['mvps']} MVPs"
        )

    embed.description = "\n".join(lines)
    embed.set_footer(text="Basado en últimas 20 partidas por jugador")
    return embed


def make_comparison_embed(
    p1: Player, s1: PlayerAggStats | None,
    p2: Player, s2: PlayerAggStats | None,
) -> discord.Embed:
    """Comparativa cara a cara entre dos jugadores."""
    embed = discord.Embed(
        title=f"⚔️ {p1.riot_name}#{p1.tag}  vs  {p2.riot_name}#{p2.tag}",
        color=discord.Color.orange(),
    )

    if not s1 or not s2:
        missing = p1.riot_name if not s1 else p2.riot_name
        embed.description = f"*{missing} no tiene partidas suficientes para comparar.*"
        return embed

    def arrow(v1: float, v2: float) -> str:
        if v1 > v2:
            return "◀"
        if v2 > v1:
            return "▶"
        return "＝"

    rows = [
        f"ACS Prom.  `{s1.avg_acs}` {arrow(s1.avg_acs, s2.avg_acs)} `{s2.avg_acs}`",
        f"K/D        `{s1.kd}` {arrow(s1.kd, s2.kd)} `{s2.kd}`",
        f"Partidas   `{s1.games}` {arrow(s1.games, s2.games)} `{s2.games}`",
        f"MVPs       `{s1.mvps}` {arrow(s1.mvps, s2.mvps)} `{s2.mvps}`",
        f"Kills      `{s1.kills}` {arrow(s1.kills, s2.kills)} `{s2.kills}`",
        f"Deaths     `{s1.deaths}` {arrow(s2.deaths, s1.deaths)} `{s2.deaths}`",  # menos muertes = mejor
        f"Assists    `{s1.assists}` {arrow(s1.assists, s2.assists)} `{s2.assists}`",
    ]

    embed.add_field(
        name=f"{p1.riot_name}#{p1.tag}  ◀/▶  {p2.riot_name}#{p2.tag}",
        value="\n".join(rows),
        inline=False,
    )
    embed.set_footer(text="◀ gana el de la izquierda  |  ▶ gana el de la derecha  |  ＝ empate")
    return embed
