"""
military/military_engine.py - Advanced military simulation system
"""

import random
import math
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from database.models import Country, MilitaryUnit, War, WarStatus, Alliance, AllianceType
from config.game_config import MILITARY_UNITS, GAME_CONSTANTS


class CombatResult:
    def __init__(self):
        self.attacker_damage = 0
        self.defender_damage = 0
        self.attacker_losses = {}
        self.defender_losses = {}
        self.civilian_casualties = 0
        self.success = False
        self.battle_narrative = []
        self.satisfaction_effect_attacker = 0
        self.satisfaction_effect_defender = 0
        self.economic_damage_defender = 0.0


class MilitaryEngine:
    """
    Advanced military simulation:
    - Realistic probability-based combat
    - Air defense interception
    - Stealth bonuses
    - Terrain and weather effects
    - Alliance activation
    - War consequences
    """

    @classmethod
    async def calculate_attack(
        cls,
        db: AsyncSession,
        attacker: Country,
        defender: Country,
        attack_units: Dict[str, int],
        attack_type: str = "general"
    ) -> CombatResult:
        """
        Main attack resolution function.
        attack_units: {"f35": 3, "mgm140": 5, ...}
        """
        result = CombatResult()
        
        # Get defender's air defenses
        defense_result = await db.execute(
            select(MilitaryUnit).where(
                MilitaryUnit.country_id == defender.id,
                MilitaryUnit.unit_type.in_(["patriot", "s300", "thaad"])
            )
        )
        defenses = defense_result.scalars().all()
        
        remaining_intercepts = {
            d.unit_type: d.quantity * MILITARY_UNITS[d.unit_type]["max_intercepts"]
            for d in defenses
        }
        
        total_damage = 0
        
        for unit_type, quantity in attack_units.items():
            if unit_type not in MILITARY_UNITS:
                continue
            
            unit_config = MILITARY_UNITS[unit_type]
            damage_per_unit = unit_config.get("damage", 0)
            units_survived = quantity
            
            # Air defense interception
            intercept_result = cls._apply_air_defense(
                unit_type, quantity, remaining_intercepts, defender
            )
            units_survived = intercept_result["survived"]
            intercepted = intercept_result["intercepted"]
            
            if intercepted > 0:
                result.battle_narrative.append(
                    f"🛡️ {intercepted} {unit_config['name']} توسط پدافند رهگیری شد"
                )
            
            # Calculate success chance
            hit_probability = cls._calculate_hit_probability(
                unit_type, unit_config, attacker, defender
            )
            
            # Apply damage
            units_hit = int(units_survived * hit_probability)
            damage = units_hit * damage_per_unit
            
            # Stealth bonus
            if unit_config.get("stealth") and defender.tech_level < 60:
                damage *= 1.3
                result.battle_narrative.append(
                    f"👻 {unit_config['name']} به‌صورت مخفیانه عمل کرد (+30% خسارت)"
                )
            
            # Tech level modifier
            tech_modifier = (attacker.tech_level - defender.tech_level) * 0.01
            damage *= (1 + tech_modifier)
            
            total_damage += damage
            
            if units_hit > 0:
                result.battle_narrative.append(
                    f"💥 {units_hit} {unit_config['name']} موفق - {damage:,.0f} خسارت"
                )
        
        result.attacker_damage = total_damage
        result.defender_damage = int(total_damage)
        
        # Civilian casualties (percentage of damage)
        civilian_rate = 0.05 if attack_type == "precision" else 0.15
        result.civilian_casualties = int(total_damage * civilian_rate)
        
        # Economic damage
        result.economic_damage_defender = total_damage * 0.001 * defender.gdp / 1_000_000_000
        
        # Effects on satisfaction
        result.satisfaction_effect_defender = -min(30, total_damage / 50000)
        result.satisfaction_effect_attacker = -3  # War unpopularity
        
        # Apply damage to defender
        defender.hp = max(0, defender.hp - result.defender_damage)
        defender.satisfaction = max(0, defender.satisfaction + result.satisfaction_effect_defender)
        defender.budget -= result.economic_damage_defender
        
        attacker.satisfaction = max(0, attacker.satisfaction + result.satisfaction_effect_attacker)
        
        result.success = total_damage > 0
        
        # Update war record
        await cls._update_war_record(db, attacker.id, defender.id, result)
        
        # Check if allies should join
        await cls._check_alliance_activation(db, attacker, defender)
        
        logger.info(f"Attack: {attacker.name} → {defender.name}, damage={total_damage:.0f}")
        return result

    @staticmethod
    def _apply_air_defense(
        unit_type: str,
        quantity: int,
        remaining_intercepts: Dict,
        defender: Country
    ) -> Dict:
        """Calculate how many attacking units are intercepted"""
        unit_config = MILITARY_UNITS.get(unit_type, {})
        survived = quantity
        intercepted = 0
        
        stealth = unit_config.get("stealth", False)
        radar_evasion = unit_config.get("radar_evasion", 0.0)
        
        # THAAD intercepts everything
        if "thaad" in remaining_intercepts and remaining_intercepts["thaad"] > 0:
            max_intercept = remaining_intercepts["thaad"]
            evasion = radar_evasion
            actual_intercept = int(min(max_intercept, quantity) * (1 - evasion))
            remaining_intercepts["thaad"] -= actual_intercept
            survived -= actual_intercept
            intercepted += actual_intercept
        
        # S-300 intercepts drones and some missiles
        elif "s300" in remaining_intercepts and remaining_intercepts["s300"] > 0:
            category = unit_config.get("category", "")
            if category in ["drone", "missile"] and unit_type not in ["fattah"]:
                max_intercept = remaining_intercepts["s300"]
                actual_intercept = int(min(max_intercept, survived) * 0.7)
                remaining_intercepts["s300"] -= actual_intercept
                survived -= actual_intercept
                intercepted += actual_intercept
        
        # Patriot intercepts drones and aircraft
        elif "patriot" in remaining_intercepts and remaining_intercepts["patriot"] > 0:
            category = unit_config.get("category", "")
            if category in ["drone", "air"]:
                max_intercept = remaining_intercepts["patriot"]
                actual_intercept = int(min(max_intercept, survived) * 0.6)
                remaining_intercepts["patriot"] -= actual_intercept
                survived -= actual_intercept
                intercepted += actual_intercept
        
        return {"survived": max(0, survived), "intercepted": intercepted}

    @staticmethod
    def _calculate_hit_probability(
        unit_type: str, 
        unit_config: dict,
        attacker: Country,
        defender: Country
    ) -> float:
        """Calculate probability of hitting target"""
        base_prob = 0.75
        
        # Tech advantage
        tech_diff = attacker.tech_level - defender.tech_level
        tech_modifier = tech_diff * 0.003
        
        # Internal security affects ground defense
        if unit_config.get("category") == "ground":
            security_modifier = -defender.internal_security * 0.003
        else:
            security_modifier = 0
        
        # Precision units
        precision = unit_config.get("precision", 0)
        precision_bonus = precision * 0.2
        
        # Random element (fog of war)
        fog_of_war = random.uniform(-0.1, 0.1)
        
        final_prob = base_prob + tech_modifier + security_modifier + precision_bonus + fog_of_war
        return max(0.1, min(0.98, final_prob))

    @classmethod
    async def analyze_war_outcome(
        cls,
        attacker: Country,
        defender: Country,
        attack_units: Dict[str, int]
    ) -> Dict:
        """AI analysis: predict war outcome before committing"""
        total_attack_power = 0
        for unit_type, qty in attack_units.items():
            if unit_type in MILITARY_UNITS:
                total_attack_power += MILITARY_UNITS[unit_type].get("damage", 0) * qty
        
        # Defender's total defense power
        defender_defense = (defender.military_power + defender.internal_security) * 1000
        
        # Win probability
        power_ratio = total_attack_power / max(defender_defense, 1)
        tech_advantage = (attacker.tech_level - defender.tech_level) / 100
        
        win_probability = min(0.95, max(0.05, 
            power_ratio * 0.6 + tech_advantage * 0.2 + 0.2
        ))
        
        # Estimated attacker losses
        estimated_loss_percent = max(5, 30 - power_ratio * 10)
        
        # Rebellion risk after war
        rebellion_risk = max(0, 20 - attacker.satisfaction)
        if attacker.satisfaction < 60:
            rebellion_risk += 15
        
        return {
            "win_probability": f"{win_probability:.0%}",
            "estimated_damage": f"{total_attack_power:,.0f}",
            "estimated_attacker_losses": f"{estimated_loss_percent:.0f}%",
            "rebellion_risk": f"{rebellion_risk:.0f}%",
            "recommendation": cls._get_war_recommendation(win_probability, rebellion_risk, attacker),
            "global_reaction": cls._predict_global_reaction(attacker, defender),
        }

    @staticmethod
    def _get_war_recommendation(win_prob: float, rebellion_risk: float, country: Country) -> str:
        if win_prob > 0.75 and rebellion_risk < 20:
            return "✅ حمله توصیه می‌شود - احتمال پیروزی بالاست"
        elif win_prob > 0.5:
            return "⚠️ ریسک متوسط - حمله با احتیاط"
        elif rebellion_risk > 40:
            return "❌ توصیه نمی‌شود - خطر شورش داخلی بالاست"
        else:
            return "❌ حمله توصیه نمی‌شود - احتمال شکست بالاست"

    @staticmethod
    def _predict_global_reaction(attacker: Country, defender: Country) -> str:
        if defender.political_influence > 70:
            return "⚠️ واکنش شدید بین‌المللی - احتمال تحریم بالاست"
        elif attacker.political_influence > 60:
            return "🟡 واکنش متوسط بین‌المللی"
        else:
            return "🟢 واکنش محدود بین‌المللی"

    @classmethod
    async def _update_war_record(
        cls, db: AsyncSession, attacker_id: int, defender_id: int, result: CombatResult
    ):
        war_result = await db.execute(
            select(War).where(
                War.attacker_id == attacker_id,
                War.defender_id == defender_id,
                War.status == WarStatus.ACTIVE
            )
        )
        war = war_result.scalar_one_or_none()
        
        if war:
            war.total_damage_defender += result.defender_damage
            war.civilian_casualties += result.civilian_casualties
            battle_event = {
                "timestamp": datetime.utcnow().isoformat(),
                "damage": result.defender_damage,
                "narrative": result.battle_narrative
            }
            if war.battle_log:
                war.battle_log.append(battle_event)
            else:
                war.battle_log = [battle_event]
        else:
            # Create new war record
            war = War(
                attacker_id=attacker_id,
                defender_id=defender_id,
                total_damage_defender=result.defender_damage,
                civilian_casualties=result.civilian_casualties,
                battle_log=[{
                    "timestamp": datetime.utcnow().isoformat(),
                    "damage": result.defender_damage,
                    "narrative": result.battle_narrative
                }]
            )
            db.add(war)

    @classmethod
    async def _check_alliance_activation(
        cls, db: AsyncSession, attacker: Country, defender: Country
    ):
        """Check if defender's allies should join the war"""
        alliances_result = await db.execute(
            select(Alliance).where(
                Alliance.country_b_id == defender.id,
                Alliance.alliance_type.in_([AllianceType.MILITARY, AllianceType.DEFENSIVE]),
                Alliance.is_active == True
            )
        )
        alliances = alliances_result.scalars().all()
        
        for alliance in alliances:
            ally_result = await db.execute(
                select(Country).where(Country.id == alliance.country_a_id)
            )
            ally = ally_result.scalar_one_or_none()
            if ally and ally.hp > 0:
                # 30% chance ally joins war per attack
                if random.random() < 0.3:
                    logger.info(f"Alliance activated: {ally.name} joins war for {defender.name}")
                    return ally  # Return activated ally
        return None

    @classmethod
    async def conduct_espionage(
        cls,
        db: AsyncSession,
        attacker: Country,
        target: Country,
        mission_type: str,
        units: int
    ) -> Dict:
        """Execute espionage missions"""
        
        # Base success rates
        base_rates = {
            "spy_drone": 0.7,
            "hacker_economic": 0.5,
            "hacker_power": 0.4,
            "hacker_intel": 0.6,
            "special_forces_sabotage": 0.45,
            "special_forces_assassination": 0.3,
        }
        
        base_rate = base_rates.get(mission_type, 0.5)
        
        # Modifiers
        tech_bonus = (attacker.cyber_tech_level - target.cyber_tech_level) * 0.005
        security_penalty = target.internal_security * 0.004
        
        # Anti-hack satellites
        satellite_result = await db.execute(
            select(MilitaryUnit).where(
                MilitaryUnit.country_id == target.id,
                MilitaryUnit.unit_type == "anti_hack_satellite"
            )
        )
        satellites = satellite_result.scalar_one_or_none()
        satellite_block = 0
        if satellites and "hacker" in mission_type:
            blocked = satellites.quantity * 4
            if units <= blocked:
                return {
                    "success": False,
                    "detected": True,
                    "message": "🛰️ ماهواره‌های ضد هک تمام هکرها را بلاک کردند!",
                }
        
        final_rate = max(0.05, min(0.92, base_rate + tech_bonus - security_penalty))
        success = random.random() < final_rate
        detected = random.random() < (1 - final_rate) * 0.4  # 40% of failures are detected
        
        result = {"success": success, "detected": detected}
        
        if success:
            if mission_type == "spy_drone":
                result["intel"] = {
                    "budget": target.budget,
                    "satisfaction": target.satisfaction,
                    "rebellion_chance": target.rebellion_chance,
                    "military_power": target.military_power,
                    "hp": target.hp,
                }
                result["message"] = "✅ پهباد جاسوسی موفق شد - اطلاعات دریافت شد"
                
            elif mission_type == "hacker_economic":
                steal_amount = target.budget * random.uniform(0.02, 0.08)
                target.budget -= steal_amount
                attacker.budget += steal_amount * 0.7  # 30% lost in transfer
                result["stolen"] = steal_amount
                result["message"] = f"💻 هک اقتصادی موفق! ${steal_amount:,.0f} سرقت شد"
                
            elif mission_type == "hacker_power":
                target.electricity_capacity = max(10, target.electricity_capacity - 30)
                target.satisfaction -= 10
                result["message"] = "💡 حمله سایبری: برق کشور هدف قطع شد!"
                
            elif mission_type == "hacker_intel":
                result["intel"] = {
                    "budget": target.budget,
                    "military_units": "classified_data_stolen",
                    "nuclear_status": target.nuclear_tech,
                }
                result["message"] = "🔓 هک اطلاعاتی موفق - داده‌های محرمانه دزدیده شد"
                
            elif mission_type == "special_forces_sabotage":
                sabotage_damage = random.randint(5000, 20000)
                target.hp -= sabotage_damage
                target.internal_security -= 5
                result["damage"] = sabotage_damage
                result["message"] = f"💥 خرابکاری موفق - {sabotage_damage:,} خسارت وارد شد"
                
            elif mission_type == "special_forces_assassination":
                target.political_influence -= 20
                target.satisfaction -= 15
                target.internal_security -= 10
                result["message"] = "🗡️ ترور موفق - رهبری کشور هدف ضعیف شد"
        else:
            if detected:
                result["message"] = "❌ مأموریت لو رفت! روابط دیپلماتیک آسیب دید"
                # Damage diplomatic relations
                if attacker.diplomatic_relations is None:
                    attacker.diplomatic_relations = {}
                target_key = str(target.id)
                current_rel = attacker.diplomatic_relations.get(target_key, 50)
                attacker.diplomatic_relations[target_key] = max(0, current_rel - 20)
            else:
                result["message"] = "❌ مأموریت ناموفق بود"
        
        return result
