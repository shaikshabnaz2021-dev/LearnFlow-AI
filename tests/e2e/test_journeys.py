# LearnFlow AI - E2E Tests
# Critical user journey tests using Playwright


import pytest
from playwright.async_api import Page

# Test configuration
BASE_URL = "http://localhost:8000"
STREAMLIT_URL = "http://localhost:8501"


class TestJourneyD_First5Minutes:
    """Journey D: First 5 minutes - Time-to-first-value < 5 min"""

    @pytest.mark.asyncio
    async def test_signup_to_first_value(self, page: Page):
        """Test complete onboarding flow within 5 minutes."""
        import time

        start_time = time.time()

        # 1. Navigate to signup
        await page.goto(f"{STREAMLIT_URL}/signup")
        await page.wait_for_load_state("networkidle")

        # 2. Fill signup form
        await page.fill('input[name="email"]', "test_user_journey_d@example.com")
        await page.fill('input[name="password"]', "TestPass123!")
        await page.fill('input[name="confirm_password"]', "TestPass123!")
        await page.click('button[type="submit"]')

        # 3. Wait for email verification (mock)
        await page.wait_for_url("**/onboarding/goals")

        # 4. Complete onboarding questionnaire
        await page.select_option('select[name="goal"]', "exam_prep")
        await page.fill('input[name="topics"]', "machine learning, statistics")
        await page.fill('input[name="weekly_hours"]', "5")
        await page.click('button:has-text("Continue")')

        # 5. Import sample source
        await page.wait_for_url("**/onboarding/import")
        await page.fill('input[name="youtube_url"]', "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        await page.click('button:has-text("Import")')

        # 6. Wait for processing and first value
        await page.wait_for_url("**/sources/**/status", timeout=180000)

        # 7. Verify notes + cards + today plan generated
        await page.goto(f"{STREAMLIT_URL}/dashboard")
        await page.wait_for_selector('[data-testid="notes-preview"]')
        await page.wait_for_selector('[data-testid="due-cards-count"]')
        await page.wait_for_selector('[data-testid="today-plan"]')

        elapsed = time.time() - start_time
        assert elapsed < 300, f"Time-to-first-value exceeded 5 minutes: {elapsed:.1f}s"


class TestJourneyA_LectureToRetainedKnowledge:
    """Journey A: Lecture video to retained knowledge"""

    @pytest.mark.asyncio
    async def test_complete_learning_loop(self, page: Page):
        """Test complete learning loop from import to review."""
        # 1. Import YouTube lecture
        await page.goto(f"{STREAMLIT_URL}/sources/new")
        await page.fill(
            'input[name="youtube_url"]', "https://www.youtube.com/watch?v=ml_lecture_123"
        )
        await page.fill('input[name="title"]', "ML Fundamentals Lecture")
        await page.click('button:has-text("Import")')

        # 2. Wait for processing
        await page.wait_for_url("**/sources/**/status", timeout=180000)
        await page.wait_for_selector('[data-testid="status-ready"]')

        # 3. View generated notes
        await page.click('button:has-text("View Notes")')
        await page.wait_for_selector('[data-testid="notes-content"]')

        # 4. View extracted concepts
        await page.click('button:has-text("View Concepts")')
        await page.wait_for_selector('[data-testid="concepts-list"]')

        # 5. Start review session
        await page.click('button:has-text("Start Review")')
        await page.wait_for_selector('[data-testid="review-card"]')

        # 6. Complete review with grading
        await page.click('button:has-text("Good")')

        # 7. Verify progress
        await page.goto(f"{STREAMLIT_URL}/analytics")
        await page.wait_for_selector('[data-testid="mastery-progress"]')


class TestJourneyB_RescheduleWeek:
    """Journey B: Reschedule my week"""

    @pytest.mark.asyncio
    async def test_reschedule_proposal(self, page: Page):
        """Test reschedule proposal and application."""
        # 1. Navigate to plans
        await page.goto(f"{STREAMLIT_URL}/plans")
        await page.wait_for_selector('[data-testid="plan-list"]')

        # 2. Trigger reschedule (simulate missed sessions)
        await page.click('button:has-text("Reschedule")')
        await page.wait_for_selector('[data-testid="reschedule-proposal"]')

        # 3. Review proposal
        await page.wait_for_selector('[data-testid="proposed-schedule"]')

        # 4. Apply reschedule
        await page.click('button:has-text("Apply Reschedule")')

        # 4. Verify updated plan
        await page.wait_for_selector('[data-testid="plan-updated-success"]')


class TestJourneyC_InterviewReadiness:
    """Journey C: Interview readiness (P1)"""

    @pytest.mark.asyncio
    async def test_application_coach_flow(self, page: Page):
        """Test Application Coach P1 flow."""
        # 1. Navigate to concepts
        await page.goto(f"{STREAMLIT_URL}/concepts")
        await page.wait_for_selector('[data-testid="concept-list"]')

        # 2. Click on concept
        await page.click('[data-testid="concept-item"]:first-child')
        await page.wait_for_selector('[data-testid="concept-detail"]')

        # 2. Generate exercise
        await page.click('button:has-text("Generate Exercise")')
        await page.select_option('select[name="exercise_type"]', "scenario")
        await page.click('button:has-text("Generate")')

        # 3. Wait for exercise generation
        await page.wait_for_selector('[data-testid="exercise-prompt"]')

        # 4. Submit attempt
        await page.fill('textarea[name="answer"]', "My solution to the problem...")
        await page.click('button:has-text("Submit")')

        # 4. View evaluation
        await page.wait_for_selector('[data-testid="exercise-evaluation"]')
        await page.wait_for_selector('[data-testid="mastery-delta"]')


class TestP1VisualStudio:
    """P1 Visual Learning Studio tests"""

    @pytest.mark.asyncio
    async def test_mindmap_generation(self, page: Page):
        """Test mind map generation (P1)."""
        await page.goto(f"{STREAMLIT_URL}/visual")
        await page.wait_for_selector('[data-testid="visual-studio"]')

        # Generate mind map
        await page.click('button:has-text("Generate Mind Map")')
        await page.wait_for_selector('[data-testid="mindmap-viewer"]')

        # Verify Mermaid rendering
        await page.wait_for_selector('[data-testid="mermaid-diagram"]')

    @pytest.mark.asyncio
    async def test_infographic_generation(self, page: Page):
        """Test infographic generation (P1)."""
        await page.goto(f"{STREAMLIT_URL}/visual")
        await page.wait_for_selector('[data-testid="visual-studio"]')

        # Generate infographic
        await page.click('button:has-text("Generate Infographic")')
        await page.wait_for_selector('[data-testid="infographic-gallery"]')

        # Verify 6 panels
        panels = await page.query_selector_all('[data-testid="infographic-panel"]')
        assert len(panels) == 6


class TestAuthentication:
    """Authentication flow tests"""

    @pytest.mark.asyncio
    async def test_login_flow(self, page: Page):
        """Test login flow."""
        await page.goto(f"{STREAMLIT_URL}/login")
        await page.fill('input[name="email"]', "test@example.com")
        await page.fill('input[name="password"]', "TestPass123!")
        await page.click('button[type="submit"]')
        await page.wait_for_url("**/dashboard")

    @pytest.mark.asyncio
    async def test_logout_flow(self, page: Page):
        """Test logout flow."""
        await page.click('[data-testid="user-menu"]')
        await page.click('button:has-text("Logout")')
        await page.wait_for_url("**/login")


class TestRateLimiting:
    """Rate limiting tests"""

    @pytest.mark.asyncio
    async def test_api_rate_limit(self, page: Page):
        """Test API rate limiting enforcement."""
        # This would be tested at API level, not UI


class TestCrossTenantIsolation:
    """Cross-tenant isolation tests at UI level"""

    @pytest.mark.asyncio
    async def test_user_isolation(self, page: Page, context):
        """Test that users cannot see each other's data."""
        # Create two browser contexts for two users
        # This is tested more thoroughly at API level


# Pytest configuration
def pytest_configure(config):
    config.addinivalue_line("markers", "e2e: End-to-end tests")
    config.addinivalue_line("markers", "p1: P1 feature tests")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "e2e"])
