import logging
from typing import Any

import aiohttp

from app.config import RIOT_API_KEY, RIOT_REGION, RIOT_ROUTING

logger = logging.getLogger(__name__)

# Mapeo de characterId (UUID) → nombre legible, se rellena en tiempo de ejecución
# si no está disponible, se muestra el UUID truncado.
_AGENT_NAMES: dict[str, str] = {}


class RiotService:
    """Única clase que habla con la Riot API. Sin DB, sin Discord."""

    def __init__(self) -> None:
        self._headers = {"X-Riot-Token": RIOT_API_KEY}
        self._account_base = f"https://{RIOT_ROUTING}.api.riotgames.com"
        self._region_base = f"https://{RIOT_REGION}.api.riotgames.com"

    # ------------------------------------------------------------------
    # Helpers internos
    # ------------------------------------------------------------------

    async def _get(self, url: str) -> dict[str, Any] | None:
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, headers=self._headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        return await resp.json()
                    logger.warning("Riot API %s → HTTP %s", url, resp.status)
                    return None
            except Exception as exc:
                logger.error("Error al llamar Riot API %s: %s", url, exc)
                return None

    # ------------------------------------------------------------------
    # Cuenta / PUUID
    # ------------------------------------------------------------------

    async def get_account(self, riot_name: str, tag: str) -> dict[str, Any] | None:
        """
        GET /riot/account/v1/accounts/by-riot-id/{gameName}/{tagLine}
        Devuelve: { puuid, gameName, tagLine }
        """
        url = f"{self._account_base}/riot/account/v1/accounts/by-riot-id/{riot_name}/{tag}"
        return await self._get(url)

    # ------------------------------------------------------------------
    # Historial de partidas
    # ------------------------------------------------------------------

    async def get_match_history(self, puuid: str, count: int = 5) -> list[dict[str, Any]]:
        """
        GET /val/match/v1/matchlists/by-puuid/{puuid}
        Devuelve lista de { matchId, gameStartTimeMillis, queueId }
        """
        url = f"{self._region_base}/val/match/v1/matchlists/by-puuid/{puuid}"
        data = await self._get(url)
        if not data:
            return []
        return data.get("history", [])[:count]

    # ------------------------------------------------------------------
    # Detalles de una partida
    # ------------------------------------------------------------------

    async def get_match_details(self, match_id: str) -> dict[str, Any] | None:
        """
        GET /val/match/v1/matches/{matchId}
        Devuelve el objeto completo de la partida.
        """
        url = f"{self._region_base}/val/match/v1/matches/{match_id}"
        return await self._get(url)

    # ------------------------------------------------------------------
    # Contenido (agentes, mapas)
    # ------------------------------------------------------------------

    async def get_content(self) -> dict[str, Any] | None:
        """
        GET /val/content/v1/contents
        Incluye characters (agentes) y maps con localizedNames.
        """
        url = f"{self._region_base}/val/content/v1/contents"
        return await self._get(url)

    async def load_agent_names(self) -> None:
        """Rellena el cache global _AGENT_NAMES {uuid → nombre}."""
        content = await self.get_content()
        if not content:
            return
        for char in content.get("characters", []):
            asset_id = char.get("id", "").lower()
            name = char.get("name", asset_id)
            _AGENT_NAMES[asset_id] = name
        logger.info("Agentes cargados: %d", len(_AGENT_NAMES))


def resolve_agent_name(character_id: str) -> str:
    """Devuelve el nombre del agente o el UUID truncado si no está en cache."""
    return _AGENT_NAMES.get(character_id.lower(), character_id[:8] + "…")
