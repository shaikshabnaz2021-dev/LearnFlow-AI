# LearnFlow AI - Users Routes
# User profile endpoints
#
# MEDIUM-4 fix: /users/me is an alias for /auth/me for PATCH profile updates.
# The UI client calls /users/me while the canonical implementation is at /auth/me.

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.routes.auth import (
    _profile_response,
    get_current_user_id_dependency,
    logger,
)
from src.api.schemas.auth import UserProfileResponse, UserProfileUpdateRequest
from src.shared.database import get_db_session
from src.shared.exceptions import AuthenticationError

router = APIRouter(prefix="/users", tags=["Users"])


def _get_profile_handler():
    """Internal handler for profile GET - mirrors GET /auth/me logic.

    This function is extracted to allow reuse by both /auth/me and /users/me routes.
    """

    async def handler(user_id: str) -> UserProfileResponse:
        if not user_id:
            raise AuthenticationError("Missing authorization header")

        async with get_db_session() as session:
            from sqlalchemy import select
            from sqlalchemy import text as sql_text

            from src.infrastructure.database.models import User

            await session.execute(
                sql_text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": user_id}
            )
            stmt = select(User).where(User.id == UUID(user_id))
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User profile not found",
            )

        return _profile_response(user)

    return handler


def _update_profile_handler():
    """Internal handler for profile PATCH - mirrors PATCH /auth/me logic.

    This function is extracted to allow reuse by both /auth/me and /users/me routes.
    """
    from sqlalchemy import select
    from sqlalchemy import text as sql_text
    from sqlalchemy import update as sql_update

    from src.infrastructure.database.models import User

    async def handler(update_data: UserProfileUpdateRequest, user_id: str) -> UserProfileResponse:
        """Update user's profile.

        Accepts optional fields: full_name, avatar_url, timezone, locale,
        weekly_time_budget_minutes, learning_goals, interests, preferred_depth.
        Returns 200 with updated user object.
        """
        if not user_id:
            raise AuthenticationError("Missing authorization header")

        logger.info("Profile update requested via /users/me", user_id=user_id)

        async with get_db_session() as session:
            # Set tenant context so RLS allows the read and update.
            await session.execute(
                sql_text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": user_id}
            )

            # Fetch the current user first (needed to return even when no fields change).
            stmt = select(User).where(User.id == UUID(user_id))
            result = await session.execute(stmt)
            user = result.scalar_one_or_none()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="User profile not found"
                )

            # Build update dict from only the fields explicitly provided.
            update_fields: dict = {}
            if update_data.full_name is not None:
                update_fields["full_name"] = update_data.full_name
            if update_data.avatar_url is not None:
                update_fields["avatar_url"] = update_data.avatar_url
            if update_data.timezone is not None:
                update_fields["timezone"] = update_data.timezone
            if update_data.locale is not None:
                update_fields["locale"] = update_data.locale
            if update_data.weekly_time_budget_minutes is not None:
                update_fields["weekly_time_budget_minutes"] = update_data.weekly_time_budget_minutes
            if update_data.learning_goals is not None:
                update_fields["learning_goals"] = update_data.learning_goals
            if update_data.interests is not None:
                update_fields["interests"] = update_data.interests
            if update_data.preferred_depth is not None:
                update_fields["preferred_depth"] = update_data.preferred_depth

            if not update_fields:
                # Nothing to update — return current profile unchanged.
                return UserProfileResponse(
                    id=str(user.id),
                    email=user.email,
                    full_name=user.full_name,
                    avatar_url=user.avatar_url,
                    timezone=user.timezone,
                    locale=user.locale,
                    weekly_time_budget_minutes=user.weekly_time_budget_minutes,
                    learning_goals=user.learning_goals or [],
                    interests=user.interests or [],
                    preferred_depth=user.preferred_depth,
                    created_at=user.created_at.isoformat(),
                    is_active=user.is_active,
                )

        async with get_db_session() as session:
            # Apply updates
            update_stmt = (
                sql_update(User)
                .where(User.id == UUID(user_id))
                .values(**update_fields)
                .returning(User)
            )
            result = await session.execute(update_stmt)
            updated_user = result.scalar_one_or_none()

            if not updated_user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User profile not found",
                )

            await session.commit()
            return UserProfileResponse(
                id=str(updated_user.id),
                email=updated_user.email,
                full_name=updated_user.full_name,
                avatar_url=updated_user.avatar_url,
                timezone=updated_user.timezone,
                locale=updated_user.locale,
                weekly_time_budget_minutes=updated_user.weekly_time_budget_minutes,
                learning_goals=updated_user.learning_goals or [],
                interests=updated_user.interests or [],
                preferred_depth=updated_user.preferred_depth,
                created_at=updated_user.created_at.isoformat(),
                is_active=updated_user.is_active,
            )

    return handler


# Create handlers for use in routes
_get_profile = _get_profile_handler()
_update_profile = _update_profile_handler()


@router.get(
    "/me",
    response_model=UserProfileResponse,
    summary="Get current user profile",
    description="Alias for GET /auth/me - returns the authenticated user's profile.",
)
async def get_profile(
    user_id: str = Depends(get_current_user_id_dependency),
) -> UserProfileResponse:
    """Get current user's profile from the database. Alias for /auth/me."""
    return await _get_profile(user_id)


@router.patch(
    "/me",
    response_model=UserProfileResponse,
    summary="Update user profile",
    description="Alias for PATCH /auth/me - updates the authenticated user's profile.",
)
async def update_profile(
    update_data: UserProfileUpdateRequest,
    user_id: str = Depends(get_current_user_id_dependency),
) -> UserProfileResponse:
    """Update user's profile. Alias for /auth/me PATCH.

    Accepts optional fields: full_name, avatar_url, timezone, locale,
    weekly_time_budget_minutes, learning_goals, interests, preferred_depth.
    Returns 200 with updated user object.
    """
    return await _update_profile(update_data, user_id)
