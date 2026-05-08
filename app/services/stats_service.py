import logging
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Match, Player, PlayerStats

logger = logging.getLogger(__name__)


@dataclass
class PlayerAggStats:
    games: int
    kills: int
    deaths: int
    assists: int
    avg_acs: float
    kd: float
    mvps: int


async def get_player_stats(session: AsyncSession, player: Player, limit: int = 20) -> PlayerAggStats | None:
    """Devuelve estadísticas agregadas del jugador en sus últimas `limit` partidas."""
    result = await session.execute(
        select(PlayerStats)
        .where(PlayerStats.player_id == player.id)
        .order_by(PlayerStats.id.desc())
        .limit(limit)
    )
    rows: list[PlayerStats] = result.scalars().all()

    if not rows:
        return None

    kills = sum(r.kills for r in rows)
    deaths = sum(r.deaths for r in rows)
    assists = sum(r.assists for r in rows)
    avg_acs = sum(r.acs for r in rows) / len(rows)
    kd = kills / (deaths or 1)
    mvps = sum(1 for r in rows if r.mvp)

    return PlayerAggStats(
        games=len(rows),
        kills=kills,
        deaths=deaths,
        assists=assists,
        avg_acs=round(avg_acs, 1),
        kd=round(kd, 2),
        mvps=mvps,
    )


async def get_leaderboard(session: AsyncSession) -> list[dict]:
    """
    Devuelve lista de dicts con stats de cada jugador registrado,
    ordenada por ACS promedio descendente.
    """
    result = await session.execute(select(Player))
    players: list[Player] = result.scalars().all()

    board = []
    for player in players:
        agg = await get_player_stats(session, player)
        if agg:
            board.append(
                {
                    "name": f"{player.riot_name}#{player.tag}",
                    "avg_acs": agg.avg_acs,
                    "kd": agg.kd,
                    "games": agg.games,
                    "mvps": agg.mvps,
                }
            )

    return sorted(board, key=lambda x: x["avg_acs"], reverse=True)


async def get_match_stats(session: AsyncSession, match_id: str) -> list[PlayerStats]:
    """Devuelve todas las PlayerStats de una partida específica."""
    result = await session.execute(
        select(PlayerStats).where(PlayerStats.match_id == match_id)
    )
    return result.scalars().all()


async def get_recent_matches(session: AsyncSession, player: Player, limit: int = 5) -> list[Match]:
    """Devuelve los últimos `limit` matches de un jugador."""
    result = await session.execute(
        select(Match)
        .join(PlayerStats, PlayerStats.match_id == Match.match_id)
        .where(PlayerStats.player_id == player.id)
        .order_by(Match.started_at.desc())
        .limit(limit)
    )
    return result.scalars().all()
