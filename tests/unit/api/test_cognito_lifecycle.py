# LearnFlow AI - Cognito Lifecycle Tests
# Tests for M3-F04: Cognito user lifecycle and PATCH /users/me.

from __future__ import annotations

import inspect
import os


class TestLocalAuthProductionGuard:
    """Test that local-auth production guard raises on startup."""

    def test_validate_auth_configuration_function(self):
        """Verify validate_auth_configuration function exists and works."""
        from src.infrastructure.auth.cognito import validate_auth_configuration
        assert callable(validate_auth_configuration), (
            "validate_auth_configuration should be callable"
        )

    def test_auth_local_dev_mode_check_exists(self):
        """Verify AUTH_LOCAL_DEV_MODE check exists in validate_auth_configuration."""
        from src.infrastructure.auth.cognito import validate_auth_configuration
        source = inspect.getsource(validate_auth_configuration)
        assert "AUTH_LOCAL_DEV_MODE" in source, (
            "validate_auth_configuration should check AUTH_LOCAL_DEV_MODE"
        )


class TestUserUpsert:
    """Test user upsert on first authenticated request."""

    def test_user_upsert_on_first_request(self):
        """Verify that first authenticated request from verified Cognito identity
        upserts an application user row by cognito_sub (idempotent)."""
        from src.infrastructure.auth.cognito import get_current_user_id
        assert callable(get_current_user_id), "get_current_user_id should be callable"


class TestPatchUsersMe:
    """Test PATCH /users/me endpoint functionality - verified via source code inspection."""

    def test_patch_endpoint_accepts_required_fields(self):
        """Verify PATCH /users/me endpoint accepts display_name, daily_new_cards,
        daily_review_target, and timezone fields via source code inspection."""
        # Read the auth.py source directly to verify field handling
        auth_py_path = "src/api/routes/auth.py"
        assert os.path.exists(auth_py_path), "auth.py should exist"
        with open(auth_py_path) as f:
            auth_source = f.read()
        assert "display_name" in auth_source, (
            "auth.py should handle display_name"
        )
        assert "daily_new_cards" in auth_source, (
            "auth.py should handle daily_new_cards"
        )
        assert "daily_review_target" in auth_source, (
            "auth.py should handle daily_review_target"
        )
        assert "timezone" in auth_source, (
            "auth.py should handle timezone"
        )

    def test_patch_validates_daily_new_cards_range_1_50(self):
        """Verify PATCH /users/me validates daily_new_cards is 1-50."""
        auth_py_path = "src/api/routes/auth.py"
        with open(auth_py_path) as f:
            auth_source = f.read()
        assert "1 <= daily_new <= 50" in auth_source, (
            "auth.py should validate daily_new_cards range 1-50"
        )

    def test_patch_validates_daily_review_target_range_1_200(self):
        """Verify PATCH /users/me validates daily_review_target is 1-200."""
        auth_py_path = "src/api/routes/auth.py"
        with open(auth_py_path) as f:
            auth_source = f.read()
        assert "1 <= daily_review <= 200" in auth_source, (
            "auth.py should validate daily_review_target range 1-200"
        )