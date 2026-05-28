"""
bot/handlers.py - Main Telegram bot command handlers
"""

import os
from typing import Optional
from datetime import datetime
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command, CommandStart
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from database.models import Country, User, Building, MilitaryUnit
from database.db import async_session_maker
from economy.economy_engine import EconomyEngine
from military.military_engine import MilitaryEngine
from ai.advisor import AIAdvisor
from anti_cheat.guard import AntiCheatGuard
from config.game_config import ECONOMIC_BUILDINGS, MILITARY_UNITS, GAME_CONSTANTS
from utils.cache import Cache
from bot.keyboards import (
    main_menu_keyboard, economy_menu_keyboard, military_menu_keyboard,
    buy_economic_keyboard, buy_military_keyboard, espionage_keyboard,
    diplomacy_keyboard
)
from bot.formatters import (
    format_country_status, format_economy_report, format_military_report,
    format_ai_recommendations, format_market_prices, number_to_fa
)

router = Router()

# ═══════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════

async def get_user_country(db: AsyncSession, user_id: int) -> Optional[Country]:
    result = await db.execute(
        select(Country).where(Country.owner_id == user_id)
    )
    return result.scalar_one_or_none()


async def ensure_user_exists(db: AsyncSession, message: Message) -> User:
    result = await db.execute(select(User).where(User.id == message.from_user.id))
    user = result.scalar_one_or_none()
    if not user:
        user = User(
            id=message.from_user.id,
            username=message.from_user.username,
            full_name=message.from_user.full_name,
        )
        db.add(user)
        await db.commit()
    return user


# ═══════════════════════════════════════════════════
# START / REGISTRATION
# ═══════════════════════════════════════════════════

@router.message(CommandStart())
async def cmd_start(message: Message):
    async with async_session_maker() as db:
        user = await ensure_user_exists(db, message)
        country = await get_user_country(db, message.from_user.id)
        
        if country:
            await message.answer(
                f"🌍 <b>خوش برگشتی، {message.from_user.first_name}!</b>\n\n"
                f"کشور شما: {country.flag} <b>{country.name}</b>\n"
                f"💰 بودجه: <code>${country.budget:,.0f}</code>\n"
                f"❤️ HP: <code>{country.hp:,}/{country.max_hp:,}</code>",
                reply_markup=main_menu_keyboard(),
                parse_mode="HTML"
            )
        else:
            await message.answer(
                "🌍 <b>به بازی ژئوپولیتیک جهانی خوش آمدید!</b>\n\n"
                "در این بازی شما رهبر یک کشور هستید.\n"
                "اقتصاد، نظامی و دیپلماسی کشورتان را مدیریت کنید.\n\n"
                "برای شروع، نام کشور خود را وارد کنید:\n"
                "دستور: /create <نام کشور>",
                parse_mode="HTML"
            )


@router.message(Command("create"))
async def cmd_create_country(message: Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("❌ نام کشور را وارد کنید.\nمثال: /create ایران")
        return
    
    country_name = args[1].strip()
    if len(country_name) < 2 or len(country_name) > 32:
        await message.answer("❌ نام کشور باید بین 2 تا 32 حرف باشد")
        return
    
    async with async_session_maker() as db:
        # Anti-cheat check
        user = await ensure_user_exists(db, message)
        ok, msg = await AntiCheatGuard.full_security_check(
            db, message.from_user.id, "create_country"
        )
        if not ok:
            await message.answer(msg)
            return
        
        # Check if user already has a country
        existing = await get_user_country(db, message.from_user.id)
        if existing:
            await message.answer(f"❌ شما قبلاً کشور {existing.name} را ایجاد کرده‌اید")
            return
        
        # Check if name is taken
        name_check = await db.execute(
            select(Country).where(Country.name == country_name)
        )
        if name_check.scalar_one_or_none():
            await message.answer("❌ این نام قبلاً استفاده شده است")
            return
        
        # Create country
        country = Country(
            owner_id=message.from_user.id,
            name=country_name,
            budget=GAME_CONSTANTS["starting_budget"],
            hp=GAME_CONSTANTS["starting_hp"],
            max_hp=GAME_CONSTANTS["starting_hp"],
        )
        db.add(country)
        await db.commit()
        
        await AntiCheatGuard.log_action(
            db, message.from_user.id, "create_country", {"name": country_name}
        )
        
        await message.answer(
            f"🎉 <b>کشور {country_name} ایجاد شد!</b>\n\n"
            f"💰 بودجه اولیه: <code>${GAME_CONSTANTS['starting_budget']:,}</code>\n"
            f"❤️ HP: <code>{GAME_CONSTANTS['starting_hp']:,}</code>\n"
            f"😊 رضایت مردم: <code>90%</code>\n\n"
            f"از منوی زیر امکانات بازی را ببینید:",
            reply_markup=main_menu_keyboard(),
            parse_mode="HTML"
        )


# ═══════════════════════════════════════════════════
# STATUS
# ═══════════════════════════════════════════════════

@router.message(Command("status"))
@router.message(F.text == "📊 وضعیت کشور")
async def cmd_status(message: Message):
    async with async_session_maker() as db:
        ok, err = await AntiCheatGuard.full_security_check(
            db, message.from_user.id, "view_status"
        )
        if not ok:
            await message.answer(err)
            return
        
        country = await get_user_country(db, message.from_user.id)
        if not country:
            await message.answer("❌ شما هنوز کشوری ایجاد نکرده‌اید\n/create <نام کشور>")
            return
        
        # Get buildings and units
        buildings_result = await db.execute(
            select(Building).where(Building.country_id == country.id)
        )
        buildings = buildings_result.scalars().all()
        
        units_result = await db.execute(
            select(MilitaryUnit).where(MilitaryUnit.country_id == country.id)
        )
        units = units_result.scalars().all()
        
        status_text = format_country_status(country, buildings, units)
        await message.answer(status_text, parse_mode="HTML")


# ═══════════════════════════════════════════════════
# ECONOMY
# ═══════════════════════════════════════════════════

@router.message(F.text == "💰 اقتصاد")
async def menu_economy(message: Message):
    await message.answer("💰 <b>سیستم اقتصادی</b>", 
                         reply_markup=economy_menu_keyboard(), parse_mode="HTML")


@router.message(Command("buy"))
@router.message(F.text == "🏗️ خرید سازه اقتصادی")
async def cmd_buy_economic(message: Message):
    async with async_session_maker() as db:
        country = await get_user_country(db, message.from_user.id)
        if not country:
            await message.answer("❌ ابتدا کشور ایجاد کنید: /create")
            return
        
        text = (
            f"🏗️ <b>فروشگاه اقتصادی</b>\n"
            f"💰 بودجه شما: <code>${country.budget:,.0f}</code>\n\n"
            f"برای خرید روی هر آیتم کلیک کنید:"
        )
        await message.answer(text, reply_markup=buy_economic_keyboard(country.budget), 
                             parse_mode="HTML")


@router.callback_query(F.data.startswith("buy_eco:"))
async def handle_buy_economic(callback: CallbackQuery):
    item_type = callback.data.split(":")[1]
    
    async with async_session_maker() as db:
        ok, err = await AntiCheatGuard.full_security_check(
            db, callback.from_user.id, "buy_economic"
        )
        if not ok:
            await callback.answer(err, show_alert=True)
            return
        
        country = await get_user_country(db, callback.from_user.id)
        if not country:
            await callback.answer("❌ کشور یافت نشد", show_alert=True)
            return
        
        if item_type not in ECONOMIC_BUILDINGS:
            await callback.answer("❌ آیتم معتبر نیست", show_alert=True)
            return
        
        config = ECONOMIC_BUILDINGS[item_type]
        price = config["price"]
        max_count = config.get("max_count", 99)
        
        # Check budget
        if country.budget < price:
            await callback.answer(
                f"❌ بودجه کافی نیست!\nنیاز: ${price:,.0f}\nبودجه: ${country.budget:,.0f}",
                show_alert=True
            )
            return
        
        # Check max count
        buildings_result = await db.execute(
            select(Building).where(
                Building.country_id == country.id,
                Building.building_type == item_type
            )
        )
        existing = buildings_result.scalar_one_or_none()
        current_qty = existing.quantity if existing else 0
        
        if current_qty >= max_count:
            await callback.answer(
                f"❌ حداکثر تعداد مجاز: {max_count} عدد\nقبلاً {current_qty} عدد دارید",
                show_alert=True
            )
            return
        
        # Check requirements
        requirements_met, req_msg = await cls_check_requirements(
            db, country, config.get("requires", [])
        )
        if not requirements_met:
            await callback.answer(f"❌ {req_msg}", show_alert=True)
            return
        
        # Process purchase
        country.budget -= price
        build_time = config.get("build_time_hours", 0)
        
        if existing:
            if build_time > 0:
                existing.under_construction += 1
                from datetime import timedelta
                existing.construction_finish = datetime.utcnow() + timedelta(hours=build_time)
            else:
                existing.quantity += 1
        else:
            new_building = Building(
                country_id=country.id,
                building_type=item_type,
                quantity=0 if build_time > 0 else 1,
                under_construction=1 if build_time > 0 else 0,
            )
            if build_time > 0:
                from datetime import timedelta
                new_building.construction_finish = datetime.utcnow() + timedelta(hours=build_time)
            db.add(new_building)
        
        # Update electricity capacity
        if "electricity_output" in config:
            country.electricity_capacity += config["electricity_output"]
        
        await db.commit()
        await Cache.invalidate_country(country.id)
        
        await AntiCheatGuard.log_action(
            db, callback.from_user.id, "buy_economic", {"item": item_type, "cost": price}
        )
        
        build_msg = f"\n⏱️ زمان ساخت: {build_time} ساعت" if build_time > 0 else ""
        await callback.answer(
            f"✅ {config['name']} خریداری شد!\n"
            f"💸 هزینه: ${price:,.0f}{build_msg}",
            show_alert=True
        )


# ═══════════════════════════════════════════════════
# MILITARY
# ═══════════════════════════════════════════════════

@router.message(F.text == "⚔️ نظامی")
async def menu_military(message: Message):
    await message.answer("⚔️ <b>سیستم نظامی</b>",
                         reply_markup=military_menu_keyboard(), parse_mode="HTML")


@router.message(F.text == "🛒 خرید تجهیزات")
async def cmd_buy_military(message: Message):
    async with async_session_maker() as db:
        country = await get_user_country(db, message.from_user.id)
        if not country:
            await message.answer("❌ ابتدا کشور ایجاد کنید")
            return
        
        text = (
            f"⚔️ <b>فروشگاه نظامی</b>\n"
            f"💰 بودجه: <code>${country.budget:,.0f}</code>\n\n"
        )
        await message.answer(text, reply_markup=buy_military_keyboard(country.budget),
                             parse_mode="HTML")


@router.callback_query(F.data.startswith("buy_mil:"))
async def handle_buy_military(callback: CallbackQuery):
    item_type = callback.data.split(":")[1]
    
    async with async_session_maker() as db:
        ok, err = await AntiCheatGuard.full_security_check(
            db, callback.from_user.id, "buy_military"
        )
        if not ok:
            await callback.answer(err, show_alert=True)
            return
        
        country = await get_user_country(db, callback.from_user.id)
        if not country:
            await callback.answer("❌ کشور یافت نشد", show_alert=True)
            return
        
        if item_type not in MILITARY_UNITS:
            await callback.answer("❌ آیتم معتبر نیست", show_alert=True)
            return
        
        config = MILITARY_UNITS[item_type]
        price = config["price"]
        
        # Check budget
        if country.budget < price:
            await callback.answer(
                f"❌ بودجه کافی نیست!\nنیاز: ${price:,.0f}",
                show_alert=True
            )
            return
        
        # Check if military base required
        if config.get("requires") and "military_base" in config.get("requires", []):
            base_result = await db.execute(
                select(MilitaryUnit).where(
                    MilitaryUnit.country_id == country.id,
                    MilitaryUnit.unit_type == "military_base"
                )
            )
            base = base_result.scalar_one_or_none()
            if not base or base.quantity == 0:
                await callback.answer(
                    "❌ برای خرید این تجهیزات ابتدا پایگاه نظامی بسازید",
                    show_alert=True
                )
                return
        
        # Process purchase
        country.budget -= price
        country.military_power += config.get("damage", 0) / 1000
        
        existing_result = await db.execute(
            select(MilitaryUnit).where(
                MilitaryUnit.country_id == country.id,
                MilitaryUnit.unit_type == item_type
            )
        )
        existing = existing_result.scalar_one_or_none()
        
        if existing:
            existing.quantity += 1
        else:
            new_unit = MilitaryUnit(
                country_id=country.id,
                unit_type=item_type,
                quantity=1
            )
            db.add(new_unit)
        
        await db.commit()
        await Cache.invalidate_country(country.id)
        
        await AntiCheatGuard.log_action(
            db, callback.from_user.id, "buy_military", {"item": item_type, "cost": price}
        )
        
        await callback.answer(
            f"✅ {config['name']} خریداری شد!\n💸 ${price:,.0f}",
            show_alert=True
        )


# ═══════════════════════════════════════════════════
# AI ADVISOR
# ═══════════════════════════════════════════════════

@router.message(Command("advisor"))
@router.message(F.text == "🤖 مشاور هوش مصنوعی")
async def cmd_advisor(message: Message):
    async with async_session_maker() as db:
        ok, err = await AntiCheatGuard.full_security_check(
            db, message.from_user.id, "view_advisor", max_per_minute=5
        )
        if not ok:
            await message.answer(err)
            return
        
        country = await get_user_country(db, message.from_user.id)
        if not country:
            await message.answer("❌ ابتدا کشور ایجاد کنید")
            return
        
        await message.answer("🤖 در حال تحلیل وضعیت کشور شما...")
        
        analysis = await AIAdvisor.get_full_analysis(db, country)
        text = format_ai_recommendations(analysis, country)
        
        await message.answer(text, parse_mode="HTML")


# ═══════════════════════════════════════════════════
# ATTACK
# ═══════════════════════════════════════════════════

@router.message(Command("attack"))
async def cmd_attack(message: Message):
    """Usage: /attack <country_name> <unit_type>:<quantity>[,...]"""
    args = message.text.split(maxsplit=2)
    if len(args) < 3:
        await message.answer(
            "⚔️ <b>دستور حمله</b>\n\n"
            "فرمت: /attack <نام کشور> <واحد>:<تعداد>\n"
            "مثال: /attack ایران f35:3,mgm140:5\n\n"
            "قبل از حمله با /analyze_attack <نام> بررسی کنید",
            parse_mode="HTML"
        )
        return
    
    target_name = args[1]
    units_str = args[2]
    
    # Parse units
    try:
        attack_units = {}
        for unit_part in units_str.split(","):
            unit_type, qty = unit_part.split(":")
            attack_units[unit_type.strip()] = int(qty.strip())
    except ValueError:
        await message.answer("❌ فرمت نادرست\nمثال: f35:3,mgm140:5")
        return
    
    async with async_session_maker() as db:
        ok, err = await AntiCheatGuard.full_security_check(
            db, message.from_user.id, "attack", max_per_minute=3
        )
        if not ok:
            await message.answer(err)
            return
        
        attacker = await get_user_country(db, message.from_user.id)
        if not attacker:
            await message.answer("❌ ابتدا کشور ایجاد کنید")
            return
        
        # Find target
        target_result = await db.execute(
            select(Country).where(Country.name == target_name)
        )
        target = target_result.scalar_one_or_none()
        
        if not target:
            await message.answer(f"❌ کشور '{target_name}' یافت نشد")
            return
        
        if target.id == attacker.id:
            await message.answer("❌ نمی‌توانید به کشور خودتان حمله کنید")
            return
        
        if target.hp <= 0:
            await message.answer("❌ این کشور قبلاً نابود شده است")
            return
        
        # Verify attacker has units
        for unit_type, qty in attack_units.items():
            unit_result = await db.execute(
                select(MilitaryUnit).where(
                    MilitaryUnit.country_id == attacker.id,
                    MilitaryUnit.unit_type == unit_type
                )
            )
            unit = unit_result.scalar_one_or_none()
            if not unit or unit.quantity < qty:
                await message.answer(f"❌ تعداد کافی {unit_type} ندارید")
                return
        
        # Execute attack
        result = await MilitaryEngine.calculate_attack(db, attacker, target, attack_units)
        await db.commit()
        
        # Generate news
        from events.event_engine import EventEngine
        await EventEngine.generate_news_message(
            db,
            "war_started",
            {"attacker": attacker.name, "defender": target.name, 
             "country_ids": [attacker.id, target.id]},
            importance=4
        )
        await db.commit()
        
        await AntiCheatGuard.log_action(
            db, message.from_user.id, "attack",
            {"target": target_name, "units": attack_units, "damage": result.defender_damage}
        )
        
        # Format battle report
        narrative_text = "\n".join(f"  {n}" for n in result.battle_narrative)
        
        await message.answer(
            f"⚔️ <b>گزارش نبرد</b>\n"
            f"🎯 هدف: {target.flag} {target.name}\n\n"
            f"{narrative_text}\n\n"
            f"💥 خسارت وارد شده: <code>{result.defender_damage:,}</code>\n"
            f"👥 تلفات غیرنظامی: <code>{result.civilian_casualties:,}</code>\n"
            f"❤️ HP دشمن: <code>{target.hp:,}/{target.max_hp:,}</code>\n"
            f"😔 رضایت شما: <code>-{abs(result.satisfaction_effect_attacker):.1f}%</code>",
            parse_mode="HTML"
        )


# ═══════════════════════════════════════════════════
# ANALYZE ATTACK (pre-attack intelligence)
# ═══════════════════════════════════════════════════

@router.message(Command("analyze_attack"))
async def cmd_analyze_attack(message: Message):
    """Usage: /analyze_attack <country> [unit:qty,...]"""
    args = message.text.split(maxsplit=2)
    if len(args) < 2:
        await message.answer("فرمت: /analyze_attack <نام کشور> [واحد:تعداد,...]")
        return
    
    target_name = args[1]
    
    async with async_session_maker() as db:
        attacker = await get_user_country(db, message.from_user.id)
        if not attacker:
            await message.answer("❌ ابتدا کشور ایجاد کنید")
            return
        
        target_result = await db.execute(select(Country).where(Country.name == target_name))
        target = target_result.scalar_one_or_none()
        if not target:
            await message.answer(f"❌ کشور '{target_name}' یافت نشد")
            return
        
        # Default attack units for analysis
        attack_units = {}
        if len(args) > 2:
            for u in args[2].split(","):
                parts = u.split(":")
                if len(parts) == 2:
                    attack_units[parts[0].strip()] = int(parts[1].strip())
        else:
            # Use all available units
            units_result = await db.execute(
                select(MilitaryUnit).where(MilitaryUnit.country_id == attacker.id)
            )
            for u in units_result.scalars().all():
                attack_units[u.unit_type] = u.quantity
        
        analysis = await MilitaryEngine.analyze_war_outcome(attacker, target, attack_units)
        
        await message.answer(
            f"🔍 <b>تحلیل حمله به {target.name}</b>\n\n"
            f"📊 احتمال پیروزی: <code>{analysis['win_probability']}</code>\n"
            f"💥 خسارت تخمینی: <code>{analysis['estimated_damage']}</code>\n"
            f"🏴 تلفات احتمالی شما: <code>{analysis['estimated_attacker_losses']}</code>\n"
            f"🔥 ریسک شورش: <code>{analysis['rebellion_risk']}</code>\n\n"
            f"💡 <b>توصیه:</b> {analysis['recommendation']}\n"
            f"🌐 <b>واکنش جهانی:</b> {analysis['global_reaction']}",
            parse_mode="HTML"
        )


# ═══════════════════════════════════════════════════
# ESPIONAGE
# ═══════════════════════════════════════════════════

@router.message(Command("spy"))
async def cmd_spy(message: Message):
    """Usage: /spy <country> <mission_type>"""
    args = message.text.split()
    if len(args) < 3:
        await message.answer(
            "🕵️ <b>مأموریت‌های اطلاعاتی</b>\n\n"
            "/spy <کشور> <نوع مأموریت>\n\n"
            "نوع مأموریت:\n"
            "• spy_drone - پهباد جاسوسی\n"
            "• hacker_economic - هک اقتصادی\n"
            "• hacker_power - قطع برق\n"
            "• hacker_intel - سرقت اطلاعات\n"
            "• special_forces_sabotage - خرابکاری\n"
            "• special_forces_assassination - ترور",
            parse_mode="HTML"
        )
        return
    
    target_name, mission_type = args[1], args[2]
    
    async with async_session_maker() as db:
        ok, err = await AntiCheatGuard.full_security_check(
            db, message.from_user.id, "espionage", max_per_minute=5
        )
        if not ok:
            await message.answer(err)
            return
        
        attacker = await get_user_country(db, message.from_user.id)
        if not attacker:
            await message.answer("❌ ابتدا کشور ایجاد کنید")
            return
        
        target_result = await db.execute(select(Country).where(Country.name == target_name))
        target = target_result.scalar_one_or_none()
        if not target:
            await message.answer(f"❌ کشور '{target_name}' یافت نشد")
            return
        
        # Cost for mission
        mission_costs = {
            "spy_drone": 25_000_000,
            "hacker_economic": 45_000_000,
            "hacker_power": 60_000_000,
            "hacker_intel": 30_000_000,
            "special_forces_sabotage": 80_000_000,
            "special_forces_assassination": 120_000_000,
        }
        
        cost = mission_costs.get(mission_type)
        if not cost:
            await message.answer("❌ نوع مأموریت نامعتبر")
            return
        
        if attacker.budget < cost:
            await message.answer(f"❌ بودجه کافی نیست. هزینه: ${cost:,.0f}")
            return
        
        attacker.budget -= cost
        result = await MilitaryEngine.conduct_espionage(db, attacker, target, mission_type, 1)
        await db.commit()
        
        await AntiCheatGuard.log_action(
            db, message.from_user.id, "espionage",
            {"target": target_name, "mission": mission_type, "success": result["success"]}
        )
        
        response = f"🕵️ <b>گزارش مأموریت</b>\n\n{result['message']}\n"
        
        if result.get("intel"):
            intel = result["intel"]
            response += "\n📊 <b>اطلاعات بدست‌آمده:</b>\n"
            if "budget" in intel:
                response += f"💰 بودجه: ${intel['budget']:,.0f}\n"
            if "satisfaction" in intel:
                response += f"😊 رضایت: {intel['satisfaction']:.1f}%\n"
            if "rebellion_chance" in intel:
                response += f"🔥 احتمال شورش: {intel['rebellion_chance']:.1f}%\n"
            if "hp" in intel:
                response += f"❤️ HP: {intel['hp']:,}\n"
        
        if result.get("stolen"):
            response += f"\n💸 مبلغ دزدیده‌شده: ${result['stolen']:,.0f}"
        
        await message.answer(response, parse_mode="HTML")


# ═══════════════════════════════════════════════════
# MARKET
# ═══════════════════════════════════════════════════

@router.message(Command("market"))
@router.message(F.text == "🌐 بازار جهانی")
async def cmd_market(message: Message):
    async with async_session_maker() as db:
        from database.models import WorldMarket
        market_result = await db.execute(select(WorldMarket))
        items = market_result.scalars().all()
        
        text = "🌐 <b>بازار جهانی</b>\n\n"
        for item in items:
            change_icon = "📈" if item.price_change_24h > 0 else "📉"
            text += (
                f"• <b>{item.item_name}</b>: ${item.current_price:,.0f} "
                f"{change_icon} {item.price_change_24h:+.1f}%\n"
            )
        
        if not items:
            text += "بازار در حال راه‌اندازی است..."
        
        await message.answer(text, parse_mode="HTML")


# ═══════════════════════════════════════════════════
# DIPLOMACY
# ═══════════════════════════════════════════════════

@router.message(Command("ally"))
async def cmd_ally(message: Message):
    """Usage: /ally <country> <type>"""
    args = message.text.split()
    if len(args) < 3:
        await message.answer(
            "🤝 <b>دیپلماسی</b>\n\n"
            "/ally <کشور> <نوع>\n\n"
            "نوع پیمان:\n"
            "• military - نظامی\n"
            "• economic - اقتصادی\n"
            "• defensive - دفاعی\n"
            "• nap - عدم تعرض",
            parse_mode="HTML"
        )
        return
    
    target_name, alliance_type = args[1], args[2]
    
    valid_types = ["military", "economic", "defensive", "nap"]
    if alliance_type not in valid_types:
        await message.answer(f"❌ نوع پیمان نامعتبر. انتخاب‌ها: {', '.join(valid_types)}")
        return
    
    async with async_session_maker() as db:
        attacker = await get_user_country(db, message.from_user.id)
        if not attacker:
            await message.answer("❌ ابتدا کشور ایجاد کنید")
            return
        
        target_result = await db.execute(select(Country).where(Country.name == target_name))
        target = target_result.scalar_one_or_none()
        if not target:
            await message.answer(f"❌ کشور '{target_name}' یافت نشد")
            return
        
        from database.models import Alliance, AllianceType
        new_alliance = Alliance(
            country_a_id=attacker.id,
            country_b_id=target.id,
            alliance_type=AllianceType(alliance_type),
        )
        db.add(new_alliance)
        await db.commit()
        
        alliance_names = {
            "military": "نظامی", "economic": "اقتصادی",
            "defensive": "دفاعی", "nap": "عدم تعرض"
        }
        
        await message.answer(
            f"🤝 <b>پیمان {alliance_names[alliance_type]} ارسال شد</b>\n\n"
            f"منتظر تأیید {target.name} باشید",
            parse_mode="HTML"
        )


# ═══════════════════════════════════════════════════
# RANKINGS
# ═══════════════════════════════════════════════════

@router.message(Command("top"))
@router.message(F.text == "🏆 رتبه‌بندی")
async def cmd_top(message: Message):
    async with async_session_maker() as db:
        result = await db.execute(
            select(Country)
            .where(Country.hp > 0)
            .order_by(Country.budget.desc())
            .limit(10)
        )
        countries = result.scalars().all()
        
        text = "🏆 <b>برترین کشورهای جهان</b>\n\n"
        medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
        
        for i, country in enumerate(countries):
            text += (
                f"{medals[i]} {country.flag} <b>{country.name}</b>\n"
                f"   💰 ${country.budget:,.0f} | "
                f"❤️ {country.hp:,} | "
                f"😊 {country.satisfaction:.0f}%\n"
            )
        
        await message.answer(text, parse_mode="HTML")


# ═══════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════

async def cls_check_requirements(db: AsyncSession, country: Country, requires: list) -> tuple:
    """Check if country meets building requirements"""
    for req in requires:
        if req == "electricity":
            if country.electricity_capacity < 30:
                return False, "برق کافی نیست. ابتدا نیروگاه بسازید"
        elif req == "nuclear_scientist":
            result = await db.execute(
                select(Building).where(
                    Building.country_id == country.id,
                    Building.building_type == "nuclear_scientist"
                )
            )
            scientist = result.scalar_one_or_none()
            if not scientist or scientist.quantity == 0:
                return False, "دانشمند هسته‌ای نیاز دارید"
        elif req == "high_security":
            if country.internal_security < 70:
                return False, "امنیت داخلی کافی نیست (حداقل 70)"
        elif req == "high_satisfaction":
            if country.satisfaction < 70:
                return False, "رضایت مردم کافی نیست (حداقل 70)"
    
    return True, ""
