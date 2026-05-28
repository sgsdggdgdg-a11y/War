"""
config/game_config.py - Complete game configuration
All items, prices, effects, and game constants
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


# ═══════════════════════════════════════════════════
# ECONOMIC BUILDINGS
# ═══════════════════════════════════════════════════

ECONOMIC_BUILDINGS = {
    "oil_refinery_blue": {
        "name": "🔵 پالایشگاه نفت آبی",
        "price": 500_000_000,
        "max_count": 10,
        "daily_income": 300_000_000,
        "requires": ["electricity", "skilled_workers"],
        "description": "پالایشگاه پیشرفته با بازده بالا",
        "effects": {
            "exports": +0.05,
        },
        "penalties": {
            "no_electricity": {"daily_income_mult": 0.5},
            "sanctioned": {"daily_income_mult": 0.6},
        }
    },
    "oil_refinery": {
        "name": "🛢️ پالایشگاه نفت",
        "price": 50_000_000,
        "max_count": 5,
        "daily_income": 35_000_000,
        "description": "پالایشگاه استاندارد نفت",
        "effects": {
            "satisfaction": +2,
        },
        "penalties": {
            "shortage": {"satisfaction": -5, "rebellion_chance": +3}
        }
    },
    "gas_refinery": {
        "name": "⛽ پالایشگاه گاز",
        "price": 100_000_000,
        "max_count": 5,
        "daily_income": 50_000_000,
        "description": "تأمین گاز برای گرمایش و صنعت",
        "penalties": {
            "winter_shortage": {"satisfaction": -8, "rebellion_chance": +5}
        }
    },
    "power_plant": {
        "name": "⚡ نیروگاه برق",
        "price": 200_000_000,
        "max_count": 5,
        "daily_income": 100_000_000,
        "electricity_output": 20.0,  # percentage
        "description": "تأمین برق کشور",
        "penalties": {
            "shortage": {"factory_income_mult": 0.7, "satisfaction": -10, "rebellion_chance": +8}
        }
    },
    "nuclear_plant": {
        "name": "☢️ نیروگاه اتمی",
        "price": 2_000_000_000,
        "max_count": 3,
        "daily_income": 750_000_000,
        "electricity_output": 60.0,
        "uranium_daily_cost": 2.0,  # kg/day
        "build_time_hours": 48,
        "description": "نیروگاه هسته‌ای قدرتمند",
        "penalties": {
            "no_uranium": {"operational": False},
            "attacked": {"pollution": +50, "satisfaction": -40}
        }
    },
    "gold_mine": {
        "name": "⛏️ معدن طلا",
        "price": 500_000_000,
        "max_count": 5,
        "daily_income": 250_000_000,
        "description": "استخراج طلا برای ذخایر ملی",
        "effects": {
            "inflation_rate": -0.5,
            "currency_value": +5,
        }
    },
    "uranium_mine": {
        "name": "☢️ معدن اورانیوم",
        "price": 5_000_000_000,
        "max_count": 2,
        "daily_uranium": 10.0,  # kg/day
        "requires": ["nuclear_scientist"],
        "build_time_hours": 72,
        "description": "استخراج و غنی‌سازی اورانیوم",
        "penalties": {
            "no_scientist": {"operational": False}
        }
    },
    "nuclear_scientist": {
        "name": "🔬 دانشمند هسته‌ای",
        "price": 100_000_000,
        "max_count": 10,
        "is_personnel": True,
        "description": "متخصص هسته‌ای برای معادن و بمب",
        "effects": {
            "enrichment_speed": +20,  # percentage
            "explosion_risk": -30,
        }
    },
    "passenger_plane": {
        "name": "✈️ هواپیمای مسافربری",
        "price": 100_000_000,
        "max_count": 10,
        "daily_income": 25_000_000,
        "description": "خطوط هوایی تجاری",
        "penalties": {
            "war": {"daily_income_mult": 0.4},
            "insecure": {"daily_income_mult": 0.5},
        }
    },
    "apartment_complex": {
        "name": "🏢 مجتمع آپارتمانی",
        "price": 500_000_000,
        "max_count": 10,
        "daily_income": 150_000_000,
        "description": "مسکن برای مردم",
        "effects": {
            "satisfaction": +5,
            "rebellion_chance": -3,
            "housing_index": +10,
        }
    },
    "oil_tanker_medium": {
        "name": "🚢 نفتکش متوسط",
        "price": 500_000_000,
        "max_count": 5,
        "profit_sender": 250_000_000,
        "profit_receiver": 150_000_000,
        "requires_coastal": True,
        "description": "انتقال نفت به کشورهای دیگر",
    },
    "oil_tanker_large": {
        "name": "🛳️ نفتکش بزرگ",
        "price": 1_000_000_000,
        "max_count": 5,
        "profit_sender": 500_000_000,
        "profit_receiver": 250_000_000,
        "requires_coastal": True,
        "description": "انتقال حجم بزرگ نفت",
    },
    "cruise_ship": {
        "name": "🚢 کشتی تفریحی",
        "price": 10_000_000_000,
        "max_count": 2,
        "daily_income": 3_000_000_000,
        "requires": ["high_security", "high_satisfaction"],
        "description": "گردشگری دریایی لوکس",
        "penalties": {
            "war": {"daily_income_mult": 0.3},
        }
    },
}

# ═══════════════════════════════════════════════════
# MILITARY UNITS
# ═══════════════════════════════════════════════════

MILITARY_UNITS = {
    # === INFRASTRUCTURE ===
    "military_base": {
        "name": "🏗️ پایگاه نظامی",
        "price": 300_000_000,
        "category": "infrastructure",
        "description": "ضروری برای نگهداری تجهیزات سنگین",
        "effects": {
            "unlocks_heavy_equipment": True,
            "ally_support_chance": 0.05,
        }
    },
    
    # === NAVAL ===
    "warship": {
        "name": "⚓ ناو جنگی",
        "price": 700_000_000,
        "category": "naval",
        "damage": 5000,
        "defense": 3000,
        "requires": ["military_base"],
        "description": "ناو جنگی برای عملیات دریایی",
        "can_carry": ["missiles", "drones", "fighter_jets", "special_forces"],
    },
    "naval_mine": {
        "name": "💣 مین دریایی",
        "price": 100_000_000,
        "category": "naval",
        "pack_size": 10,
        "description": "هر 10 مین یک ناو را نابود می‌کند",
        "coastal_only": True,
    },
    
    # === FIGHTER JETS ===
    "f16": {
        "name": "✈️ F-16",
        "price": 35_000_000,
        "category": "air",
        "damage": 1500,
        "speed": 2.0,
        "stealth": False,
    },
    "f18": {
        "name": "✈️ F-18",
        "price": 55_000_000,
        "category": "air",
        "damage": 2000,
        "speed": 1.8,
        "carrier_capable": True,
        "stealth": False,
    },
    "f35": {
        "name": "✈️ F-35",
        "price": 75_000_000,
        "category": "air",
        "damage": 3500,
        "speed": 1.6,
        "stealth": True,
        "radar_evasion": 0.7,
    },
    "su35": {
        "name": "✈️ سوخو-35",
        "price": 60_000_000,
        "category": "air",
        "damage": 2500,
        "speed": 2.5,
        "stealth": False,
    },
    "f22_raptor": {
        "name": "✈️ F-22 Raptor",
        "price": 100_000_000,
        "category": "air",
        "damage": 5000,
        "speed": 2.25,
        "stealth": True,
        "radar_evasion": 0.9,
        "description": "برترین جنگنده در بازی",
    },
    
    # === GROUND FORCES ===
    "delta_force": {
        "name": "🪖 دلتافورس",
        "price": 50_000_000,
        "category": "ground",
        "pack_size": 1000,
        "damage_per_100": 1000,
        "description": "نیروهای ویژه زمینی",
    },
    "special_forces": {
        "name": "🗡️ نیروی ویژه",
        "price": 60_000_000,
        "category": "ground",
        "pack_size": 1000,
        "missions": ["assassination", "sabotage", "infiltration"],
        "description": "مأموریت‌های محرمانه",
    },
    "internal_security": {
        "name": "🛡️ نیروی امنیت داخلی",
        "price": 30_000_000,
        "category": "ground",
        "pack_size": 1000,
        "counter_ratio": 1.5,  # 1500 stop 1000 special forces
        "description": "دفاع در برابر نیروی ویژه دشمن",
    },
    
    # === HELICOPTERS ===
    "blackhawk": {
        "name": "🚁 بلک هاوک",
        "price": 200_000_000,
        "category": "air",
        "capacity": 100,  # troops
        "carries": "delta_force",
        "armor": "medium",
        "description": "حمل نیرو با مقاومت بالا",
    },
    
    # === MISSILES ===
    "mgm140": {
        "name": "🚀 MGM-140",
        "price": 100_000_000,
        "category": "missile",
        "damage": 3000,
        "range_km": 800,
    },
    "fattah": {
        "name": "🚀 فتاح",
        "price": 85_000_000,
        "category": "missile",
        "damage": 2000,
        "speed": "hypersonic",
        "intercept_difficulty": 0.8,
    },
    "sejil": {
        "name": "🚀 سجیل",
        "price": 95_000_000,
        "category": "missile",
        "damage": 2500,
        "range_km": 2000,
    },
    "sm65_atlas": {
        "name": "🚀 SM-65 Atlas",
        "price": 200_000_000,
        "category": "missile",
        "damage": 5000,
        "range_km": 10000,
        "can_carry_nuke": True,
    },
    
    # === BOMBERS ===
    "b52": {
        "name": "💣 B-52",
        "price": 100_000_000,
        "category": "air",
        "damage": 8000,
        "payload": ["atomic_bomb", "bunker_buster"],
        "max_payload": {"atomic_bomb": 1, "bunker_buster": 5},
    },
    "b2": {
        "name": "💣 B-2",
        "price": 200_000_000,
        "category": "air",
        "damage": 12000,
        "stealth": True,
        "radar_evasion": 0.95,
        "payload": ["atomic_bomb", "bunker_buster"],
        "max_payload": {"atomic_bomb": 1, "bunker_buster": 10},
    },
    
    # === BOMBS ===
    "bunker_buster": {
        "name": "💣 بمب سنگرشکن",
        "price": 250_000_000,
        "category": "bomb",
        "damage": 7000,
    },
    "atomic_bomb": {
        "name": "☢️ بمب اتم",
        "price": 2_000_000_000,
        "category": "bomb",
        "damage_percent": 0.25,  # 25% of target HP
        "uranium_cost": 5_000_000,  # kg
        "build_time_hours": 168,   # 7 days
        "effects": {
            "target_satisfaction": -60,
            "global_crisis": True,
            "sanctions": True,
            "nuclear_fallout": True,
        }
    },
    
    # === DRONES ===
    "shahed_drone": {
        "name": "🛸 شاهد",
        "price": 20_000_000,
        "category": "drone",
        "damage": 1000,
        "stealth": False,
    },
    "mq9": {
        "name": "🛸 MQ-9",
        "price": 80_000_000,
        "category": "drone",
        "damage": 2000,
        "precision": 0.9,
    },
    "spy_drone": {
        "name": "🔍 پهباد جاسوسی",
        "price": 25_000_000,
        "category": "drone",
        "is_spy": True,
        "intel_reveals": ["budget", "forces", "satisfaction", "rebellion", "equipment", "resources"],
    },
    
    # === CYBER / INTELLIGENCE ===
    "hacker": {
        "name": "💻 هکر",
        "price": 15_000_000,
        "category": "cyber",
        "capabilities": [
            "destroy_spy_drone",
            "economic_hack",
            "cyber_attack",
            "power_outage",
            "steal_intel"
        ],
    },
    "anti_hack_satellite": {
        "name": "🛰️ ماهواره ضد هک",
        "price": 100_000_000,
        "category": "cyber",
        "blocks_hackers": 4,
        "description": "هر ماهواره جلوی 4 هکر را می‌گیرد",
    },
    
    # === AIR DEFENSE ===
    "patriot": {
        "name": "🛡️ پاتریوت",
        "price": 100_000_000,
        "category": "defense",
        "intercepts": ["drones", "aircraft"],
        "max_intercepts": 25,
    },
    "s300": {
        "name": "🛡️ S-300",
        "price": 200_000_000,
        "category": "defense",
        "intercepts": ["drones", "fattah", "sejil", "aircraft"],
        "max_intercepts": 25,
    },
    "thaad": {
        "name": "🛡️ THAAD",
        "price": 500_000_000,
        "category": "defense",
        "intercepts": ["all_missiles", "all_drones", "aircraft"],
        "max_intercepts": 25,
        "description": "بهترین سیستم پدافند",
    },
}


# ═══════════════════════════════════════════════════
# TECHNOLOGIES
# ═══════════════════════════════════════════════════

TECHNOLOGIES = {
    "stealth_tech": {
        "name": "🔮 فناوری استلث",
        "category": "military",
        "research_cost": 500_000_000,
        "research_time_hours": 72,
        "effects": {"stealth_bonus": +20, "radar_evasion": +0.2},
        "unlocks": ["next_gen_fighter", "stealth_drone"],
    },
    "next_gen_fighter": {
        "name": "✈️ جنگنده نسل جدید",
        "category": "military",
        "requires": ["stealth_tech"],
        "research_cost": 2_000_000_000,
        "research_time_hours": 120,
        "effects": {"air_damage": +50},
    },
    "hypersonic_missile": {
        "name": "🚀 موشک مافوق‌صوت",
        "category": "military",
        "research_cost": 1_000_000_000,
        "research_time_hours": 96,
        "effects": {"missile_speed": +100, "intercept_difficulty": +0.3},
    },
    "cyber_warfare": {
        "name": "💻 جنگ سایبری",
        "category": "cyber",
        "research_cost": 300_000_000,
        "research_time_hours": 48,
        "effects": {"hacker_effectiveness": +40, "cyber_defense": +30},
    },
    "advanced_nuclear": {
        "name": "☢️ هسته‌ای پیشرفته",
        "category": "nuclear",
        "requires": ["nuclear_tech"],
        "research_cost": 5_000_000_000,
        "research_time_hours": 240,
        "effects": {"uranium_efficiency": +50, "bomb_damage": +30},
    },
    "economic_diversification": {
        "name": "💹 تنوع اقتصادی",
        "category": "economic",
        "research_cost": 200_000_000,
        "research_time_hours": 36,
        "effects": {"gdp_bonus": +15, "recession_resistance": +30},
    },
    "renewable_energy": {
        "name": "🌱 انرژی تجدیدپذیر",
        "category": "economic",
        "research_cost": 400_000_000,
        "research_time_hours": 60,
        "effects": {"electricity_capacity": +30, "pollution": -20},
    },
}

# ═══════════════════════════════════════════════════
# WORLD ORGANIZATIONS
# ═══════════════════════════════════════════════════

WORLD_ORGANIZATIONS = {
    "un": {
        "name": "🌐 سازمان ملل",
        "membership_cost": 100_000_000,
        "benefits": {
            "diplomatic_shield": True,
            "sanction_reduction": 0.2,
            "global_influence": +10,
        },
        "votes_required_for_resolution": 5,
    },
    "nato": {
        "name": "⚔️ ناتو",
        "membership_cost": 500_000_000,
        "requirements": {"tech_level": 60, "military_power": 200},
        "benefits": {
            "collective_defense": True,
            "military_bonus": +20,
            "intelligence_sharing": True,
        },
    },
    "brics": {
        "name": "🤝 بریکس",
        "membership_cost": 200_000_000,
        "benefits": {
            "trade_bonus": +15,
            "sanction_immunity": 0.3,
            "economic_support": True,
        },
    },
    "opec": {
        "name": "🛢️ اوپک",
        "membership_cost": 300_000_000,
        "requirements": {"oil_reserves": 5000},
        "benefits": {
            "oil_price_control": True,
            "oil_export_bonus": +25,
        },
    },
}

# ═══════════════════════════════════════════════════
# GLOBAL EVENTS
# ═══════════════════════════════════════════════════

RANDOM_EVENTS = {
    "revolution": {
        "name": "🔥 انقلاب",
        "probability": 0.02,
        "effects": {"satisfaction": -30, "rebellion_chance": +50, "budget": -0.2},
        "message": "یک انقلاب در {country} در حال شکل‌گیری است!",
    },
    "coup": {
        "name": "⚔️ کودتا",
        "probability": 0.01,
        "effects": {"political_influence": -40, "internal_security": -30},
        "message": "کودتا در {country}! دولت سرنگون شد!",
    },
    "pandemic": {
        "name": "🦠 بیماری همه‌گیر",
        "probability": 0.005,
        "effects": {"satisfaction": -20, "gdp": -0.15, "population_growth": -2},
        "global": True,
        "message": "🚨 بیماری همه‌گیر جدید گزارش شده است!",
    },
    "market_crash": {
        "name": "📉 سقوط بازار",
        "probability": 0.03,
        "effects": {"budget": -0.25, "gdp": -0.2, "inflation_rate": +5},
        "global": True,
        "message": "📉 بازارهای جهانی در حال سقوط هستند!",
    },
    "rebellion": {
        "name": "💥 شورش",
        "probability": 0.04,
        "trigger_condition": {"rebellion_chance": 30},
        "effects": {"satisfaction": -25, "internal_security": -20},
        "message": "شورش در خیابان‌های {country}!",
    },
    "terrorist_attack": {
        "name": "💣 حمله تروریستی",
        "probability": 0.03,
        "trigger_condition": {"internal_security": 40},
        "effects": {"satisfaction": -15, "hp": -10000},
        "message": "حمله تروریستی در {country}!",
    },
    "new_mineral_found": {
        "name": "💎 کشف معدن جدید",
        "probability": 0.02,
        "effects": {"gold_stock": +5000, "gdp": +0.1},
        "message": "ذخایر معدنی جدید در {country} کشف شد!",
    },
    "peace_deal": {
        "name": "🕊️ توافق صلح",
        "probability": 0.03,
        "trigger_condition": {"at_war": True},
        "message": "فرصت توافق صلح برای {country}!",
    },
    "drought": {
        "name": "🌵 خشکسالی",
        "probability": 0.04,
        "trigger_condition": {"climate": "arid"},
        "effects": {"food_stock": -30, "satisfaction": -10, "water_level": -20},
        "message": "خشکسالی شدید در {country}!",
    },
    "storm": {
        "name": "🌪️ طوفان",
        "probability": 0.05,
        "effects": {"exports": -0.1, "buildings_damage": 5},
        "message": "طوفان شدید به {country} آسیب رساند!",
    },
}

# ═══════════════════════════════════════════════════
# STRAITS
# ═══════════════════════════════════════════════════

STRAITS = {
    "strait_of_hormuz": {
        "name": "🚢 تنگه هرمز",
        "controller": "iran",
        "oil_dependent_countries": ["all_gulf"],
        "closure_effect": {"target_daily_income": -0.45},
    },
    "bab_al_mandeb": {
        "name": "🚢 باب‌المندب",
        "controller": "yemen",
        "closure_effect": {"target_daily_income": -0.30},
    },
    "strait_of_gibraltar": {
        "name": "🚢 تنگه جبرالطار",
        "controller": "spain",
        "closure_effect": {"target_daily_income": -0.25},
    },
}

# ═══════════════════════════════════════════════════
# GAME CONSTANTS
# ═══════════════════════════════════════════════════

GAME_CONSTANTS = {
    "starting_budget": 5_000_000_000,
    "starting_hp": 1_000_000,
    "starting_satisfaction": 90.0,
    "starting_military_power": 100.0,
    
    # AI thresholds
    "satisfaction_danger": 40.0,
    "rebellion_trigger": 30.0,
    "electricity_crisis": 30.0,
    "food_crisis": 20.0,
    
    # War
    "civilian_casualty_rate": 0.001,
    "war_satisfaction_penalty": -2,
    "war_gdp_penalty": -0.05,
    
    # Economy
    "inflation_daily_change": 0.1,
    "sanction_trade_reduction": 0.4,
    
    # AI Decision-making
    "ai_aggression_threshold": 70.0,  # above this, AI might attack
    "ai_economy_threshold": 30.0,     # below this, AI focuses on economy
}

# Season effects on the game
SEASON_EFFECTS = {
    "winter": {
        "gas_consumption": +40,
        "electricity_consumption": +30,
        "satisfaction_without_gas": -15,
        "military_effectiveness": -10,
    },
    "summer": {
        "electricity_consumption": +20,
        "water_consumption": +30,
        "drought_risk": +15,
    },
    "spring": {
        "satisfaction": +3,
        "food_production": +20,
    },
    "autumn": {
        "storm_risk": +10,
        "food_production": +10,
    },
}
