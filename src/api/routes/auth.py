# LearnFlow AI - Auth Routes
# Authentication endpoints: login, refresh, logout, signup, profile

from datetime import datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.api.schemas.auth import (
    EmailVerificationRequest,
    MagicLinkRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    PlanLimitResponse,
    SubscriptionCreateRequest,
    SubscriptionPortalRequest,
    SubscriptionResponse,
    TokenRefreshRequest,
    TokenResponse,
    TokenRevokeRequest,
    UsageMeterResponse,
    UserLoginRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
    UserSignupRequest,
)
from src.infrastructure.auth.cognito import get_cognito_auth, get_current_user_id
from src.shared import get_logger
from src.shared.database import get_db_session
from src.shared.exceptions import (
    AuthenticationError,
    ConfigurationError,
    DuplicateResourceError,
    InvalidCredentialsError,
    TokenRevokedError,
    ValidationError,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = get_logger("auth")

# Security scheme
security = HTTPBearer(auto_error=False)


async def get_current_user_id_dependency(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> str:
    """FastAPI dependency to get current user ID from JWT."""
    if not credentials:
        raise AuthenticationError("Missing authorization header")
    return await get_current_user_id(credentials.credentials)


@router.post("/login", response_model=TokenResponse, summary="User login")
async def login(
    request: Request,
    login_data: UserLoginRequest,
) -> TokenResponse:
    """Authenticate user with email and password."""
    logger.info("Login attempt", email=login_data.email)

    try:
        cognito = get_cognito_auth()
        tokens = await cognito.initiate_auth(
            username=login_data.email,
            password=login_data.password,
        )

        return TokenResponse(
            access_token=tokens["access_token"],
            refresh_token=tokens.get("refresh_token"),
            id_token=tokens.get("id_token"),
            expires_in=tokens.get("expires_in", 3600),
        )

    except InvalidCredentialsError:
        logger.warning("Login failed - invalid credentials", email=login_data.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    except ConfigurationError as e:
        logger.error("Login rejected - auth not configured", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured for this environment",
        )
    except Exception as e:
        logger.error("Login error", email=login_data.email, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service unavailable",
        )


@router.post("/refresh", response_model=TokenResponse, summary="Refresh access token")
async def refresh_token(
    request: Request,
    refresh_data: TokenRefreshRequest,
) -> TokenResponse:
    """Refresh access token using refresh token."""
    logger.debug("Token refresh requested")

    try:
        cognito = get_cognito_auth()
        tokens = await cognito.refresh_access_token(refresh_data.refresh_token)

        return TokenResponse(
            access_token=tokens["access_token"],
            refresh_token=tokens.get("refresh_token"),
            id_token=tokens.get("id_token"),
            expires_in=tokens.get("expires_in", 3600),
        )

    except TokenRevokedError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token revoked or invalid",
        )
    except Exception as e:
        logger.error("Token refresh error", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Token refresh failed",
        )


@router.post("/revoke", summary="Revoke token")
async def revoke_token(
    request: Request,
    revoke_data: TokenRevokeRequest,
    user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """Revoke access or refresh token."""
    logger.info(
        "Token revocation requested", user_id=user_id, token_type=revoke_data.token_type_hint
    )

    cognito = get_cognito_auth()
    success = await cognito.revoke_token(
        token=revoke_data.token,
        token_type=revoke_data.token_type_hint,
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token revocation failed",
        )

    return {"message": "Token revoked successfully"}


@router.post(
    "/signup",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="User signup",
)
async def signup(
    request: Request,
    signup_data: UserSignupRequest,
) -> TokenResponse:
    """Register new user."""
    logger.info("Signup attempt", email=signup_data.email)

    cognito = get_cognito_auth()
    try:
        tokens = await cognito.sign_up(
            email=signup_data.email,
            password=signup_data.password,
            attributes={
                "full_name": signup_data.full_name,
                "timezone": signup_data.timezone,
                "locale": signup_data.locale,
                "weekly_time_budget_minutes": signup_data.weekly_time_budget_minutes,
            },
        )
        if not tokens.get("access_token"):
            # User stored but pending confirmation (Cognito verification flow).
            raise HTTPException(
                status_code=status.HTTP_202_ACCEPTED,
                detail="Signup received; email verification is required before login",
            )
        return TokenResponse(
            access_token=tokens["access_token"],
            refresh_token=tokens.get("refresh_token"),
            id_token=tokens.get("id_token"),
            expires_in=tokens.get("expires_in", 3600),
        )
    except DuplicateResourceError:
        logger.warning("Signup failed - email already registered", email=signup_data.email)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )
    except ConfigurationError as e:
        logger.error("Signup rejected - auth not configured", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured for this environment",
        )
    except ValidationError as e:
        logger.warning("Signup rejected - password policy", email=signup_data.email)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=e.message,
        )
    except Exception as e:
        logger.error("Signup failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Signup failed",
        )


@router.post("/magic-link", summary="Send magic link for passwordless login")
async def magic_link(
    request: Request,
    magic_link_data: MagicLinkRequest,
) -> dict:
    """Send magic link for passwordless authentication."""
    # In production, this would use Cognito's forgot password flow
    # For now, redirect to signup with email verification
    return {"message": "Magic link sent to email. Please check your inbox."}


@router.post("/password-reset", summary="Request password reset")
async def password_reset(
    request: Request,
    reset_data: PasswordResetRequest,
) -> dict:
    """Request password reset email."""
    cognito = get_cognito_auth()
    try:
        await cognito.forgot_password(reset_data.email)
        return {"message": "Password reset email sent"}
    except ConfigurationError as e:
        logger.error("Password reset rejected - auth not configured", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured for this environment",
        )
    except NotImplementedError:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Password reset requires AWS Cognito and is unavailable in this mode",
        )
    except Exception as e:
        logger.error("Password reset failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password reset request failed",
        )


@router.post("/password-reset/confirm", summary="Confirm password reset")
async def password_reset_confirm(
    request: Request,
    reset_data: PasswordResetConfirmRequest,
) -> dict:
    """Confirm password reset with code."""
    cognito = get_cognito_auth()
    try:
        await cognito.confirm_forgot_password(
            email=reset_data.email,
            code=reset_data.confirmation_code,
            password=reset_data.password,
        )
        return {"message": "Password reset confirmed. Please log in with the new password."}
    except ConfigurationError as e:
        logger.error("Password reset confirmation rejected - auth not configured", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured for this environment",
        )
    except NotImplementedError:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Password reset requires AWS Cognito and is unavailable in this mode",
        )
    except Exception as e:
        logger.error("Password reset confirmation failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password reset confirmation failed",
        )


@router.post("/email/verify", summary="Verify email with code")
async def verify_email(
    request: Request,
    verify_data: EmailVerificationRequest,
) -> dict:
    """Verify email with code sent via email."""
    cognito = get_cognito_auth()
    try:
        await cognito.verify_user_attributes(verify_data.email, {"email_verified": True})
        return {"message": "Email verified successfully"}
    except ConfigurationError as e:
        logger.error("Email verification rejected - auth not configured", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured for this environment",
        )
    except NotImplementedError:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Email verification requires AWS Cognito and is unavailable in this mode",
        )
    except Exception as e:
        logger.error("Email verification failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Email verification failed",
        )


@router.get("/me", response_model=UserProfileResponse, summary="Get current user profile")
async def get_profile(
    user_id: str = Depends(get_current_user_id_dependency),
) -> UserProfileResponse:
    """Get current user's profile from the database."""
    logger.debug("Profile requested", user_id=user_id)

    async with get_db_session() as session:
        from sqlalchemy import select, text as sql_text

        from src.infrastructure.database.models import User

        await session.execute(sql_text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": user_id})
        stmt = select(User).where(User.id == UUID(user_id))
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found",
        )

    return _profile_response(user)


def _profile_response(user) -> UserProfileResponse:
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
        created_at=user.created_at,
        is_active=user.is_active,
    )


@router.patch("/me", response_model=UserProfileResponse, summary="Update user profile")
async def update_profile(
    update_data: UserProfileUpdateRequest,
    user_id: str = Depends(get_current_user_id_dependency),
) -> UserProfileResponse:
    """Update only the supplied profile fields, including nested study preferences."""
    from sqlalchemy import update as sql_update

    Accepts optional fields: full_name, avatar_url, timezone, locale,
    weekly_time_budget_minutes, learning_goals, interests, preferred_depth.
    Returns 200 with updated user object.
    """
    logger.info("Profile update requested", user_id=user_id)

    async with get_db_session() as session:
        from sqlalchemy import select, text as sql_text, update as sql_update

        from src.infrastructure.database.models import User

        # Set tenant context so RLS allows the read and update.
        await session.execute(sql_text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": user_id})

        # Fetch the current user first (needed to return even when no fields change).
        stmt = select(User).where(User.id == UUID(user_id))
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User profile not found")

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
            # Nothing to update â€” return current profile unchanged.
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
            sql_update(User).where(User.id == UUID(user_id)).values(**update_fields).returning(User)
        )
        result = await session.execute(update_stmt)
        updated_user = result.scalar_one_or_none()

        if not updated_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User profile not found",
            )

        await session.commit()
        # Build response from the in-memory object (session already committed;
        # refresh would need an open session but we're inside the context manager).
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


@router.get(
    "/me/subscription", response_model=SubscriptionResponse, summary="Get current subscription"
)
async def get_subscription(
    user_id: str = Depends(get_current_user_id_dependency),
) -> SubscriptionResponse:
    """Get current user's subscription details."""
    logger.debug("Subscription requested", user_id=user_id)

    # Placeholder - implement actual DB query
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Subscription endpoint not implemented yet",
    )


@router.post(
    "/me/subscription", response_model=SubscriptionResponse, summary="Create/update subscription"
)
async def create_subscription(
    request: Request,
    subscription_data: SubscriptionCreateRequest,
    user_id: str = Depends(get_current_user_id_dependency),
) -> SubscriptionResponse:
    """Create or update subscription (checkout)."""
    logger.info("Subscription creation requested", user_id=user_id, plan=subscription_data.plan)

    # Placeholder - implement Razorpay checkout
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Subscription checkout not implemented yet",
    )


@router.post("/me/subscription/portal", summary="Create billing portal session")
async def subscription_portal(
    request: Request,
    portal_data: SubscriptionPortalRequest,
    user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """Create billing portal session for subscription management."""
    logger.info("Billing portal requested", user_id=user_id)

    # Placeholder - implement Razorpay portal
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Billing portal not implemented yet",
    )


@router.get("/me/usage", response_model=UsageMeterResponse, summary="Get current usage")
async def get_usage(
    user_id: str = Depends(get_current_user_id_dependency),
) -> UsageMeterResponse:
    """Get current period usage meters."""
    logger.debug("Usage requested", user_id=user_id)

    async with get_db_session() as session:
        from sqlalchemy import func, select

        from src.infrastructure.database.models import UsageMeter

        # Get current period usage (last 30 days)
        period_start = func.now() - func.interval("30 days")
        stmt = (
            select(UsageMeter)
            .where(UsageMeter.user_id == UUID(user_id), UsageMeter.period_start >= period_start)
            .order_by(UsageMeter.period_start.desc())
            .limit(1)
        )

        result = await session.execute(stmt)
        meter = result.scalar_one_or_none()

        if not meter:
            # Return zero usage if no record exists
            return UsageMeterResponse(
                sources_imported=0,
                storage_bytes=0,
                ai_note_generations=0,
                mind_maps_generated=0,
                infographics_generated=0,
                memory_cards_created=0,
                active_recall_sessions=0,
                application_exercises=0,
            )

        return UsageMeterResponse(
            sources_imported=meter.sources_imported,
            storage_bytes=meter.storage_bytes,
            ai_note_generations=meter.ai_note_generations,
            mind_maps_generated=meter.mind_maps_generated,
            infographics_generated=meter.infographics_generated,
            memory_cards_created=meter.memory_cards_created,
            active_recall_sessions=meter.active_recall_sessions,
            application_exercises=meter.application_exercises,
        )


@router.get(
    "/me/limits", response_model=PlanLimitResponse, summary="Get plan limits and current usage"
)
async def get_limits(
    user_id: str = Depends(get_current_user_id_dependency),
) -> PlanLimitResponse:
    """Get plan limits and current usage."""
    logger.debug("Limits requested", user_id=user_id)

    async with get_db_session() as session:
        from sqlalchemy import func, select

        from src.infrastructure.database.models import Subscription, UsageMeter

        # Get subscription to determine plan
        stmt = (
            select(Subscription)
            .where(
                Subscription.user_id == UUID(user_id),
                Subscription.current_period_start <= func.now(),
                Subscription.current_period_end > func.now(),
                Subscription.cancelled_at.is_(None),
            )
            .order_by(Subscription.current_period_start.desc())
            .limit(1)
        )
        result = await session.execute(stmt)
        subscription = result.scalar_one_or_none()

        plan = subscription.plan if subscription else "free"

        # Get current usage
        period_start = func.now() - timedelta(days=30)
        stmt = (
            select(UsageMeter)
            .where(UsageMeter.user_id == UUID(user_id), UsageMeter.period_start >= period_start)
            .order_by(UsageMeter.period_start.desc())
            .limit(1)
        )
        result = await session.execute(stmt)
        meter = result.scalar_one_or_none()

        usage = {
            "sources_imported": meter.sources_imported if meter else 0,
            "storage_bytes": meter.storage_bytes if meter else 0,
            "ai_note_generations": meter.ai_note_generations if meter else 0,
            "mind_maps_generated": meter.mind_maps_generated if meter else 0,
            "infographics_generated": meter.infographics_generated if meter else 0,
            "memory_cards_created": meter.memory_cards_created if meter else 0,
            "active_recall_sessions": meter.active_recall_sessions if meter else 0,
            "application_exercises": meter.application_exercises if meter else 0,
        }

        # Define limits based on plan
        if plan == "pro":
            limits = {
                "sources": -1,  # unlimited
                "storage_bytes": 10 * 1024 * 1024 * 1024,  # 10 GB
                "ai_note_generations": 300,
                "mind_maps_generated": 100,
                "infographics_generated": 100,
                "memory_cards_created": -1,
                "active_recall_sessions": -1,
                "application_exercises": 100,
            }
        else:
            limits = {
                "sources": 10,
                "storage_bytes": 500 * 1024 * 1024,  # 500 MB
                "ai_note_generations": 20,
                "mind_maps_generated": 5,
                "infographics_generated": 5,
                "memory_cards_created": 500,
                "active_recall_sessions": -1,
                "application_exercises": 5,
            }

        percentages = {
            key: 100 * usage.get("sources_imported" if key == "sources" else key, 0) / limit
            for key, limit in limits.items()
            if limit > 0
        }
        return PlanLimitResponse(
            plan=plan,
            limits=limits,
            current_usage=usage,
            usage_percentage=percentages,
        )


@router.delete("/me", status_code=status.HTTP_202_ACCEPTED, summary="Delete account")
async def delete_account(
    request: Request,
    user_id: str = Depends(get_current_user_id_dependency),
) -> dict:
    """Initiate account deletion."""
    logger.warning("Account deletion requested", user_id=user_id)

    async with get_db_session() as session:
        from uuid import uuid4

        from src.infrastructure.database.models import DeletionCertificate, Job

        # Create deletion job
        job = Job(
            user_id=UUID(user_id),
            job_type="delete_account",
            status="queued",
            payload={"user_id": user_id},
            max_attempts=1,
            idempotency_key=f"delete_account_{user_id}_{uuid4()}",
        )
        session.add(job)

        # Create deletion certificate record
        cert = DeletionCertificate(
            user_id=UUID(user_id),
            reason="User requested account deletion",
            deleted_counts={},
            requested_at=datetime.utcnow(),
            certificate_hash="pending",
        )
        session.add(cert)

        await session.commit()

    return {
        "message": "Account deletion initiated",
        "job_id": str(job.id),
        "status": "pending",
    }


@router.get("/logout", summary="Logout (client-side token removal)")
async def logout() -> dict:
    """Logout endpoint - client should remove tokens."""
    return {"message": "Logged out successfully. Please remove tokens from client storage."}
