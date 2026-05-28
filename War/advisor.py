"""
ai/advisor.py - AI advisor system and NPC country controller
Provides intelligent recommendations and controls AI countries
"""

import random
from typing import Dict, List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from database.models import Country, Building, MilitaryUnit, War, WarStatus
from config.game_config import (
    ECONOMIC_BUILDINGS, MILITARY_UNITS, GAME_CONSTANTS, TECHNOLOGIES
)


class AIAdvisor:
    """
    Intelligent AI advisor that:
    1. Analyzes country's current state
    2. Provides economic recommendations
    3. Provides military recommendations
    4. Warns about threats
    5. Controls NPC countries
    """

    # Threat levels
    THREAT_NONE = 0
    THREAT_LOW = 1
    THREAT_MEDIUM = 2
    THREAT_HIGH = 3
    THREAT_CRITICAL = 4

    @classmethod
    async def get_full_analysis(cls, db: AsyncSession, country: Country) -> Dict:
        """Complete country analysis with recommendations"""
        economic_analysis = await cls.analyze_economy(db, country)
        military_analysis = await cls.analyze_military(db, country)
        threats = await cls.detect_threats(db, country)
        opportunities = await cls.find_opportunities(db, country)
        priority_actions = cls.prioritize_actions(economic_analysis, military_analysis, threats)
        
        return {
            "economy": economic_analysis,
            "military": military_analysis,
            "threats": threats,
            "opportunities": opportunities,
            "priority_actions": priority_actions,
            "overall_health": cls.calculate_overall_health(country),
        }

    @classmethod
    async def analyze_economy(cls, db: AsyncSession, country: Country) -> Dict:
        """Analyze economic state and provide recommendations"""
        recommendations = []
        warnings = []
        
        # Get buildings
        buildings_result = await db.execute(
            select(Building).where(Building.country_id == country.id)
        )
        buildings = {b.building_type: b.quantity for b in buildings_result.scalars().all()}
        
        # Electricity analysis
        power_plants = buildings.get("power_plant", 0)
        nuclear_plants = buildings.get("nuclear_plant", 0)
        total_electricity = power_plants * 20 + nuclear_plants * 60
        
        if total_electricity < 60:
            warnings.append({
                "level": "HIGH",
                "icon": "⚡",
                "message": "برق کشور ناکافی است",
                "impact": "سود تمام کارخانه‌ها 30% کاهش یافته"
            })
            recommendations.append({
                "action": "buy",
                "item": "power_plant",
                "reason": "ظرفیت برق کشور را افزایش دهید",
                "priority": "URGENT",
                "estimated_roi": "14 روز"
            })
        
        # Housing analysis
        apartments = buildings.get("apartment_complex", 0)
        if apartments < 3 and country.satisfaction < 70:
            recommendations.append({
                "action": "buy",
                "item": "apartment_complex",
                "reason": "کمبود مسکن باعث کاهش رضایت مردم است",
                "priority": "MEDIUM",
                "estimated_roi": "10 روز"
            })
        
        # Oil refinery analysis
        refineries = buildings.get("oil_refinery", 0) + buildings.get("oil_refinery_blue", 0)
        if refineries == 0:
            warnings.append({
                "level": "MEDIUM",
                "icon": "🛢️",
                "message": "کشور فاقد پالایشگاه نفت است",
                "impact": "قیمت سوخت بالا - رضایت مردم کاهش می‌یابد"
            })
            recommendations.append({
                "action": "buy",
                "item": "oil_refinery",
                "reason": "پالایشگاه نفت برای اقتصاد ضروری است",
                "priority": "HIGH"
            })
        
        # Inflation analysis
        if country.inflation_rate > 15:
            warnings.append({
                "level": "HIGH",
                "icon": "📈",
                "message": f"تورم بالا: {country.inflation_rate:.1f}%",
                "impact": "قدرت خرید مردم کاهش یافته، رضایت افت می‌کند"
            })
            recommendations.append({
                "action": "buy",
                "item": "gold_mine",
                "reason": "معدن طلا تورم را کنترل می‌کند",
                "priority": "HIGH"
            })
        
        # Budget analysis
        if country.budget < 1_000_000_000:
            warnings.append({
                "level": "CRITICAL",
                "icon": "💸",
                "message": "بودجه کشور بحرانی است",
                "impact": "امکان خرید تجهیزات وجود ندارد"
            })
        
        # Food stock
        if country.food_stock < 30:
            warnings.append({
                "level": "CRITICAL",
                "icon": "🍞",
                "message": "ذخایر غذایی بحرانی است",
                "impact": "خطر قحطی - شورش احتمالی"
            })
        
        # Satisfaction analysis
        if country.satisfaction < GAME_CONSTANTS["satisfaction_danger"]:
            warnings.append({
                "level": "CRITICAL",
                "icon": "😡",
                "message": f"رضایت مردم خطرناک است: {country.satisfaction:.1f}%",
                "impact": "احتمال شورش و کودتا"
            })
        
        # Nuclear plant uranium check
        if nuclear_plants > 0 and country.uranium_enriched < 100:
            warnings.append({
                "level": "HIGH",
                "icon": "☢️",
                "message": "ذخایر اورانیوم رو به اتمام است",
                "impact": "نیروگاه‌های اتمی ممکن است خاموش شوند"
            })
            if buildings.get("uranium_mine", 0) == 0:
                recommendations.append({
                    "action": "buy",
                    "item": "uranium_mine",
                    "reason": "برای تأمین اورانیوم نیروگاه‌های اتمی",
                    "priority": "HIGH"
                })
        
        return {
            "warnings": warnings,
            "recommendations": recommendations,
            "income_estimate": country.gdp / 365,
            "financial_health": cls._rate_financial_health(country),
        }

    @classmethod
    async def analyze_military(cls, db: AsyncSession, country: Country) -> Dict:
        """Analyze military strength and provide recommendations"""
        recommendations = []
        threats = []
        
        # Get country's military units
        units_result = await db.execute(
            select(MilitaryUnit).where(MilitaryUnit.country_id == country.id)
        )
        units = {u.unit_type: u.quantity for u in units_result.scalars().all()}
        
        # Check for air defense
        has_defense = any(d in units for d in ["patriot", "s300", "thaad"])
        total_defense_capacity = (
            units.get("thaad", 0) * 25 +
            units.get("s300", 0) * 25 +
            units.get("patriot", 0) * 25
        )
        
        if not has_defense:
            threats.append({
                "type": "no_air_defense",
                "level": "CRITICAL",
                "message": "کشور فاقد سیستم پدافند هوایی است",
                "vulnerability": "در برابر تمام حملات هوایی کاملاً آسیب‌پذیر هستید"
            })
            recommendations.append({
                "action": "buy",
                "item": "patriot",
                "reason": "حداقل پدافند پاتریوت برای محافظت اولیه",
                "priority": "URGENT"
            })
        
        # Check enemy threats (find countries at war or hostile)
        active_wars_result = await db.execute(
            select(War).where(
                War.defender_id == country.id,
                War.status == WarStatus.ACTIVE
            )
        )
        active_wars = active_wars_result.scalars().all()
        
        if active_wars:
            threats.append({
                "type": "active_war",
                "level": "CRITICAL",
                "message": f"شما در {len(active_wars)} جنگ فعال هستید",
                "vulnerability": "فوری اقدام کنید"
            })
        
        # Cyber defense analysis
        hackers_needed = units.get("hacker", 0)
        satellites = units.get("anti_hack_satellite", 0)
        if satellites == 0:
            recommendations.append({
                "action": "buy",
                "item": "anti_hack_satellite",
                "reason": "محافظت در برابر حملات سایبری",
                "priority": "MEDIUM"
            })
        
        # Military base check
        has_base = units.get("military_base", 0) > 0
        if not has_base and country.military_power > 100:
            recommendations.append({
                "action": "buy",
                "item": "military_base",
                "reason": "پایگاه نظامی برای نگهداری تجهیزات سنگین ضروری است",
                "priority": "HIGH"
            })
        
        # Offensive capability
        attack_power = sum(
            MILITARY_UNITS.get(u_type, {}).get("damage", 0) * qty
            for u_type, qty in units.items()
            if MILITARY_UNITS.get(u_type, {}).get("category") in ["air", "missile", "drone"]
        )
        
        if attack_power < 50000 and country.budget > 5_000_000_000:
            recommendations.append({
                "action": "buy",
                "item": "f35",
                "reason": "افزایش قدرت حمله هوایی",
                "priority": "LOW"
            })
        
        return {
            "threats": threats,
            "recommendations": recommendations,
            "attack_power": attack_power,
            "defense_capacity": total_defense_capacity,
            "military_strength_rating": cls._rate_military_strength(attack_power, total_defense_capacity),
        }

    @classmethod
    async def detect_threats(cls, db: AsyncSession, country: Country) -> List[Dict]:
        """Detect all active threats to a country"""
        threats = []
        
        # Find countries with low diplomatic relations toward us
        if country.diplomatic_relations:
            for country_id, relation in country.diplomatic_relations.items():
                if relation < 20:
                    result = await db.execute(
                        select(Country).where(Country.id == int(country_id))
                    )
                    hostile = result.scalar_one_or_none()
                    if hostile:
                        threats.append({
                            "type": "diplomatic_threat",
                            "country": hostile.name,
                            "level": "HIGH" if relation < 10 else "MEDIUM",
                            "message": f"روابط با {hostile.name} بسیار بد است"
                        })
        
        # Check strait closure
        if country.has_strait and not country.strait_is_closed:
            # Warn about potential closure
            pass
        
        # Internal stability threats
        if country.rebellion_chance > 50:
            threats.append({
                "type": "internal_rebellion",
                "level": "CRITICAL",
                "message": f"احتمال شورش داخلی: {country.rebellion_chance:.0f}%",
                "action": "نیروی امنیت داخلی افزایش دهید"
            })
        
        return threats

    @classmethod
    async def find_opportunities(cls, db: AsyncSession, country: Country) -> List[Dict]:
        """Find economic and strategic opportunities"""
        opportunities = []
        
        if country.budget > 10_000_000_000:
            opportunities.append({
                "type": "investment",
                "message": "بودجه بالا - بهترین زمان برای سرمایه‌گذاری در زیرساخت",
                "suggested": "نیروگاه اتمی یا معدن طلا"
            })
        
        if country.tech_level > 60 and not country.nuclear_tech:
            opportunities.append({
                "type": "technology",
                "message": "سطح فناوری کافی برای تحقیق هسته‌ای",
                "suggested": "تحقیق هسته‌ای پیشرفته"
            })
        
        if country.oil_reserves > 5000 and country.is_coastal:
            opportunities.append({
                "type": "trade",
                "message": "ذخایر نفتی بالا + دسترسی به دریا",
                "suggested": "نفتکش بخرید و نفت صادر کنید"
            })
        
        return opportunities

    @staticmethod
    def prioritize_actions(
        economic: Dict, military: Dict, threats: List[Dict]
    ) -> List[str]:
        """Generate prioritized action list"""
        actions = []
        
        critical_econ = [w for w in economic.get("warnings", []) if w["level"] == "CRITICAL"]
        critical_mil = [t for t in military.get("threats", []) if t["level"] == "CRITICAL"]
        critical_threats = [t for t in threats if t["level"] == "CRITICAL"]
        
        if critical_econ:
            for w in critical_econ[:2]:
                actions.append(f"🔴 فوری - اقتصادی: {w['message']}")
        
        if critical_mil:
            for t in critical_mil[:2]:
                actions.append(f"🔴 فوری - نظامی: {t['message']}")
        
        if critical_threats:
            for t in critical_threats[:2]:
                actions.append(f"🔴 فوری - تهدید: {t['message']}")
        
        if not actions:
            actions.append("✅ وضعیت کلی کشور مناسب است")
        
        return actions

    @staticmethod
    def calculate_overall_health(country: Country) -> str:
        score = 0
        score += min(30, country.satisfaction * 0.3)
        score += min(20, (country.budget / 10_000_000_000) * 20)
        score += min(20, country.military_power * 0.2)
        score += min(15, country.tech_level * 0.15)
        score += min(15, country.internal_security * 0.15)
        
        if score >= 80: return "🌟 عالی"
        if score >= 60: return "✅ خوب"
        if score >= 40: return "⚠️ متوسط"
        if score >= 20: return "❌ بد"
        return "💀 بحرانی"

    @staticmethod
    def _rate_financial_health(country: Country) -> str:
        if country.budget > 50_000_000_000: return "💰💰💰 ثروتمند"
        if country.budget > 10_000_000_000: return "💰💰 مستقر"
        if country.budget > 1_000_000_000:  return "💰 کافی"
        if country.budget > 100_000_000:    return "⚠️ ضعیف"
        return "❌ ورشکستگی"

    @staticmethod
    def _rate_military_strength(attack: float, defense: int) -> str:
        total = attack + defense * 100
        if total > 500000: return "⚔️⚔️⚔️ ابرقدرت"
        if total > 200000: return "⚔️⚔️ قوی"
        if total > 50000:  return "⚔️ متوسط"
        if total > 10000:  return "🛡️ ضعیف"
        return "💀 بی‌دفاع"


class NPCController:
    """
    AI controller for NPC countries.
    Makes intelligent decisions for countries without human players.
    """

    @classmethod
    async def run_ai_turn(cls, db: AsyncSession, country: Country):
        """Execute one AI decision cycle for an NPC country"""
        if not country.is_ai_controlled:
            return
        
        advisor_data = await AIAdvisor.get_full_analysis(db, country)
        
        # Priority: Fix critical issues first
        await cls._handle_critical_issues(db, country, advisor_data)
        
        # Economic decisions
        await cls._make_economic_decisions(db, country, advisor_data)
        
        # Military decisions
        await cls._make_military_decisions(db, country, advisor_data)

    @classmethod
    async def _handle_critical_issues(cls, db: AsyncSession, country: Country, analysis: Dict):
        """Handle critical issues immediately"""
        for warning in analysis["economy"].get("warnings", []):
            if warning["level"] == "CRITICAL":
                if "бюджет" in warning.get("message", "") or "بودجه" in warning.get("message", ""):
                    # Emergency austerity
                    country.military_budget_percent = max(1.0, country.military_budget_percent - 1)
                    logger.info(f"AI {country.name}: emergency austerity")

    @classmethod
    async def _make_economic_decisions(cls, db: AsyncSession, country: Country, analysis: Dict):
        """AI economic decision making"""
        recs = analysis["economy"].get("recommendations", [])
        
        for rec in recs[:2]:  # Process up to 2 recommendations per turn
            if rec["priority"] in ["URGENT", "HIGH"]:
                item = rec.get("item")
                if item and item in ECONOMIC_BUILDINGS:
                    config = ECONOMIC_BUILDINGS[item]
                    price = config["price"]
                    
                    if country.budget >= price * 1.5:  # Keep 50% buffer
                        # Check max count
                        current_result = await db.execute(
                            select(Building).where(
                                Building.country_id == country.id,
                                Building.building_type == item
                            )
                        )
                        current = current_result.scalar_one_or_none()
                        current_qty = current.quantity if current else 0
                        max_count = config.get("max_count", 10)
                        
                        if current_qty < max_count:
                            country.budget -= price
                            if current:
                                current.quantity += 1
                            else:
                                new_building = Building(
                                    country_id=country.id,
                                    building_type=item,
                                    quantity=1
                                )
                                db.add(new_building)
                            logger.info(f"AI {country.name} bought {item}")

    @classmethod
    async def _make_military_decisions(cls, db: AsyncSession, country: Country, analysis: Dict):
        """AI military decision making"""
        military_threats = analysis["military"].get("threats", [])
        
        # If critical military threat, buy defenses
        for threat in military_threats:
            if threat["level"] == "CRITICAL" and threat["type"] == "no_air_defense":
                patriot_price = MILITARY_UNITS["patriot"]["price"]
                if country.budget >= patriot_price * 2:
                    country.budget -= patriot_price
                    
                    current_result = await db.execute(
                        select(MilitaryUnit).where(
                            MilitaryUnit.country_id == country.id,
                            MilitaryUnit.unit_type == "patriot"
                        )
                    )
                    current = current_result.scalar_one_or_none()
                    if current:
                        current.quantity += 1
                    else:
                        new_unit = MilitaryUnit(
                            country_id=country.id,
                            unit_type="patriot",
                            quantity=1
                        )
                        db.add(new_unit)
                    logger.info(f"AI {country.name} bought patriot defense")
        
        # If country is very aggressive and has enough military, might attack a weak neighbor
        if (country.military_power > GAME_CONSTANTS["ai_aggression_threshold"] and
                country.satisfaction > 60 and country.budget > 5_000_000_000):
            
            # Look for weak targets
            targets_result = await db.execute(
                select(Country).where(
                    Country.hp < 500_000,
                    Country.id != country.id,
                    Country.status != "destroyed"
                )
            )
            weak_targets = targets_result.scalars().all()
            
            if weak_targets and random.random() < 0.1:  # 10% chance per tick
                target = random.choice(weak_targets)
                logger.info(f"AI {country.name} might attack {target.name}")
                # Would trigger attack through military engine
