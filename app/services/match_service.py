import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import PREMIER_QUEUE_ID
from app.database.models import Match, Player, PlayerStats
from app.services.riot_service import RiotService, resolve_agent_name

logger = logging.getLogger(__name__)

_riot = RiotService()


async def get_latest_match_id(puuid: str) -> str | None:
    """Devuelve el matchId más reciente del jugador sin traer el detalle completo."""
    history = await _riot.get_match_history(puuid, count=1)
    if not history:
        return None
    return history[0].get("matchId")


async def detect_new_match(player: Player) -> dict | None:
    """
    Compara el último match de Riot con el guardado en DB.
    Devuelve el detalle completo si es una partida nueva, None si no.
    """
    history = await _riot.get_match_history(player.puuid, count=1)
    if not history:
        return None

    latest_id = history[0].get("matchId")
    if latest_id == player.last_match_id:
        return None

    details = await _riot.get_match_details(latest_id)
    return details


async def save_match(
    session: AsyncSession,
    match_data: dict,
    registered_players: list[Player],
) -> Match | None:
    """
    Persiste la partida y las stats de los jugadores registrados.
    Actualiza player.last_match_id.
    Devuelve el objeto Match guardado.
    """
    info = match_data.get("matchInfo", {})
    match_id: str = info.get("matchId", "")
    if not match_id:
        return None

    # Evitar duplicados
    existing = await session.get(Match, match_id)
    if existing:
        return existing

    # Mapa: la API devuelve una ruta tipo /Game/Maps/Ascent, tomamos el último segmento
    raw_map = info.get("mapId", "")
    map_name = raw_map.split("/")[-1] if raw_map else "Desconocido"

    game_mode = info.get("gameMode", "Unknown")
    started_at = datetime.utcfromtimestamp(info.get("gameStartMillis", 0) / 1000)

    teams: list[dict] = match_data.get("teams", [])
    winner: str | None = next((t["teamId"] for t in teams if t.get("won")), None)

    is_premier = bool(PREMIER_QUEUE_ID) and str(info.get("queueId", "")) == PREMIER_QUEUE_ID

    match = Match(
        match_id=match_id,
        map_name=map_name,
        game_mode=game_mode,
        started_at=started_at,
        winner=winner,
        is_premier=is_premier,
    )
    session.add(match)

    # Índice rápido puuid → Player registrado
    puuid_index: dict[str, Player] = {p.puuid: p for p in registered_players}

    # Rondas jugadas para calcular ACS
    rounds_played = len(match_data.get("roundResults", [])) or 1

    # Calcular ACS entre los jugadores del equipo para elegir MVP
    team_acs: list[tuple[str, int]] = []
    for mp in match_data.get("players", []):
        puuid = mp.get("puuid", "")
        if puuid in puuid_index:
            score = mp.get("stats", {}).get("score", 0)
            team_acs.append((puuid, score // rounds_played))

    mvp_puuid = max(team_acs, key=lambda x: x[1])[0] if team_acs else None

    for mp in match_data.get("players", []):
        puuid = mp.get("puuid", "")
        if puuid not in puuid_index:
            continue

        db_player = puuid_index[puuid]
        raw_stats = mp.get("stats", {})
        score = raw_stats.get("score", 0)
        acs = score // rounds_played

        agent_id = mp.get("characterId", "")
        agent_name = resolve_agent_name(agent_id) if agent_id else "?"

        ps = PlayerStats(
            player_id=db_player.id,
            match_id=match_id,
            agent=agent_name,
            kills=raw_stats.get("kills", 0),
            deaths=raw_stats.get("deaths", 0),
            assists=raw_stats.get("assists", 0),
            acs=acs,
            score=score,
            mvp=(puuid == mvp_puuid),
            competitive_tier=mp.get("competitiveTier", 0),
            team_id=mp.get("teamId"),
        )
        session.add(ps)

        # Marcar último match conocido
        db_player.last_match_id = match_id

    await session.commit()
    logger.info("Match %s guardado (%s — %s).", match_id, map_name, game_mode)
    return match
