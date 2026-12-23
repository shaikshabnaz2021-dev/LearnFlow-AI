# LearnFlow AI - Contract Tests
# Pact consumer contract tests for LearnFlow API.
# These tests will be expanded once the Pact broker is configured.
# Re-enablement condition: Pact broker URL set in CI secrets (PACT_BROKER_URL).

import pytest


@pytest.mark.skip(
    reason="Contract tests require a Pact broker. "
    "Set PACT_BROKER_URL secret and remove this skip to enable."
)
class TestLearnFlowAPIContracts:
    """Consumer contract tests for the LearnFlow API."""

    def test_placeholder(self):
        """Placeholder — replace with real Pact contract assertions."""
