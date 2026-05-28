"""
database/models.py - Complete database schema for War Bot
"""

from sqlalchemy import (
    Column, Integer, BigInteger, String, Float, Boolean, 
    DateTime, Text, JSON, ForeignKey, Enum, UniqueConstraint
)
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func
import enum

Base = declarative_base()


class CountryStatus(enum.Enum):
    ACTIVE = "active"
    AT_WAR = "at_war"
    DESTROYED = "destroyed"
    SANCTIONED = "sanctioned"


class WarStatus(enum.Enum):
    ACTIVE = "active"
    CEASEFIRE = "ceasefire"
    ENDED = "ended"


class AllianceType(enum.Enum):
    MILITARY = "military"
    ECONOMIC = "economic"
    DEFENSIVE = "defensive"
    NAP = "nap"  # Non-aggression pact


class User(Base):
    __tablename__ = "users"
    
    id = Column(BigInteger, primary_key=True)  # Telegram user ID
    username = Column(String(64), nullable=True)
    full_name = Column(String(128))
    ip_hash = Column(String(64), nullable=True)  # For multi-account detection
    device_fingerprint = Column(String(128), nullable=True)
    joined_at = Column(DateTime, server_default=func.now())
    last_active = Column(DateTime, server_default=func.now(), onupdate=func.now())
    is_banned = Column(Boolean, default=False)
    ban_reason = Column(String(256), nullable=True)
    warnings = Column(Integer, default=0)
    total_actions = Column(Integer, default=0)
    
    country = relationship("Country", back_populates="owner", uselist=False)
    logs = relationship("ActionLog", back_populates="user")


class Country(Base):
    __tablename__ = "countries"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    owner_id = Column(BigInteger, ForeignKey("users.id"), unique=True)
    name = Column(String(64), unique=True, nullable=False)
    flag = Column(String(8), default="🏳️")
    status = Column(Enum(CountryStatus), default=CountryStatus.ACTIVE)
    is_ai_controlled = Column(Boolean, default=False)
    
    # === ECONOMY ===
    budget = Column(Float, default=5_000_000_000.0)    # $5B starting
    gdp = Column(Float, default=1_000_000_000.0)
    gold_reserves = Column(Float, default=100_000_000.0)
    debt = Column(Float, default=0.0)
    inflation_rate = Column(Float, default=2.0)        # percentage
    unemployment_rate = Column(Float, default=5.0)
    tax_rate = Column(Float, default=20.0)
    exports = Column(Float, default=500_000_000.0)
    imports = Column(Float, default=400_000_000.0)
    
    # === NATURAL RESOURCES ===
    oil_reserves = Column(Float, default=10_000.0)     # barrels
    gas_reserves = Column(Float, default=5_000.0)      # cubic meters
    uranium_enriched = Column(Float, default=0.0)      # kg
    gold_stock = Column(Float, default=1000.0)         # kg
    water_level = Column(Float, default=100.0)         # percentage
    food_stock = Column(Float, default=100.0)          # percentage
    
    # === POPULATION ===
    population = Column(BigInteger, default=10_000_000)
    population_growth = Column(Float, default=1.0)     # percentage per year
    emigration_rate = Column(Float, default=0.5)
    literacy_rate = Column(Float, default=80.0)
    
    # === SATISFACTION & STABILITY ===
    satisfaction = Column(Float, default=90.0)         # 0-100
    rebellion_chance = Column(Float, default=0.0)      # 0-100
    corruption_level = Column(Float, default=10.0)     # 0-100
    internal_security = Column(Float, default=70.0)    # 0-100
    
    # === MILITARY ===
    hp = Column(Integer, default=1_000_000)
    max_hp = Column(Integer, default=1_000_000)
    military_power = Column(Float, default=100.0)
    military_budget_percent = Column(Float, default=3.0)
    
    # === TECHNOLOGY ===
    tech_level = Column(Float, default=50.0)           # 0-100
    research_points = Column(Float, default=0.0)
    nuclear_tech = Column(Boolean, default=False)
    stealth_tech = Column(Boolean, default=False)
    cyber_tech_level = Column(Float, default=30.0)
    
    # === POLITICAL ===
    political_influence = Column(Float, default=50.0)  # 0-100
    un_votes = Column(Integer, default=0)
    sanctions_count = Column(Integer, default=0)
    diplomatic_relations = Column(JSON, default=dict)  # {country_id: relation_score}
    
    # === INFRASTRUCTURE ===
    electricity_capacity = Column(Float, default=100.0)  # percentage of demand
    housing_index = Column(Float, default=70.0)          # 0-100
    
    # === GEOGRAPHY ===
    has_strait = Column(Boolean, default=False)
    strait_name = Column(String(64), nullable=True)
    strait_is_closed = Column(Boolean, default=False)
    is_coastal = Column(Boolean, default=True)
    climate = Column(String(32), default="temperate")   # temperate, arid, arctic, tropical
    
    created_at = Column(DateTime, server_default=func.now())
    last_updated = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    owner = relationship("User", back_populates="country")
    buildings = relationship("Building", back_populates="country")
    military_units = relationship("MilitaryUnit", back_populates="country")
    
    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Building(Base):
    __tablename__ = "buildings"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    country_id = Column(Integer, ForeignKey("countries.id"))
    building_type = Column(String(64))
    quantity = Column(Integer, default=1)
    operational = Column(Boolean, default=True)
    damage_level = Column(Float, default=0.0)   # 0-100
    
    # For time-based construction
    under_construction = Column(Integer, default=0)  # quantity being built
    construction_finish = Column(DateTime, nullable=True)
    
    country = relationship("Country", back_populates="buildings")


class MilitaryUnit(Base):
    __tablename__ = "military_units"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    country_id = Column(Integer, ForeignKey("countries.id"))
    unit_type = Column(String(64))
    quantity = Column(Integer, default=0)
    condition = Column(Float, default=100.0)    # 0-100 operational readiness
    deployed = Column(Boolean, default=False)
    deployment_location = Column(String(128), nullable=True)
    
    country = relationship("Country", back_populates="military_units")


class War(Base):
    __tablename__ = "wars"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    attacker_id = Column(Integer, ForeignKey("countries.id"))
    defender_id = Column(Integer, ForeignKey("countries.id"))
    status = Column(Enum(WarStatus), default=WarStatus.ACTIVE)
    
    # War stats
    attacker_losses = Column(Float, default=0.0)
    defender_losses = Column(Float, default=0.0)
    total_damage_attacker = Column(Float, default=0.0)
    total_damage_defender = Column(Float, default=0.0)
    civilian_casualties = Column(Integer, default=0)
    
    # World reaction
    global_approval = Column(Float, default=0.0)  # -100 to 100
    un_resolution = Column(Boolean, default=False)
    
    # Timestamps
    started_at = Column(DateTime, server_default=func.now())
    ended_at = Column(DateTime, nullable=True)
    ceasefire_until = Column(DateTime, nullable=True)
    
    battle_log = Column(JSON, default=list)  # List of battle events


class Alliance(Base):
    __tablename__ = "alliances"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    country_a_id = Column(Integer, ForeignKey("countries.id"))
    country_b_id = Column(Integer, ForeignKey("countries.id"))
    alliance_type = Column(Enum(AllianceType))
    
    # Treaty terms
    terms = Column(JSON, default=dict)
    economic_benefit = Column(Float, default=0.0)
    
    created_at = Column(DateTime, server_default=func.now())
    expires_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)
    
    __table_args__ = (
        UniqueConstraint("country_a_id", "country_b_id", "alliance_type"),
    )


class MilitaryBase(Base):
    __tablename__ = "military_bases"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    owner_country_id = Column(Integer, ForeignKey("countries.id"))
    host_country_id = Column(Integer, ForeignKey("countries.id"))  # Can be same or allied
    name = Column(String(128))
    is_operational = Column(Boolean, default=True)
    stationed_units = Column(JSON, default=dict)  # {unit_type: quantity}
    
    created_at = Column(DateTime, server_default=func.now())


class EspionageMission(Base):
    __tablename__ = "espionage_missions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    attacker_id = Column(Integer, ForeignKey("countries.id"))
    target_id = Column(Integer, ForeignKey("countries.id"))
    mission_type = Column(String(64))   # spy, sabotage, assassination, cyber, wiretap
    status = Column(String(32), default="pending")  # pending, success, failed, detected
    
    # Details
    units_used = Column(Integer, default=1)
    success_chance = Column(Float)
    damage_dealt = Column(Float, default=0.0)
    intel_gathered = Column(JSON, nullable=True)
    
    created_at = Column(DateTime, server_default=func.now())
    completed_at = Column(DateTime, nullable=True)


class MarketTransaction(Base):
    __tablename__ = "market_transactions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    seller_id = Column(Integer, ForeignKey("countries.id"))
    buyer_id = Column(Integer, ForeignKey("countries.id"), nullable=True)
    item_type = Column(String(64))
    item_category = Column(String(32))  # military, economic, resource
    quantity = Column(Integer, default=1)
    price_per_unit = Column(Float)
    total_price = Column(Float)
    status = Column(String(32), default="open")  # open, completed, cancelled
    
    created_at = Column(DateTime, server_default=func.now())
    completed_at = Column(DateTime, nullable=True)


class WorldMarket(Base):
    __tablename__ = "world_market"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    item_name = Column(String(64), unique=True)
    base_price = Column(Float)
    current_price = Column(Float)
    price_change_24h = Column(Float, default=0.0)
    demand_multiplier = Column(Float, default=1.0)
    supply_level = Column(Float, default=100.0)   # percentage
    
    last_updated = Column(DateTime, server_default=func.now(), onupdate=func.now())


class GlobalEvent(Base):
    __tablename__ = "global_events"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    event_type = Column(String(64))  # revolution, coup, pandemic, market_crash, etc.
    title = Column(String(256))
    description = Column(Text)
    affected_countries = Column(JSON, default=list)
    effects = Column(JSON, default=dict)  # {stat: change}
    is_active = Column(Boolean, default=True)
    
    created_at = Column(DateTime, server_default=func.now())
    expires_at = Column(DateTime, nullable=True)


class NewsItem(Base):
    __tablename__ = "news_items"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    headline = Column(String(256))
    content = Column(Text)
    news_type = Column(String(64))  # war, economy, diplomacy, espionage, event
    related_countries = Column(JSON, default=list)
    importance = Column(Integer, default=1)  # 1-5
    is_published = Column(Boolean, default=False)
    
    created_at = Column(DateTime, server_default=func.now())
    published_at = Column(DateTime, nullable=True)


class ActionLog(Base):
    __tablename__ = "action_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"))
    action_type = Column(String(64))
    action_data = Column(JSON, default=dict)
    ip_hash = Column(String(64), nullable=True)
    suspicious = Column(Boolean, default=False)
    
    created_at = Column(DateTime, server_default=func.now())
    
    user = relationship("User", back_populates="logs")


class SpamLog(Base):
    __tablename__ = "spam_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"))
    action_type = Column(String(64))
    count = Column(Integer, default=1)
    window_start = Column(DateTime, server_default=func.now())


class Technology(Base):
    __tablename__ = "technologies"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    country_id = Column(Integer, ForeignKey("countries.id"))
    tech_name = Column(String(128))
    tech_category = Column(String(64))  # military, economic, nuclear, cyber
    is_researched = Column(Boolean, default=False)
    research_progress = Column(Float, default=0.0)
    research_finish = Column(DateTime, nullable=True)
    
    effects = Column(JSON, default=dict)  # {stat: bonus}
    
    __table_args__ = (UniqueConstraint("country_id", "tech_name"),)


class OilTankerShipment(Base):
    __tablename__ = "oil_tanker_shipments"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    owner_id = Column(Integer, ForeignKey("countries.id"))
    destination_id = Column(Integer, ForeignKey("countries.id"))
    tanker_type = Column(String(32))  # medium, large
    cargo_barrels = Column(Float)
    profit_sender = Column(Float)
    profit_receiver = Column(Float)
    status = Column(String(32), default="transit")  # transit, arrived, destroyed
    
    departure_time = Column(DateTime, server_default=func.now())
    arrival_time = Column(DateTime)
    
    destroyed_by = Column(Integer, nullable=True)  # country_id
