"""
economy/economy_engine.py - Dynamic economy system with real market simulation
"""

import random
import math
from datetime import datetime
from typing import Dict, List, Tuple, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from database.models import Country, Building, WorldMarket
from config.game_config import ECONOMIC_BUILDINGS, GAME_CONSTANTS, SEASON_EFFECTS


class EconomyEngine:
    """
    Real-time dynamic economy engine.
    - Dynamic pricing based on supply/demand
    - Inflation simulation
    - Recession/growth cycles
    - Sanction effects
    - Resource dependency chains
    """

    @staticmethod
    def get_current_season() -> str:
        month = datetime.utcnow().month
        if month in [12, 1, 2]: return "winter"
        if month in [3, 4, 5]:  return "spring"
        if month in [6, 7, 8]:  return "summer"
        return "autumn"

    @classmethod
    async def calculate_daily_income(cls, db: AsyncSession, country: Country) -> Dict:
        """
        Calculate country's daily income with all modifiers applied.
        Returns detailed breakdown of income sources.
        """
        season = cls.get_current_season()
        season_mods = SEASON_EFFECTS.get(season, {})
        income_breakdown = {}
        total_income = 0.0
        total_expenses = 0.0

        # Get all buildings
        buildings_result = await db.execute(
            select(Building).where(Building.country_id == country.id)
        )
        buildings = buildings_result.scalars().all()
        
        buildings_by_type = {}
        for b in buildings:
            buildings_by_type[b.building_type] = buildings_by_type.get(b.building_type, 0) + b.quantity

        electricity_ok = country.electricity_capacity >= 50.0
        is_sanctioned = country.sanctions_count > 0
        is_at_war = country.status.value == "at_war"

        for b_type, quantity in buildings_by_type.items():
            if b_type not in ECONOMIC_BUILDINGS:
                continue
            
            config = ECONOMIC_BUILDINGS[b_type]
            base_income = config.get("daily_income", 0) * quantity
            multiplier = 1.0
            issues = []

            # Apply penalties
            penalties = config.get("penalties", {})
            
            if "no_electricity" in penalties and not electricity_ok:
                multiplier *= penalties["no_electricity"].get("daily_income_mult", 1.0)
                issues.append("کمبود برق")
            
            if "sanctioned" in penalties and is_sanctioned:
                multiplier *= penalties["sanctioned"].get("daily_income_mult", 1.0)
                issues.append("تحریم")
            
            if "war" in penalties and is_at_war:
                multiplier *= penalties["war"].get("daily_income_mult", 0.7)
                issues.append("جنگ")

            # Winter effect on gas refinery
            if b_type == "gas_refinery" and season == "winter":
                winter_demand_bonus = 1.3
                multiplier *= winter_demand_bonus

            # Corruption penalty
            corruption_loss = country.corruption_level / 100 * 0.3
            multiplier *= (1 - corruption_loss)

            final_income = base_income * multiplier
            income_breakdown[b_type] = {
                "base": base_income,
                "multiplier": multiplier,
                "final": final_income,
                "issues": issues,
            }
            total_income += final_income

        # Tax revenue
        tax_income = country.gdp * (country.tax_rate / 100) / 365
        income_breakdown["taxes"] = {"final": tax_income}
        total_income += tax_income

        # Exports
        export_income = country.exports / 365
        if is_sanctioned:
            export_income *= (1 - 0.4)
        if country.has_strait and country.strait_is_closed:
            export_income *= 0.55  # 45% reduction for strait closure
        income_breakdown["exports"] = {"final": export_income}
        total_income += export_income

        # Military expenses
        military_expense = country.budget * (country.military_budget_percent / 100) / 365
        total_expenses += military_expense

        # Import costs
        import_cost = country.imports / 365
        total_expenses += import_cost

        # Debt interest
        if country.debt > 0:
            debt_interest = country.debt * 0.05 / 365
            total_expenses += debt_interest
            income_breakdown["debt_interest"] = {"final": -debt_interest}

        net_income = total_income - total_expenses
        return {
            "gross_income": total_income,
            "expenses": total_expenses,
            "net_income": net_income,
            "breakdown": income_breakdown,
            "season": season,
        }

    @classmethod
    async def apply_daily_tick(cls, db: AsyncSession, country: Country) -> Dict:
        """Apply all economy effects for one game tick (1 hour)"""
        income_data = await cls.calculate_daily_income(db, country)
        hourly_net = income_data["net_income"] / 24
        
        old_budget = country.budget
        country.budget += hourly_net
        
        # Inflation simulation
        inflation_change = cls._calculate_inflation_change(country)
        country.inflation_rate = max(0, min(50, country.inflation_rate + inflation_change))
        
        # GDP updates
        gdp_growth = cls._calculate_gdp_growth(country, income_data)
        country.gdp *= (1 + gdp_growth / 100 / 24)  # hourly fractional growth
        
        # Population changes
        cls._update_population(country)
        
        # Satisfaction changes
        satisfaction_delta = cls._calculate_satisfaction_change(country)
        country.satisfaction = max(0, min(100, country.satisfaction + satisfaction_delta / 24))
        
        # Rebellion chance
        rebellion_delta = cls._calculate_rebellion_change(country)
        country.rebellion_chance = max(0, min(100, country.rebellion_chance + rebellion_delta / 24))
        
        # Uranium consumption for nuclear plants
        nuclear_result = await db.execute(
            select(Building).where(
                Building.country_id == country.id,
                Building.building_type == "nuclear_plant"
            )
        )
        nuclear_plants = nuclear_result.scalars().all()
        total_plants = sum(b.quantity for b in nuclear_plants if b.operational)
        
        if total_plants > 0:
            hourly_uranium_cost = ECONOMIC_BUILDINGS["nuclear_plant"]["uranium_daily_cost"] * total_plants / 24
            if country.uranium_enriched >= hourly_uranium_cost:
                country.uranium_enriched -= hourly_uranium_cost
            else:
                # Shut down nuclear plant
                country.uranium_enriched = 0
                for plant in nuclear_plants:
                    plant.operational = False
                logger.info(f"Nuclear plants offline in {country.name}: no uranium")

        # Uranium production from mines
        mine_result = await db.execute(
            select(Building).where(
                Building.country_id == country.id,
                Building.building_type == "uranium_mine",
                Building.operational == True
            )
        )
        mines = mine_result.scalars().all()
        for mine in mines:
            hourly_production = ECONOMIC_BUILDINGS["uranium_mine"]["daily_uranium"] * mine.quantity / 24
            country.uranium_enriched += hourly_production

        return {
            "budget_change": hourly_net,
            "new_budget": country.budget,
            "inflation": country.inflation_rate,
            "satisfaction": country.satisfaction,
            "gdp": country.gdp,
        }

    @staticmethod
    def _calculate_inflation_change(country: Country) -> float:
        """Dynamic inflation model"""
        base_change = 0.0
        
        # High spending increases inflation
        if country.budget < country.gdp * 0.1:
            base_change += 0.5  # Low reserves = inflation pressure
        
        # Debt increases inflation
        if country.debt > country.gdp * 0.5:
            base_change += 0.3
        
        # Gold reserves reduce inflation
        gold_ratio = country.gold_reserves / max(country.gdp, 1)
        base_change -= gold_ratio * 5
        
        # War causes inflation
        if country.status.value == "at_war":
            base_change += 1.0
        
        # Natural correction toward target 2%
        correction = (2.0 - country.inflation_rate) * 0.02
        base_change += correction
        
        return max(-2.0, min(5.0, base_change))

    @staticmethod
    def _calculate_gdp_growth(country: Country, income_data: dict) -> float:
        """Calculate GDP growth rate"""
        base_growth = 2.0  # 2% base annual growth
        
        # Tech level bonus
        tech_bonus = country.tech_level * 0.05
        
        # Trade effects
        trade_balance = country.exports - country.imports
        trade_effect = (trade_balance / max(country.gdp, 1)) * 10
        
        # Corruption drag
        corruption_drag = country.corruption_level * 0.1
        
        # War penalty
        war_penalty = -5.0 if country.status.value == "at_war" else 0.0
        
        # Sanction penalty
        sanction_penalty = -country.sanctions_count * 2.0
        
        growth = base_growth + tech_bonus + trade_effect - corruption_drag + war_penalty + sanction_penalty
        return max(-15.0, min(15.0, growth)) / 365  # daily rate

    @staticmethod
    def _update_population(country: Country):
        """Update population based on conditions"""
        daily_growth = country.population * (country.population_growth / 100) / 365
        
        # War kills people
        if country.status.value == "at_war":
            daily_growth -= country.population * 0.001  # 0.1% daily loss in war
        
        # Emigration
        if country.satisfaction < 50:
            emigration = country.population * (country.emigration_rate / 100) / 365
            emigration *= (50 - country.satisfaction) / 50  # More emigration when unhappy
            daily_growth -= emigration
        
        country.population = max(100_000, country.population + int(daily_growth))

    @staticmethod
    def _calculate_satisfaction_change(country: Country) -> float:
        """Calculate satisfaction change"""
        delta = 0.0
        
        # Economy effects
        if country.inflation_rate > 10:
            delta -= (country.inflation_rate - 10) * 0.3
        
        if country.unemployment_rate > 10:
            delta -= (country.unemployment_rate - 10) * 0.5
        
        # Infrastructure effects
        if country.electricity_capacity < 50:
            delta -= 5
        if country.housing_index < 50:
            delta -= 3
        
        # Food shortage
        if country.food_stock < 30:
            delta -= 10
        
        # War penalty
        if country.status.value == "at_war":
            delta -= 2
        
        # Natural recovery toward baseline
        recovery = (70 - country.satisfaction) * 0.01
        delta += recovery
        
        return delta

    @staticmethod
    def _calculate_rebellion_change(country: Country) -> float:
        """Calculate rebellion chance change"""
        delta = 0.0
        
        # Low satisfaction triggers rebellion
        if country.satisfaction < 40:
            delta += (40 - country.satisfaction) * 0.5
        
        # High corruption increases rebellion
        if country.corruption_level > 50:
            delta += (country.corruption_level - 50) * 0.2
        
        # Security force suppresses rebellion
        security_factor = country.internal_security / 100
        delta *= (1 - security_factor * 0.5)
        
        # Natural decay if things are good
        if country.satisfaction >= 70:
            delta -= 2
        
        return delta

    @classmethod
    async def apply_sanctions(cls, db: AsyncSession, target_country: Country, by_country_id: int):
        """Apply economic sanctions"""
        target_country.sanctions_count += 1
        
        # Strong sanctions effect
        sanction_strength = min(target_country.sanctions_count * 0.1, 0.5)
        target_country.exports *= (1 - sanction_strength)
        target_country.inflation_rate += 3
        target_country.satisfaction -= 5
        
        logger.info(f"Sanctions applied to {target_country.name} by country {by_country_id}")
        return {
            "export_reduction": f"{sanction_strength*100:.0f}%",
            "inflation_increase": 3,
        }

    @classmethod
    async def update_world_market(cls, db: AsyncSession):
        """
        Update world market prices based on global supply/demand.
        Called every game tick.
        """
        market_result = await db.execute(select(WorldMarket))
        market_items = market_result.scalars().all()
        
        # Get global demand factors
        nuclear_plants_result = await db.execute(
            select(Building).where(
                Building.building_type == "nuclear_plant",
                Building.operational == True
            )
        )
        total_nuclear = sum(b.quantity for b in nuclear_plants_result.scalars().all())
        
        wars_result = await db.execute(
            select(Country).where(Country.status == "at_war")
        )
        at_war_count = len(wars_result.scalars().all())
        
        for item in market_items:
            if item.item_name == "uranium":
                # More nuclear plants = higher uranium demand
                demand_factor = 1 + (total_nuclear * 0.05)
                noise = random.gauss(0, 0.02)
                item.current_price = item.base_price * demand_factor * (1 + noise)
                item.demand_multiplier = demand_factor
                
            elif item.item_name == "oil":
                # Wars increase oil price
                war_factor = 1 + (at_war_count * 0.1)
                noise = random.gauss(0, 0.03)
                item.current_price = item.base_price * war_factor * (1 + noise)
                
            elif item.item_name == "military_equipment":
                # Wars increase equipment demand
                demand_factor = 1 + (at_war_count * 0.08)
                noise = random.gauss(0, 0.025)
                item.current_price = item.base_price * demand_factor * (1 + noise)
            
            item.price_change_24h = ((item.current_price - item.base_price) / item.base_price) * 100
        
        await db.commit()
        logger.info("World market prices updated")
