from __future__ import annotations

import discord

from app.database.models import Match, Player, PlayerStats

COMPETITIVE_TIER: dict[int, str] = {
    0: "Sin rango",
    3: "Iron I", 4: "Iron II", 5: "Iron III",
    6: "Bronze I", 7: "Bronze II", 8: "Bronze III",
    9: "Silver I", 10: "Silver II", 11: "Silver III",
    12: "Gold I", 13: "Gold II", 14: "Gold III",
    15: "Platinum I", 16: "Platinum II", 17: "Platinum III",
    18: "Diamond I", 19: "Diamond II", 20: "Diamond III",
    21: "Ascendant I", 22: "Ascendant II", 23: "Ascendant III",
    24: "Immortal I", 25: "Immortal II", 26: "Immortal III",
    27: "Radiant",
}

_WIN_COLOR = discord.Color.from_rgb(67, 181, 129)   # verde
_LOSS_COLOR = discord.Color.from_rgb(240, 71, 71)   # rojo
_NEUTRAL_COLOR = discord.Color.from_rgb(114, 137, 218)  # blurple


def _team_won(match: Match, team_id: str | None) -> bool | None:
    """Devuelve True/False/None según si el equipo ganó, perdió o no se sabe."""
    if not match.winner or not team_id:
        return None
    return match.winner.lower() == team_id.lower()


def make_match_embed(
    match: Match,
    stats_list: list[PlayerStats],
    players: list[Player],
) -> discord.Embed:
    """
    Embed principal de resultado de partida.
    Incluye scoreboard de todos los jugadores registrados del equipo.
    """
    # Determinar si el equipo ganó o perdió (mayoría de jugadores)
    win_votes = sum(
        1 for s in stats_list
        if _team_won(match, s.team_id) is True
    )
    loss_votes = sum(
        1 for s in stats_list
        if _team_won(match, s.team_id) is False
    )

    if win_votes > loss_votes:
        color = _WIN_COLOR
        result = "✅ VICTORIA"
    elif loss_votes > win_votes:
        color = _LOSS_COLOR
        result = "❌ DERROTA"
    else:
        color = _NEUTRAL_COLOR
        result = "🔵 PARTIDA"

    premier_tag = " 🏆 Premier" if match.is_premier else ""
    embed = discord.Embed(
        title=f"{result} — {match.map_name}{premier_tag}",
        description=f"Modo: **{match.game_mode}**",
        color=color,
    )

    if match.started_at:
        embed.timestamp = match.started_at

    # Mapa de player_id → Player
    pid_to_player: dict[int, Player] = {p.id: p for p in players}

    # Scoreboard ordenado por ACS descendente
    sorted_stats = sorted(stats_list, key=lambda s: s.acs, reverse=True)
    rows: list[str] = []
    for s in sorted_stats:
        p = pid_to_player.get(s.player_id)
        name = f"{p.riot_name}#{p.tag}" if p else "Desconocido"
        mvp_icon = " 👑" if s.mvp else "   "
        kda = f"{s.kills}/{s.deaths}/{s.assists}"
        rows.append(f"`{mvp_icon}{name:<22}` `{kda:<9}` ACS **{s.acs}**  *{s.agent}*")

    if rows:
        embed.add_field(
            name="📊 Scoreboard del Equipo",
            value="\n".join(rows),
            inline=False,
        )

    embed.set_footer(text=f"Match ID: {match.match_id}")
    return embed


def make_brief_match_embed(
    match: Match,
    player_stat: PlayerStats,
    player: Player,
) -> discord.Embed:
    """
    Embed compacto para el historial de un único jugador.
    """
    won = _team_won(match, player_stat.team_id)
    if won is True:
        color, result = _WIN_COLOR, "✅ Victoria"
    elif won is False:
        color, result = _LOSS_COLOR, "❌ Derrota"
    else:
        color, result = _NEUTRAL_COLOR, "🔵 Partida"

    embed = discord.Embed(
        title=f"{result} en {match.map_name}",
        description=(
            f"Modo: **{match.game_mode}** | "
            f"Agente: **{player_stat.agent}**"
        ),
        color=color,
    )
    embed.add_field(name="K/D/A", value=f"{player_stat.kills}/{player_stat.deaths}/{player_stat.assists}", inline=True)
    embed.add_field(name="ACS", value=str(player_stat.acs), inline=True)
    embed.add_field(name="MVP", value="👑 Sí" if player_stat.mvp else "No", inline=True)
    embed.add_field(
        name="Rango (post-match)",
        value=COMPETITIVE_TIER.get(player_stat.competitive_tier, str(player_stat.competitive_tier)),
        inline=True,
    )
    if match.started_at:
        embed.timestamp = match.started_at
    embed.set_footer(text=f"{player.riot_name}#{player.tag}")
    return embed
