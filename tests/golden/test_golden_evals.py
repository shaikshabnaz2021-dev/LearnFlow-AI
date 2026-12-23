# LearnFlow AI - Golden Evaluation Tests
# LLM output quality evaluations against golden reference sets.
# Re-enablement condition: golden reference sets committed under
# tests/fixtures/golden_sets/ and OPENAI_API_KEY set in CI secrets.

import pytest


@pytest.mark.skip(
    reason="Golden evaluations require golden reference sets and OPENAI_API_KEY. "
    "Commit reference sets to tests/fixtures/golden_sets/ and remove this skip to enable."
)
class TestGoldenEvaluations:
    """LLM output quality evaluations against golden reference data."""

    def test_placeholder(self):
        """Placeholder — replace with real golden eval assertions."""
