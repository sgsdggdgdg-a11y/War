"""
anti_cheat/guard.py - Comprehensive anti-cheat, anti-spam, and anti-farm system
"""

import hashlib
import os
from datetime import datetime, timedelta
from typing import Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from loguru import logger

from database.models import User, ActionLog, SpamLog
from utils.cache import Cache


MAX_ACTIONS_PER_MINUTE = int(os.getenv("MAX_ACTIONS_PER_MINUTE", 10))
MAX_ACCOUNTS_PER_IP = int(os.getenv("MAX_ACCOUNTS_PER_IP", 2))
FARM_DETECTION_THRESHOLD = int(os.getenv("FARM_DETECTION_THRESHOLD", 5))


class AntiCheatGuard:
    """
    Multi-layer security system:
    1. Rate limiting (per action type)
    2. Multi-account detection
    3. Farm money detection
    4. Suspicious behavior detection
    5. Complete action logging
    """

    @staticmethod
    def hash_ip(ip: str) -> str:
        """Hash IP for privacy-preserving multi-account detection"""
        salt = os.getenv("IP_SALT", "warbot_salt_v1")
        return hashlib.sha256(f"{salt}{ip}".encode()).hexdigest()[:32]

    @classmethod
    async def check_rate_limit(
        cls,
        user_id: int,
        action: str,
        max_per_minute: int = MAX_ACTIONS_PER_MINUTE
    ) -> Tuple[bool, str]:
        """Returns (is_allowed, reason)"""
        allowed = await Cache.rate_limit_check(user_id, action, max_per_minute, window=60)
        if not allowed:
            return False, f"⏳ سرعت عملیات بیش از حد مجاز. لطفاً چند لحظه صبر کنید."
        return True, ""

    @classmethod
    async def check_multi_account(
        cls,
        db: AsyncSession,
        user_id: int,
        ip_hash: str
    ) -> Tuple[bool, str]:
        """Detect multiple accounts from same IP"""
        result = await db.execute(
            select(func.count(User.id))
            .where(User.ip_hash == ip_hash)
            .where(User.id != user_id)
        )
        count = result.scalar()
        if count >= MAX_ACCOUNTS_PER_IP:
            logger.warning(f"Multi-account detected: user {user_id}, ip_hash {ip_hash}")
            return False, "🚫 تشخیص چند حساب کاربری. این عملیات مجاز نیست."
        return True, ""

    @classmethod
    async def detect_farm(
        cls,
        db: AsyncSession,
        user_id: int,
        action_type: str
    ) -> Tuple[bool, str]:
        """Detect repetitive farming behavior"""
        time_window = datetime.utcnow() - timedelta(hours=1)
        result = await db.execute(
            select(func.count(ActionLog.id))
            .where(ActionLog.user_id == user_id)
            .where(ActionLog.action_type == action_type)
            .where(ActionLog.created_at >= time_window)
        )
        count = result.scalar()
        if count >= FARM_DETECTION_THRESHOLD * 10:
            return False, f"⚠️ رفتار مشکوک تشخیص داده شد. اکانت موقتاً محدود شده است."
        return True, ""

    @classmethod
    async def log_action(
        cls,
        db: AsyncSession,
        user_id: int,
        action_type: str,
        action_data: dict,
        ip_hash: Optional[str] = None,
        suspicious: bool = False
    ):
        """Log every user action for audit trail"""
        log = ActionLog(
            user_id=user_id,
            action_type=action_type,
            action_data=action_data,
            ip_hash=ip_hash,
            suspicious=suspicious,
        )
        db.add(log)
        
        # Update user's total_actions
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user:
            user.total_actions += 1
        
        if suspicious:
            logger.warning(f"🚨 SUSPICIOUS ACTION: user={user_id} action={action_type} data={action_data}")

    @classmethod
    async def full_security_check(
        cls,
        db: AsyncSession,
        user_id: int,
        action_type: str,
        ip_hash: Optional[str] = None,
    ) -> Tuple[bool, str]:
        """Run all security checks in sequence"""
        
        # 1. Check if user is banned
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            return False, "❌ کاربر یافت نشد."
        if user.is_banned:
            return False, f"🚫 حساب شما مسدود شده است.\nدلیل: {user.ban_reason}"
        
        # 2. Rate limit check
        rate_ok, rate_msg = await cls.check_rate_limit(user_id, action_type)
        if not rate_ok:
            return False, rate_msg
        
        # 3. Multi-account check
        if ip_hash:
            multi_ok, multi_msg = await cls.check_multi_account(db, user_id, ip_hash)
            if not multi_ok:
                # Increment warning
                user.warnings += 1
                if user.warnings >= 3:
                    user.is_banned = True
                    user.ban_reason = "تشخیص چند حساب کاربری"
                await db.commit()
                return False, multi_msg
        
        # 4. Farm detection
        farm_ok, farm_msg = await cls.detect_farm(db, user_id, action_type)
        if not farm_ok:
            await cls.log_action(db, user_id, action_type, {}, ip_hash, suspicious=True)
            return False, farm_msg
        
        return True, ""

    @classmethod
    async def ban_user(cls, db: AsyncSession, user_id: int, reason: str, admin_id: int):
        """Admin action: ban a user"""
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user:
            user.is_banned = True
            user.ban_reason = reason
            await cls.log_action(db, admin_id, "admin_ban", 
                                {"banned_user": user_id, "reason": reason})
            logger.info(f"User {user_id} banned by admin {admin_id}: {reason}")
            return True
        return False

    @classmethod
    async def get_user_stats(cls, db: AsyncSession, user_id: int) -> dict:
        """Get security stats for a user"""
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            return {}
        
        # Recent actions count
        time_window = datetime.utcnow() - timedelta(hours=24)
        result = await db.execute(
            select(func.count(ActionLog.id))
            .where(ActionLog.user_id == user_id)
            .where(ActionLog.created_at >= time_window)
        )
        daily_actions = result.scalar()
        
        return {
            "user_id": user_id,
            "total_actions": user.total_actions,
            "daily_actions": daily_actions,
            "warnings": user.warnings,
            "is_banned": user.is_banned,
        }
