# LearnFlow AI - Referral Program Skill
# Referral program with viral coefficient tracking and reward distribution

import asyncio
import hashlib
import secrets
import string
from datetime import datetime

from src.shared import get_logger, get_settings
from src.shared.database import get_db_session
from src.skills.referral_program.models import (
    ReferralProgramInput,
)

logger = get_logger("referral_program")


class ReferralProgramError(Exception):
    """Referral program specific error."""


class ReferralProgram:
    """Referral program with viral coefficient tracking and reward distribution."""

    # Reward tiers
    REWARD_TIERS = [
        {"threshold": 1, "reward": "week_pro", "description": "1 week Pro free"},
        {"threshold": 3, "reward": "month_pro", "description": "1 month Pro free"},
        {"threshold": 5, "reward": "quarter_pro", "description": "3 months Pro free"},
        {"threshold": 10, "reward": "year_pro", "description": "1 year Pro free"},
    ]

    def __init__(self):
        self.settings = get_settings()

    async def _get_db_session(self):
        """Get database session."""
        from src.shared.database import get_db_session

        return get_db_session()

    def _generate_referral_code(self, user_id: str) -> str:
        """Generate a unique referral code for a user."""
        # Create a short, memorable code based on user ID + random suffix
        user_hash = hashlib.md5(user_id.encode(), usedforsecurity=False).hexdigest()[:6]
        random_suffix = "".join(
            secrets.choice(string.ascii_uppercase + string.digits) for _ in range(4)
        )
        return f"LF-{user_hash}-{random_suffix}".upper()

    def _generate_referral_url(self, referral_code: str) -> str:
        """Generate shareable referral URL."""
        base_url = self.settings.FRONTEND_URL or "https://learnflow.ai"
        return f"{base_url}/invite/{referral_code}"

    async def _get_or_create_referral_code(self, user_id: str, db_session) -> str:
        """Get existing referral code or create new one."""
        from sqlalchemy import select

        from src.infrastructure.database.models import ReferralCode

        result = await db_session.execute(
            select(ReferralCode).where(ReferralCode.user_id == user_id)
        )
        existing = result.scalar_one_or_none()

        if existing:
            return existing.code

        # Create new referral code
        code = self._generate_referral_code(str(user_id))
        referral_code = ReferralCode(
            user_id=user_id,
            code=code,
            url=self._generate_referral_url(code),
            created_at=datetime.utcnow(),
        )
        db_session.add(existing)
        await db_session.flush()
        return code

    async def _get_referrer_stats(self, user_id: str, db_session) -> dict:
        """Get referrer statistics."""
        from sqlalchemy import func, select

        from src.infrastructure.database.models import ReferralConversion, ReferralStats

        # Get or create stats record
        result = await db_session.execute(
            select(ReferralStats).where(ReferralStats.user_id == user_id)
        )
        stats = result.scalar_one_or_none()

        if not stats:
            return {
                "total_invites": 0,
                "successful_conversions": 0,
                "viral_coefficient": 0.0,
                "rewards_earned": [],
                "pending_rewards": [],
            }

        # Get pending rewards
        pending = []
        for tier in self.REWARD_TIERS:
            if stats.successful_conversions >= tier["threshold"]:
                continue
            pending.append(
                {
                    "threshold": tier["threshold"],
                    "reward": tier["reward"],
                    "progress": stats.successful_conversions,
                    "remaining": tier["threshold"] - stats.successful_conversions,
                }
            )

        # Calculate viral coefficient
        result = await db_session.execute(
            select(func.count())
            .select_from(ReferralConversion)
            .where(ReferralConversion.referrer_id == user_id)
        )
        total_invites = result.scalar() or 0

        result = await db_session.execute(
            select(func.count())
            .select_from(ReferralConversion)
            .where(
                ReferralConversion.referrer_id == user_id, ReferralConversion.status == "completed"
            )
        )
        conversions = result.scalar() or 0

        viral_coefficient = conversions / max(total_invites, 1) if total_invites > 0 else 0.0

        # Get earned rewards
        earned_rewards = []
        for tier in self.REWARD_TIERS:
            if stats.successful_conversions >= tier["threshold"]:
                earned_rewards.append(
                    {
                        "threshold": tier["threshold"],
                        "reward": tier["reward"],
                        "description": tier["description"],
                    }
                )

        return {
            "total_invites": total_invites,
            "successful_conversions": stats.successful_conversions,
            "viral_coefficient": round(viral_coefficient, 3),
            "rewards_earned": earned_rewards,
            "pending_rewards": [
                {
                    "threshold": t["threshold"],
                    "reward": t["reward"],
                    "progress": min(stats.successful_conversions, t["threshold"]),
                    "remaining": max(0, t["threshold"] - stats.successful_conversions),
                }
                for t in self.REWARD_TIERS
                if stats.successful_conversions < t["threshold"]
            ],
        }

    async def execute(self, input_data: dict) -> dict:
        """Main entry point for referral program skill."""
        from src.infrastructure.database import get_db_session

        input_model = ReferralProgramInput(**input_data)

        async with get_db_session() as db_session:
            user_id = input_data.get("user_id")

            if input_data.get("action") == "create_code":
                return await self._create_code(input_data.get("user_id"))

            if input_data.get("action") == "redeem_code":
                return await self._redeem_code(
                    input_data.get("referral_code"), input_data.get("user_id")
                )

            if input_data.get("action") == "get_stats":
                return await self._get_stats(input_data.get("user_id"))

            if input_data.get("action") == "track_conversion":
                return await self._track_conversion(
                    input_data.get("referral_code"),
                    input_data.get("user_id"),
                    input_data.get("referrer_id"),
                )

            raise ValueError(f"Unknown action: {input_data.get('action')}")

    async def _create_code(self, user_id: str) -> dict:
        """Generate referral code for user."""
        async with get_db_session() as db_session:
            code = await self._get_or_create_referral_code(user_id, db_session)
            referral_url = self._generate_referral_url(code)

            return {
                "referral_code": code,
                "referral_url": self._generate_referral_url(code),
                "referrer_stats": await self._get_referrer_stats(user_id, db_session),
            }

    async def _redeem_code(self, referral_code: str, user_id: str) -> dict:
        """Redeem a referral code."""
        from sqlalchemy import select

        from src.infrastructure.database.models import ReferralCode, ReferralConversion, User

        async with get_db_session() as db_session:
            # Validate referral code
            result = await db_session.execute(
                select(ReferralCode).where(ReferralCode.code == referral_code)
            )
            referral = result.scalar_one_or_none()

            if not referral:
                raise ValueError("Invalid referral code")

            if referral.user_id == user_id:
                raise ValueError("Cannot use your own referral code")

            # Check if user already used a referral code
            existing = await db_session.execute(
                select(ReferralConversion).where(ReferralConversion.referee_id == user_id)
            )
            if existing.scalar_one_or_none():
                raise ValueError("User has already used a referral code")

            # Check if referral code is expired
            if referral.expires_at and referral.expires_at < datetime.utcnow():
                raise ValueError("Referral code has expired")

            # Check if referrer is the same user
            if str(referral.user_id) == user_id:
                raise ValueError("Cannot use your own referral code")

            # Get referrer
            referrer = await db_session.get(User, referral.user_id)
            if not referrer:
                raise ValueError("Referrer not found")

            # Get referee (new user)
            referee = await db_session.get(User, user_id)
            if not referee:
                raise ValueError("User not found")

            # Create conversion record
            conversion = ReferralConversion(
                referrer_id=referral.user_id,
                referee_id=user_id,
                referral_code_id=referral.id,
                status="completed",
                reward_triggered=False,
                reward_type=None,
                converted_at=datetime.utcnow(),
            )
            db_session.add(conversion)

            # Update referrer stats
            from sqlalchemy import func, select

            from src.infrastructure.database.models import ReferralStats

            # Update referrer stats
            stats_result = await db_session.execute(
                select(ReferralStats).where(ReferralStats.user_id == referral.user_id)
            )
            stats = stats_result.scalar_one_or_none()

            if not stats:
                stats = ReferralStats(
                    user_id=referral.user_id,
                    total_invites_sent=0,
                    successful_conversions=0,
                    viral_coefficient=0.0,
                )
                db_session.add(stats)

            stats.total_invites_sent += 1
            stats.successful_conversions += 1

            # Calculate viral coefficient
            total_invites_result = await db_session.execute(
                select(func.count())
                .select_from(ReferralConversion)
                .where(ReferralConversion.referrer_id == referral.user_id)
            )
            total_invites = total_invites_result.scalar() or 1

            conversions_result = await db_session.execute(
                select(func.count())
                .select_from(ReferralConversion)
                .where(
                    ReferralConversion.referrer_id == referral.user_id,
                    ReferralConversion.status == "completed",
                )
            )
            conversions = conversions_result.scalar() or 0

            viral_coefficient = conversions / max(total_invites, 1) if total_invites > 0 else 0.0

            stats.viral_coefficient = round(viral_coefficient, 3)

            # Check for new rewards
            rewards_earned = []
            for tier in self.REWARD_TIERS:
                if tier["threshold"] == stats.successful_conversions:
                    # Trigger reward
                    conversion.reward_triggered = True
                    conversion.reward_type = tier["reward"]
                    rewards_earned.append(
                        {
                            "threshold": tier["threshold"],
                            "reward": tier["reward"],
                            "description": tier["description"],
                        }
                    )

            await db_session.commit()

            return {
                "conversion_event": {
                    "referrer_id": str(referral.user_id),
                    "referee_id": user_id,
                    "referral_code": referral.code,
                    "timestamp": datetime.utcnow().isoformat(),
                    "reward_triggered": conversion.reward_triggered,
                    "reward_type": conversion.reward_type,
                },
                "referrer_stats": await self._get_referrer_stats(str(referral.user_id), db_session),
            }

    async def _get_stats(self, user_id: str) -> dict:
        """Get referral program aggregate statistics."""
        from sqlalchemy import func, select

        from src.infrastructure.database.models import ReferralConversion, User

        async with get_db_session() as db_session:
            total_users_result = await db_session.execute(select(func.count()).select_from(User))
            total_users = total_users_result.scalar() or 0

            total_invites_result = await db_session.execute(
                select(func.count()).select_from(ReferralConversion)
            )
            total_invites = total_invites_result.scalar() or 0

            total_conversions_result = await db_session.execute(
                select(func.count())
                .select_from(ReferralConversion)
                .where(ReferralConversion.status == "completed")
            )
            total_conversions = total_conversions_result.scalar() or 0

            viral_coefficient = 0.0
            if total_invites > 0:
                viral_coefficient = total_conversions / total_invites

            conversion_rate = 0.0
            if total_invites > 0:
                conversion_rate = total_conversions / total_invites

            avg_invites = total_invites / max(total_users, 1) if total_users > 0 else 0.0

            return {
                "total_users": total_users,
                "total_invites_sent": total_invites,
                "total_conversions": total_conversions,
                "viral_coefficient": round(viral_coefficient, 3),
                "conversion_rate": round(conversion_rate, 3),
                "avg_invites_per_user": round(avg_invites, 2),
            }

    async def _get_referrer_stats(self, user_id: str, db_session):
        """Get referrer statistics."""
        from sqlalchemy import func, select

        from src.infrastructure.database.models import ReferralConversion, ReferralStats

        result = await db_session.execute(
            select(ReferralStats).where(ReferralStats.user_id == user_id)
        )
        stats = result.scalar_one_or_none()

        if not stats:
            return {
                "total_invites": 0,
                "successful_conversions": 0,
                "viral_coefficient": 0.0,
                "rewards_earned": [],
                "pending_rewards": [],
            }

        # Get total invites
        total_invites_result = await db_session.execute(
            select(func.count())
            .select_from(ReferralConversion)
            .where(ReferralConversion.referrer_id == user_id)
        )
        total_invites = total_invites_result.scalar() or 0

        # Get conversions
        conversions_result = await db_session.execute(
            select(func.count())
            .select_from(ReferralConversion)
            .where(
                ReferralConversion.referrer_id == user_id, ReferralConversion.status == "completed"
            )
        )
        conversions = conversions_result.scalar() or 0

        viral_coefficient = conversions / max(total_invites, 1) if total_invites > 0 else 0.0

        # Get earned rewards
        earned_rewards = []
        for tier in self.REWARD_TIERS:
            if stats.successful_conversions >= tier["threshold"]:
                earned_rewards.append(
                    {
                        "threshold": tier["threshold"],
                        "reward": tier["reward"],
                        "description": tier["description"],
                    }
                )

        # Get pending rewards
        pending_rewards = []
        for tier in self.REWARD_TIERS:
            if stats.successful_conversions < tier["threshold"]:
                pending_rewards.append(
                    {
                        "threshold": tier["threshold"],
                        "reward": tier["reward"],
                        "progress": stats.successful_conversions,
                        "remaining": tier["threshold"] - stats.successful_conversions,
                    }
                )

        return {
            "total_invites": total_invites,
            "successful_conversions": stats.successful_conversions,
            "viral_coefficient": round(viral_coefficient, 3),
            "rewards_earned": earned_rewards,
            "pending_rewards": pending_rewards,
        }


# Skill entry points
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    program = ReferralProgram()
    return await program.execute(input_data)


async def create_code(input_data: dict) -> dict:
    """Create referral code for user."""
    program = ReferralProgram()
    return await program._create_code(input_data.get("user_id"))


async def redeem_code(input_data: dict) -> dict:
    """Redeem a referral code."""
    program = ReferralProgram()
    return await program._redeem_code(
        input_data.get("referral_code"),
        input_data.get("user_id"),
    )


async def get_referral_stats(input_data: dict) -> dict:
    """Get referral statistics."""
    program = ReferralProgram()
    return await program._get_stats(input_data.get("user_id"))


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        print("Referral Program Skill - Ready for integration")
        print("Reward tiers:")
        for tier in ReferralProgram.REWARD_TIERS:
            print(f"  {tier['threshold']} referrals -> {tier['reward']} ({tier['description']})")

    asyncio.run(test())
