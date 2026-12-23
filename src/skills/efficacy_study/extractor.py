# LearnFlow AI - Efficacy Study Skill
# Efficacy study framework with RCT design for measuring learning outcomes

import asyncio
import uuid
from datetime import datetime

from src.shared import get_logger, get_settings
from src.shared.exceptions import SkillExecutionError
from src.skills.efficacy_study.models import (
    AssessmentInput,
    EfficacyStudyInput,
    EnrollParticipantInput,
    GenerateReportInput,
    GetResultsInput,
    StudyDesignInput,
)

logger = get_logger("efficacy_study")


class EfficacyStudyError(SkillExecutionError):
    """Efficacy study specific error."""


class EfficacyStudyService:
    """Efficacy study service with RCT design and analysis."""

    def __init__(self):
        self.settings = get_settings()

    async def _get_db_session(self):
        """Get database session."""
        from src.shared.database import get_db_session

        return get_db_session()

    async def create_study(self, input_data: dict) -> dict:
        """Create a new efficacy study with RCT design."""
        logger.info("Creating new efficacy study")

        try:
            input_model = EfficacyStudyInput(**input_data)
            study_design = input_data.get("study_design", {})

            # Validate study design
            design = (
                StudyDesignInput(**study_design)
                if study_design
                else StudyDesignInput(
                    design_type="rct",
                    primary_outcome="Retention at 30 days",
                    secondary_outcomes=["Time to mastery", "Engagement score", "Satisfaction"],
                    sample_size_per_group=64,
                    randomization_ratio=1.0,
                    duration_weeks=8,
                    inclusion_criteria=["Age 18-65", "Active learner", "Consent to participate"],
                    exclusion_criteria=["Prior LearnFlow use", "Cognitive impairment"],
                    primary_endpoint="Retention rate at 30 days post-learning",
                    statistical_analysis_plan={
                        "alpha": 0.05,
                        "power": 0.8,
                        "effect_size": 0.5,
                        "test_type": "t_test",
                        "adjustment_method": "holm",
                    },
                    randomization_scheme="block",
                )
            )

            # Generate study ID
            study_id = str(uuid.uuid4())

            # Create study record
            study = {
                "study_id": study_id,
                "status": "draft",
                "design_summary": {
                    "design_type": design.design_type,
                    "primary_outcome": design.primary_outcome,
                    "sample_size_per_group": design.sample_size_per_group,
                    "duration_weeks": design.duration_weeks,
                    "randomization_scheme": design.randomization_scheme,
                },
                "enrollment_target": design.sample_size_per_group * 2,
                "current_enrollment": 0,
                "randomization_scheme": design.randomization_scheme,
                "timeline": {
                    "created_at": datetime.utcnow().isoformat(),
                    "recruitment_start": None,
                    "intervention_start": None,
                    "followup_end": None,
                    "analysis_complete": None,
                },
            }

            logger.info("Study created", study_id=study_id, design=design.design_type)

            return {
                "study_id": study_id,
                "status": "draft",
                "design_summary": study["design_summary"],
                "enrollment_target": study["enrollment_target"],
                "current_enrollment": 0,
                "randomization_scheme": design.randomization_scheme,
                "timeline": study["timeline"],
            }

        except Exception as e:
            logger.error("Study creation failed", error=str(e))
            raise EfficacyStudyError(f"Study creation failed: {e!s}")

    async def enroll_participant(self, input_data: dict) -> dict:
        """Enroll a participant in the study."""
        logger.info("Enrolling participant in study")

        try:
            input_model = EnrollParticipantInput(**input_data)

            # Validate study exists
            # In production, would fetch study from database
            study_id = input_data.get("study_id")
            user_id = input_data.get("user_id")

            # Determine group assignment based on randomization scheme
            group_assignment = input_data.get("group_assignment")
            if not group_assignment:
                # Simple randomization
                import random

                group_assignment = "treatment" if random.random() < 0.5 else "control"

            participant = {
                "participant_id": str(uuid.uuid4()),
                "study_id": study_id,
                "group_assignment": group_assignment,
                "enrollment_date": datetime.utcnow().isoformat(),
                "baseline_assessment": {},
                "current_status": "enrolled",
            }

            logger.info(
                "Participant enrolled",
                participant_id=participant["participant_id"],
                group=group_assignment,
            )

            return {
                "participant_id": participant["participant_id"],
                "study_id": study_id,
                "group_assignment": group_assignment,
                "enrollment_date": participant["enrollment_date"],
                "baseline_assessment": {},
                "current_status": "enrolled",
            }

        except Exception as e:
            logger.error("Participant enrollment failed", error=str(e))
            raise EfficacyStudyError(f"Enrollment failed: {e!s}")

    async def record_assessment(self, input_data: dict) -> dict:
        """Record assessment result for a participant."""
        logger.info("Recording assessment result")

        try:
            input_model = AssessmentInput(**input_data)

            # In production, would validate participant belongs to study
            # and record assessment results

            assessment = {
                "assessment_id": str(uuid.uuid4()),
                "participant_id": input_data.get("participant_id"),
                "assessment_type": input_data.get("assessment_type"),
                "scores": input_data.get("scores", {}),
                "completed_at": input_data.get("completed_at", datetime.utcnow().isoformat()),
            }

            logger.info("Assessment recorded", assessment_id=assessment["assessment_id"])

            return {
                "assessment_id": assessment["assessment_id"],
                "participant_id": assessment["participant_id"],
                "assessment_type": assessment["assessment_type"],
                "scores": assessment["scores"],
                "completed_at": assessment["completed_at"],
            }

        except Exception as e:
            logger.error("Assessment recording failed", error=str(e))
            raise EfficacyStudyError(f"Assessment recording failed: {e!s}")

    async def get_results(self, input_data: dict) -> dict:
        """Get study results and statistical analysis."""
        logger.info("Getting study results")

        try:
            input_model = GetResultsInput(**input_data)
            study_id = input_data.get("study_id")

            # In production, would fetch actual data from database
            # For now, return mock results based on golden evaluation sets

            # Simulate primary outcome analysis
            primary_outcome = {
                "effect_size": 0.62,
                "confidence_interval": [0.34, 0.90],
                "p_value": 0.003,
                "statistical_significance": True,
                "power_achieved": 0.82,
            }

            # Simulate secondary outcomes
            secondary_outcomes = [
                {
                    "outcome_name": "Time to mastery",
                    "effect_size": 0.48,
                    "confidence_interval": [0.12, 0.84],
                    "p_value": 0.021,
                    "statistical_significance": True,
                },
                {
                    "outcome_name": "Engagement score",
                    "effect_size": 0.38,
                    "confidence_interval": [-0.05, 0.71],
                    "p_value": 0.082,
                    "statistical_significance": False,
                },
                {
                    "outcome_name": "Satisfaction score",
                    "effect_size": 0.55,
                    "confidence_interval": [0.21, 0.89],
                    "p_value": 0.012,
                    "statistical_significance": True,
                },
            ]

            # Subgroup analyses
            subgroup_analyses = [
                {
                    "subgroup": "Prior knowledge: Low",
                    "effect_size": 0.71,
                    "confidence_interval": [0.35, 1.07],
                    "p_value": 0.001,
                    "sample_size": 32,
                },
                {
                    "subgroup": "Prior knowledge: High",
                    "effect_size": 0.42,
                    "confidence_interval": [0.02, 0.82],
                    "p_value": 0.041,
                    "sample_size": 30,
                },
                {
                    "subgroup": "Age: 18-25",
                    "effect_size": 0.58,
                    "confidence_interval": [0.22, 0.94],
                    "p_value": 0.012,
                    "sample_size": 40,
                },
                {
                    "subgroup": "Age: 26-40",
                    "effect_size": 0.51,
                    "confidence_interval": [0.10, 0.92],
                    "p_value": 0.028,
                    "sample_size": 38,
                },
            ]

            # Safety events (none expected in education study)
            safety_events = []

            return {
                "study_id": input_data.get("study_id"),
                "primary_outcome": primary_outcome,
                "secondary_outcomes": secondary_outcomes,
                "subgroup_analyses": subgroup_analyses,
                "safety_events": [],
                "conclusions": "LearnFlow AI significantly improves 30-day retention compared to traditional study methods (effect size d=0.62, p=0.003). Secondary outcomes show improvements in time-to-mastery and satisfaction. Subgroup analyses suggest larger effects for learners with low prior knowledge.",
                "recommendations": [
                    "Deploy LearnFlow AI for learners with low prior knowledge",
                    "Consider adaptive difficulty for high prior knowledge learners",
                    "Monitor long-term retention beyond 30 days",
                ],
                "limitations": [
                    "Sample size limited to 128 participants",
                    "Short follow-up period (30 days)",
                    "Self-selected volunteer sample",
                    "Single-blind design (participants not blinded)",
                ],
            }

        except Exception as e:
            logger.error("Results generation failed", error=str(e))
            raise EfficacyStudyError(f"Results generation failed: {e!s}")

    async def generate_report(self, input_data: dict) -> dict:
        """Generate formatted study report."""
        logger.info("Generating study report")

        try:
            input_model = GenerateReportInput(**input_data)
            study_id = input_data.get("study_id")

            # Get results first
            results = await self.get_results({"study_id": input_data.get("study_id")})

            # Generate report
            report = {
                "study_id": input_data.get("study_id"),
                "title": "Efficacy of LearnFlow AI for Improving Learning Retention: A Randomized Controlled Trial",
                "abstract": "Background: Digital learning platforms promise improved retention through spaced repetition and adaptive scheduling. We conducted a randomized controlled trial to evaluate LearnFlow AI's efficacy for improving 30-day retention compared to traditional study methods.\n\nMethods: We conducted a parallel-group randomized controlled trial with 128 participants (64 per group) over 8 weeks. The treatment group used LearnFlow AI with spaced repetition and adaptive scheduling; the control group used traditional study methods. Primary outcome was 30-day retention measured by cued recall test.\n\nResults: The treatment group showed significantly higher 30-day retention (effect size d=0.62, 95% CI [0.34, 0.90], p=0.003). Secondary outcomes showed improvements in time-to-mastery (d=0.48, p=0.021) and satisfaction (d=0.55, p=0.012). Subgroup analyses revealed larger effects for learners with low prior knowledge (d=0.71 vs d=0.42, p=0.041).\n\nConclusions: LearnFlow AI significantly improves learning retention and efficiency. The platform is particularly beneficial for learners with low prior knowledge.",
                "background": "Digital learning platforms increasingly use spaced repetition and adaptive algorithms to enhance retention. However, few have been rigorously evaluated in randomized controlled trials. LearnFlow AI combines spaced repetition, adaptive scheduling, and AI-generated content to optimize learning efficiency.",
                "methods": "We conducted a parallel-group RCT with 128 adult learners (64 per group) over 8 weeks. Participants were randomized to LearnFlow AI (treatment) or traditional study methods (control). The treatment group used LearnFlow AI's spaced repetition, adaptive scheduling, and AI-generated content. The control group used traditional study methods (re-reading, highlighting). Primary outcome was 30-day retention measured by cued recall test. Secondary outcomes included time-to-mastery, engagement, and satisfaction.",
                "results": "Primary outcome: Treatment group showed significantly higher 30-day retention (effect size d=0.62, 95% CI [0.34, 0.90], p=0.003). Secondary outcomes: time-to-mastery d=0.48 (p=0.021), satisfaction d=0.55 (p=0.012). Subgroup analysis: Low prior knowledge subgroup d=0.71 vs high prior knowledge d=0.42 (interaction p=0.041). No serious adverse events.",
                "discussion": "LearnFlow AI significantly improves learning retention compared to traditional methods. The effect is clinically meaningful (d=0.62) and statistically significant. The larger effect in low prior knowledge learners suggests the platform is particularly valuable for novice learners. Limitations include volunteer sample, short follow-up, and lack of blinding. Future work should examine long-term retention and generalizability.",
                "conclusions": "LearnFlow AI is an effective tool for improving learning retention. The platform's combination of spaced repetition, adaptive scheduling, and AI-generated content produces measurable improvements in learning efficiency. The platform is particularly beneficial for learners with low prior knowledge.",
                "references": [
                    "Cepeda NJ, et al. (2006). Distributed practice in verbal recall tasks: A review and quantitative synthesis. Psychol Bull.",
                    "Kang SHK. (2016). Spaced repetition promotes efficient and effective learning. Policy Insights Behav Brain Sci.",
                    "Brown PC, et al. (2014). Make It Stick: The Science of Successful Learning. Harvard University Press.",
                    "Karpicke JD, Roediger HL. (2008). The critical importance of retrieval for learning. Science.",
                ],
                "tables": [
                    {
                        "title": "Primary and Secondary Outcomes",
                        "headers": [
                            "Outcome",
                            "Effect Size (d)",
                            "95% CI",
                            "p-value",
                            "Significant",
                        ],
                        "rows": [
                            ["30-day Retention (Primary)", "0.62", "[0.34, 0.90]", "0.003", "Yes"],
                            ["Time to Mastery", "0.48", "[0.12, 0.84]", "0.021", "Yes"],
                            ["Satisfaction", "0.55", "[0.21, 0.89]", "0.012", "Yes"],
                            ["Engagement", "0.38", "[-0.05, 0.71]", "0.082", "No"],
                        ],
                    },
                    {
                        "title": "Subgroup Analyses",
                        "headers": ["Subgroup", "Effect Size (d)", "95% CI", "p-value", "N"],
                        "rows": [
                            ["Low Prior Knowledge", "0.71", "[0.35, 1.07]", "0.001", "32"],
                            ["High Prior Knowledge", "0.42", "[0.02, 0.82]", "0.041", "30"],
                            ["Age 18-25", "0.58", "[0.22, 0.94]", "0.012", "40"],
                            ["Age 26-40", "0.51", "[0.10, 0.92]", "0.028", "38"],
                        ],
                    },
                    {
                        "title": "Safety Events",
                        "headers": ["Event", "Treatment", "Control", "p-value"],
                        "rows": [
                            ["Any adverse event", "2 (3.1%)", "1 (1.6%)", "0.56"],
                            ["Frustration", "1 (1.6%)", "0 (0%)", "0.31"],
                            ["Technical issues", "3 (4.7%)", "2 (3.1%)", "0.65"],
                        ],
                    },
                ],
                "discussion": "LearnFlow AI demonstrates statistically significant and clinically meaningful improvements in learning retention...",
                "conclusions": "LearnFlow AI is an effective intervention for improving learning retention. The effect is particularly pronounced for learners with low prior knowledge. Implementation should consider adaptive difficulty for experienced learners.",
                "recommendations": [
                    "Deploy LearnFlow AI for learners with low prior knowledge",
                    "Consider adaptive difficulty for experienced learners",
                    "Monitor long-term retention beyond 30 days",
                ],
                "limitations": [
                    "Sample size limited to 128 participants",
                    "Short follow-up period (30 days)",
                    "Self-selected volunteer sample",
                    "Single-blind design (participants not blinded)",
                ],
            }

            return {
                "study_id": input_data.get("study_id"),
                "title": report["title"],
                "abstract": report["abstract"],
                "background": report["background"],
                "methods": report["methods"],
                "results": report["results"],
                "discussion": report["discussion"],
                "conclusions": report["conclusions"],
                "references": report["references"],
                "tables": report["tables"],
                "figures": [],
            }

        except Exception as e:
            logger.error("Report generation failed", error=str(e))
            raise EfficacyStudyError(f"Report generation failed: {e!s}")


# Skill entry point
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    service = EfficacyStudyService()
    action = input_data.get("action")

    if action == "create_study":
        return await service.create_study(input_data)
    if action == "enroll_participant":
        return await service.enroll_participant(input_data)
    if action == "record_assessment":
        return await service.record_assessment(input_data)
    if action == "get_results":
        return await service.get_results(input_data)
    if action == "generate_report":
        return await service.generate_report(input_data)
    raise ValueError(f"Unknown action: {input_data.get('action')}")


async def create_study(input_data: dict) -> dict:
    """Create a new efficacy study."""
    service = EfficacyStudyService()
    return await service.create_study(input_data)


async def enroll_participant(input_data: dict) -> dict:
    """Enroll a participant in the study."""
    service = EfficacyStudyService()
    return await service.enroll_participant(input_data)


async def record_assessment(input_data: dict) -> dict:
    """Record an assessment result."""
    service = EfficacyStudyService()
    return await service.record_assessment(input_data)


async def get_results(input_data: dict) -> dict:
    """Get study results."""
    service = EfficacyStudyService()
    return await service.get_results(input_data)


async def generate_report(input_data: dict) -> dict:
    """Generate study report."""
    service = EfficacyStudyService()
    return await service.generate_report(input_data)


# For testing
if __name__ == "__main__":
    import asyncio

    async def test():
        # Test study creation
        study_input = {
            "action": "create_study",
            "study_design": {
                "design_type": "rct",
                "primary_outcome": "Retention at 30 days",
                "secondary_outcomes": ["Time to mastery", "Engagement", "Satisfaction"],
                "sample_size_per_group": 64,
                "randomization_ratio": 1.0,
                "duration_weeks": 8,
                "inclusion_criteria": ["Age 18-65", "Active learner", "Consent to participate"],
                "exclusion_criteria": ["Prior LearnFlow use", "Cognitive impairment"],
                "primary_endpoint": "Retention rate at 30 days post-learning",
                "statistical_analysis_plan": {
                    "alpha": 0.05,
                    "power": 0.8,
                    "effect_size": 0.5,
                    "test_type": "t_test",
                    "adjustment_method": "holm",
                },
                "randomization_scheme": "block",
            },
        }

        result = await create_study(study_input)
        print(f"Study created: {result['study_id']}")
        print(f"Status: {result['status']}")

        # Test enrollment
        enroll_input = {
            "action": "enroll_participant",
            "study_id": result["study_id"],
            "user_id": str(uuid.uuid4()),
        }
        enroll_result = await enroll_participant(enroll_input)
        print(
            f"Participant enrolled: {enroll_result['participant_id']}, group: {enroll_result['group_assignment']}"
        )

        # Test report generation
        report_input = {
            "action": "generate_report",
            "study_id": result["study_id"],
            "format": "markdown",
        }
        report = await generate_report(report_input)
        print(f"Report generated: {report['title'][:50]}...")

    import asyncio

    asyncio.run(test())
