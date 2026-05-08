from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Player(Base):
    __tablename__ = "players"

    id = Column(Integer, primary_key=True, autoincrement=True)
    riot_name = Column(String(64), nullable=False)
    tag = Column(String(16), nullable=False)
    puuid = Column(String(78), unique=True, nullable=False)
    discord_id = Column(String(20), nullable=True)
    last_match_id = Column(String(64), nullable=True)

    stats: list["PlayerStats"] = relationship("PlayerStats", back_populates="player", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Player {self.riot_name}#{self.tag}>"


class Match(Base):
    __tablename__ = "matches"

    match_id = Column(String(64), primary_key=True)
    map_name = Column(String(64), nullable=True)
    game_mode = Column(String(64), nullable=True)
    started_at = Column(DateTime, nullable=True)
    winner = Column(String(16), nullable=True)   # "Red" | "Blue" | None
    is_premier = Column(Boolean, default=False, nullable=False)

    stats: list["PlayerStats"] = relationship("PlayerStats", back_populates="match", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Match {self.match_id} on {self.map_name}>"


class PlayerStats(Base):
    __tablename__ = "player_stats"
    __table_args__ = (UniqueConstraint("player_id", "match_id", name="uq_player_match"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    player_id = Column(Integer, ForeignKey("players.id", ondelete="CASCADE"), nullable=False)
    match_id = Column(String(64), ForeignKey("matches.match_id", ondelete="CASCADE"), nullable=False)
    agent = Column(String(64), nullable=True)
    kills = Column(Integer, default=0, nullable=False)
    deaths = Column(Integer, default=0, nullable=False)
    assists = Column(Integer, default=0, nullable=False)
    acs = Column(Integer, default=0, nullable=False)
    score = Column(Integer, default=0, nullable=False)
    mvp = Column(Boolean, default=False, nullable=False)
    competitive_tier = Column(Integer, default=0, nullable=False)
    team_id = Column(String(16), nullable=True)   # "Red" | "Blue"

    player: "Player" = relationship("Player", back_populates="stats")
    match: "Match" = relationship("Match", back_populates="stats")

    def __repr__(self) -> str:
        return f"<PlayerStats player={self.player_id} match={self.match_id} K/D={self.kills}/{self.deaths}>"
