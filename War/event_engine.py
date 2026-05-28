"""
events/event_engine.py - Global events and world news generation
"""

import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from database.models import Country, GlobalEvent, NewsItem
from config.game_config import RANDOM_EVENTS, SEASON_EFFECTS


NEWS_TEMPLATES = {
    "war_started": [
        "🚨 {attacker} به {defender} حمله کرد! جنگ آغاز شد!",
        "⚔️ نیروهای {attacker} مرزهای {defender} را رد کردند",
        "💥 حمله ناگهانی {attacker} به {defender} جهان را شوکه کرد",
    ],
    "war_ended": [
        "🕊️ جنگ بین {a} و {b} به پایان رسید",
        "✌️ آتش‌بس بین {a} و {b} اعلام شد",
    ],
    "nuke_used": [
        "☢️ هشدار هسته‌ای: {attacker} بمب اتم به {target} پرتاب کرد!",
        "🌡️ بحران هسته‌ای جهانی: {attacker} سلاح هسته‌ای استفاده کرد!",
    ],
    "sanction": [
        "📋 تحریم‌های جدید علیه {target} توسط {sender} اعمال شد",
        "🚫 {sender} روابط اقتصادی با {target} را قطع کرد",
    ],
    "coup": [
        "⚔️ کودتا در {country}! دولت سرنگون شد!",
        "🔥 بحران سیاسی در {country} - کودتا گزارش شده است",
    ],
    "economic_crisis": [
        "📉 بحران اقتصادی در {country} - ارزش پول ملی سقوط کرد",
        "💸 ورشکستگی اقتصادی {country} اقتصاد منطقه را تهدید می‌کند",
    ],
    "alliance": [
        "🤝 {a} و {b} پیمان نظامی امضا کردند",
        "🌐 اتحاد استراتژیک جدید: {a} - {b}",
    ],
    "espionage_exposed": [
        "🕵️ {attacker} متهم به جاسوسی علیه {target} شد",
        "💻 حمله سایبری {attacker} به {target} افشا شد",
    ],
    "rebellion": [
        "🔥 شورش گسترده در {country}! مردم به خیابان‌ها آمدند",
        "💥 اعتراضات خونین در {country}",
    ],
    "pandemic": [
        "🦠 بیماری همه‌گیر جدید از {country} آغاز شد - هشدار جهانی!",
        "😷 سازمان بهداشت جهانی: بحران بهداشتی اعلام شد",
    ],
    "market_news": [
        "📈 قیمت نفت جهانی {percent}% افزایش یافت",
        "📉 بازارهای سهام جهانی {percent}% کاهش داشت",
        "💹 اورانیوم: رکورد جدید قیمت در بازارهای جهانی",
    ],
}


class EventEngine:
    """Global event and news generation system"""

    @classmethod
    async def run_event_tick(cls, db: AsyncSession) -> List[Dict]:
        """Process random global events for this tick"""
        generated_events = []
        
        # Get all active countries
        countries_result = await db.execute(
            select(Country).where(Country.hp > 0)
        )
        countries = countries_result.scalars().all()
        
        for country in countries:
            events_for_country = await cls.check_country_events(db, country)
            generated_events.extend(events_for_country)
        
        # Global events (affect all countries)
        global_events = await cls.check_global_events(db, countries)
        generated_events.extend(global_events)
        
        return generated_events

    @classmethod
    async def check_country_events(cls, db: AsyncSession, country: Country) -> List[Dict]:
        """Check and trigger events for a specific country"""
        events = []
        
        for event_key, event_config in RANDOM_EVENTS.items():
            # Check probability
            if random.random() > event_config.get("probability", 0.01):
                continue
            
            # Check conditions
            conditions = event_config.get("trigger_condition", {})
            if not cls._check_conditions(country, conditions):
                continue
            
            # Apply effects
            effects = event_config.get("effects", {})
            cls._apply_effects(country, effects)
            
            # Generate news
            message = event_config["message"].format(
                country=country.name,
                a=country.name,
                b="unknown"
            )
            
            news = NewsItem(
                headline=event_config["name"],
                content=message,
                news_type="event",
                related_countries=[country.id],
                importance=3,
            )
            db.add(news)
            
            event_data = {
                "type": event_key,
                "country": country.name,
                "message": message,
                "effects": effects,
            }
            events.append(event_data)
            
            logger.info(f"Event triggered: {event_key} in {country.name}")
            break  # Max 1 event per country per tick
        
        return events

    @classmethod
    async def check_global_events(cls, db: AsyncSession, countries: List[Country]) -> List[Dict]:
        """Check for global events affecting all countries"""
        events = []
        
        # Global market crash (rare)
        if random.random() < 0.001:  # 0.1% per tick
            for country in countries:
                country.budget *= 0.85
                country.inflation_rate += 5
                country.satisfaction -= 10
            
            news = NewsItem(
                headline="📉 سقوط بازارهای جهانی",
                content="بازارهای مالی جهانی با بزرگ‌ترین سقوط دهه مواجه شدند!",
                news_type="economy",
                related_countries=[c.id for c in countries],
                importance=5,
            )
            db.add(news)
            events.append({"type": "global_market_crash", "message": "سقوط بازارهای جهانی"})
        
        # Global pandemic (very rare)
        if random.random() < 0.0002:
            for country in countries:
                country.satisfaction -= 15
                country.population_growth -= 1.5
                country.gdp *= 0.9
            
            news = NewsItem(
                headline="🦠 بیماری همه‌گیر جهانی",
                content="سازمان بهداشت جهانی وضعیت اضطراری اعلام کرد!",
                news_type="event",
                related_countries=[c.id for c in countries],
                importance=5,
            )
            db.add(news)
            events.append({"type": "global_pandemic", "message": "بیماری همه‌گیر جهانی"})
        
        return events

    @staticmethod
    def _check_conditions(country: Country, conditions: Dict) -> bool:
        """Check if event conditions are met"""
        for condition, value in conditions.items():
            if condition == "rebellion_chance" and country.rebellion_chance < value:
                return False
            if condition == "at_war" and value and country.status.value != "at_war":
                return False
            if condition == "climate" and country.climate != value:
                return False
            if condition == "internal_security" and country.internal_security > value:
                return False
        return True

    @staticmethod
    def _apply_effects(country: Country, effects: Dict):
        """Apply event effects to a country"""
        for stat, change in effects.items():
            if stat == "satisfaction":
                country.satisfaction = max(0, min(100, country.satisfaction + change))
            elif stat == "rebellion_chance":
                country.rebellion_chance = max(0, min(100, country.rebellion_chance + change))
            elif stat == "budget":
                if isinstance(change, float) and abs(change) < 1:
                    country.budget *= (1 + change)
                else:
                    country.budget += change
            elif stat == "gdp":
                if isinstance(change, float) and abs(change) < 1:
                    country.gdp *= (1 + change)
            elif stat == "political_influence":
                country.political_influence = max(0, min(100, country.political_influence + change))
            elif stat == "internal_security":
                country.internal_security = max(0, min(100, country.internal_security + change))
            elif stat == "hp":
                country.hp = max(0, country.hp + change)
            elif stat == "gold_stock":
                country.gold_stock += change
            elif stat == "food_stock":
                country.food_stock = max(0, min(100, country.food_stock + change))
            elif stat == "water_level":
                country.water_level = max(0, min(100, country.water_level + change))
            elif stat == "inflation_rate":
                country.inflation_rate = max(0, country.inflation_rate + change)

    @classmethod
    async def generate_news_message(
        cls,
        db: AsyncSession,
        news_type: str,
        context: Dict,
        importance: int = 3
    ) -> NewsItem:
        """Generate a news item for a specific event"""
        templates = NEWS_TEMPLATES.get(news_type, ["{message}"])
        template = random.choice(templates)
        
        try:
            headline = template.format(**context)
        except KeyError:
            headline = template
        
        news = NewsItem(
            headline=headline,
            content=headline,
            news_type=news_type.split("_")[0],
            related_countries=list(context.get("country_ids", [])),
            importance=importance,
        )
        db.add(news)
        return news

    @classmethod
    async def apply_season_effects(cls, db: AsyncSession):
        """Apply seasonal effects to all countries"""
        month = datetime.utcnow().month
        if month in [12, 1, 2]:
            season = "winter"
        elif month in [3, 4, 5]:
            season = "spring"
        elif month in [6, 7, 8]:
            season = "summer"
        else:
            season = "autumn"
        
        effects = SEASON_EFFECTS.get(season, {})
        if not effects:
            return
        
        countries_result = await db.execute(select(Country))
        countries = countries_result.scalars().all()
        
        for country in countries:
            # Winter gas crisis
            if season == "winter":
                from database.models import Building
                gas_result = await db.execute(
                    select(Building).where(
                        Building.country_id == country.id,
                        Building.building_type == "gas_refinery"
                    )
                )
                gas_buildings = gas_result.scalar_one_or_none()
                has_enough_gas = gas_buildings and gas_buildings.quantity >= 2
                
                if not has_enough_gas:
                    country.satisfaction -= 5
                    country.rebellion_chance += 2
        
        logger.info(f"Season effects applied: {season}")
