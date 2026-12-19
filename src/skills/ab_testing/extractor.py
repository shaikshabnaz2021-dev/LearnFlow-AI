# LearnFlow AI - A/B Testing Framework
# A/B testing framework for growth experiments with statistical significance

import hashlib
import uuid
from datetime import datetime

from sqlalchemy import select

from src.shared import get_logger, get_settings
from src.shared.database import get_db_session
from src.skills.ab_testing.models import (
    AssignVariantInput,
    CreateExperimentInput,
    ExperimentConfigInput,
    ExperimentResultInput,
    RecordEventInput,
    StopExperimentInput,
)

logger = get_logger("ab_testing")


class ABTestingError(Exception):
    """A/B testing specific error."""


class ABTestingFramework:
    """A/B testing framework for growth experiments with statistical significance."""

    def __init__(self):
        self.settings = get_settings()

    def _hash_user_to_variant(
        self, user_id: str, experiment_id: str, variant_weights: list[float]
    ) -> int:
        """Deterministically assign user to variant based on consistent hashing."""
        # Create a deterministic hash from user_id + experiment_id
        hash_input = f"{user_id}:{experiment_id}"
        hash_value = int(hashlib.md5(hash_input.encode(), usedforsecurity=False).hexdigest(), 16)

        # Map to variant based on weights
        cumulative = 0.0
        for i, weight in enumerate(variant_weights):
            cumulative += weight
            if hash_value / (2**128) < cumulative:
                return i
        return len(variant_weights) - 1

    async def _get_db_session(self):
        """Get database session."""
        from src.shared.database import get_db_session

        return get_db_session()

    async def _get_or_create_experiment(self, experiment_id: str, db_session) -> dict:
        """Get or create experiment record."""
        from sqlalchemy import select

        from src.infrastructure.database.models import Experiment, ExperimentVariant

        result = await db_session.execute(select(Experiment).where(Experiment.id == experiment_id))
        experiment = result.scalar_one_or_none()

        if not experiment:
            raise ValueError(f"Experiment {experiment_id} not found")

        # Get variants
        result = await db_session.execute(
            select(ExperimentVariant).where(ExperimentVariant.experiment_id == experiment_id)
        )
        variants = result.scalars().all()

        return {
            "experiment": experiment,
            "variants": variants,
        }

    async def create_experiment(self, input_data: dict) -> dict:
        """Create a new A/B test experiment."""
        logger.info("Creating new A/B test experiment")

        try:
            input_model = CreateExperimentInput(**input_data)
            config = input_data.get("experiment_config", {})

            # Validate config
            config_model = ExperimentConfigInput(**config)

            # Validate weights sum to 1.0
            total_weight = sum(v.weight for v in config_model.variants)
            if abs(total_weight - 1.0) > 0.001:
                raise ValueError("Variant weights must sum to 1.0")

            # Validate at least 2 variants
            if len(config_model.variants) < 2:
                raise ValueError("At least 2 variants required")

            # Generate experiment ID
            experiment_id = str(uuid.uuid4())

            async with get_db_session() as db_session:
                from src.infrastructure.database.models import Experiment, ExperimentVariant

                # Create experiment record
                experiment = Experiment(
                    id=experiment_id,
                    name=config_model.name,
                    hypothesis=config_model.hypothesis,
                    primary_metric=config_model.primary_metric,
                    success_criteria=config_model.success_criteria.model_dump(),
                    status="draft",
                    created_at=datetime.utcnow(),
                )
                db_session.add(experiment)

                # Create variant records
                for _i, variant in enumerate(config_model.variants):
                    variant_record = ExperimentVariant(
                        id=str(uuid.uuid4()),
                        experiment_id=experiment_id,
                        variant_id=variant.id,
                        name=variant.name,
                        weight=variant.weight,
                        config=variant.config,
                        status="active",
                    )
                    db_session.add(variant_record)

                await db_session.commit()

                logger.info(
                    "Experiment created",
                    experiment_id=experiment_id,
                    variants=len(config_model.variants),
                )

                return {
                    "experiment_id": experiment_id,
                    "name": config_model.name,
                    "status": "draft",
                    "variants": [v.model_dump() for v in config_model.variants],
                    "created_at": datetime.utcnow().isoformat(),
                }

        except Exception as e:
            logger.error("Experiment creation failed", error=str(e))
            raise ABTestingError(f"Experiment creation failed: {e!s}")

    async def assign_variant(self, input_data: dict) -> dict:
        """Assign user to experiment variant."""
        logger.info("Assigning variant", experiment_id=input_data.get("experiment_id"))

        try:
            input_model = AssignVariantInput(**input_data)

            async with get_db_session() as db_session:
                # Get experiment and variants
                experiment_data = await self._get_or_create_experiment(
                    input_data["experiment_id"], db_session
                )
                experiment = experiment_data["experiment"]
                variants = experiment_data["variants"]

                if experiment.status != "running":
                    raise ABTestingError(f"Experiment is not running (status: {experiment.status})")

                # Check if user already assigned
                from sqlalchemy import select

                from src.infrastructure.database.models import ExperimentAssignment

                result = await db_session.execute(
                    select(ExperimentAssignment).where(
                        ExperimentAssignment.experiment_id == input_data["experiment_id"],
                        ExperimentAssignment.user_id == input_data["user_id"],
                    )
                )
                existing = result.scalar_one_or_none()

                if existing:
                    # Return existing assignment
                    variant = next(v for v in variants if v.variant_id == existing.variant_id)
                    return {
                        "variant_id": variant.variant_id,
                        "variant_name": variant.name,
                        "config": variant.config,
                    }

                # Assign variant using consistent hashing
                variant_weights = [v.weight for v in sorted(variants, key=lambda v: v.variant_id)]
                variant_index = self._hash_user_to_variant(
                    input_data["user_id"], input_data["experiment_id"], variant_weights
                )

                assigned_variant = variants[variant_index]

                # Record assignment
                assignment = ExperimentAssignment(
                    id=str(uuid.uuid4()),
                    experiment_id=input_data["experiment_id"],
                    user_id=input_data["user_id"],
                    variant_id=assigned_variant.variant_id,
                    assigned_at=datetime.utcnow(),
                )
                db_session.add(assignment)
                await db_session.commit()

                logger.info(
                    "Variant assigned",
                    user_id=input_data["user_id"],
                    variant=assigned_variant.variant_id,
                )

                return {
                    "variant_id": assigned_variant.variant_id,
                    "variant_name": assigned_variant.name,
                    "config": assigned_variant.config,
                }

        except Exception as e:
            logger.error("Variant assignment failed", error=str(e))
            raise ABTestingError(f"Variant assignment failed: {e!s}")

    def _hash_user_to_variant(
        self, user_id: str, experiment_id: str, variant_weights: list[float]
    ) -> int:
        """Deterministically assign user to variant based on consistent hashing."""
        hash_input = f"{user_id}:{experiment_id}"
        hash_value = int(hashlib.md5(hash_input.encode(), usedforsecurity=False).hexdigest(), 16)

        cumulative = 0.0
        for i, weight in enumerate(variant_weights):
            cumulative += weight
            if hash_value / (2**128) < cumulative:
                return i
        return len(variant_weights) - 1

    async def record_event(self, input_data: dict) -> dict:
        """Record experiment event for analysis."""
        logger.info("Recording experiment event", experiment_id=input_data.get("experiment_id"))

        try:
            input_model = RecordEventInput(**input_data)

            async with get_db_session() as db_session:
                from sqlalchemy import select

                from src.infrastructure.database.models import ExperimentAssignment, ExperimentEvent

                # Verify user is in experiment
                result = await db_session.execute(
                    select(ExperimentAssignment).where(
                        ExperimentAssignment.experiment_id == input_data["experiment_id"],
                        ExperimentAssignment.user_id == input_data["user_id"],
                    )
                )
                assignment = result.scalar_one_or_none()

                if not assignment:
                    raise ABTestingError("User not assigned to this experiment")

                # Record event
                event = ExperimentEvent(
                    id=str(uuid.uuid4()),
                    experiment_id=input_data["experiment_id"],
                    user_id=input_data["user_id"],
                    variant_id=assignment.variant_id,
                    event_name=input_data["event_name"],
                    event_value=input_data.get("event_value", 1.0),
                    properties=input_data.get("properties", {}),
                    timestamp=datetime.utcnow(),
                )
                db_session.add(event)
                await db_session.commit()

                logger.info("Event recorded", event_name=input_data["event_name"])
                return {"status": "recorded", "event_id": str(event.id)}

        except Exception as e:
            logger.error("Event recording failed", error=str(e))
            raise ABTestingError(f"Event recording failed: {e!s}")

    async def get_results(self, input_data: dict) -> dict:
        """Get experiment results with statistical analysis."""
        logger.info("Getting experiment results", experiment_id=input_data.get("experiment_id"))

        try:
            input_model = ExperimentResultInput(**input_data)

            async with get_db_session() as db_session:
                from sqlalchemy import func, select

                from src.infrastructure.database.models import (
                    Experiment,
                    ExperimentAssignment,
                    ExperimentEvent,
                    ExperimentVariant,
                )

                result = await db_session.execute(
                    select(Experiment).where(Experiment.id == input_data["experiment_id"])
                )
                experiment = result.scalar_one_or_none()

                if not experiment:
                    raise ABTestingError(f"Experiment {input_data['experiment_id']} not found")

                result = await db_session.execute(
                    select(ExperimentVariant).where(
                        ExperimentVariant.experiment_id == input_data["experiment_id"]
                    )
                )
                variants = result.scalars().all()

                variant_stats: list[dict] = []
                for variant in variants:
                    assignments_result = await db_session.execute(
                        select(func.count())
                        .select_from(ExperimentAssignment)
                        .where(
                            ExperimentAssignment.experiment_id == experiment.id,
                            ExperimentAssignment.variant_id == variant.variant_id,
                        )
                    )
                    sample_size = max(1, assignments_result.scalar() or 1)

                    events_result = await db_session.execute(
                        select(func.count())
                        .select_from(ExperimentEvent)
                        .where(
                            ExperimentEvent.experiment_id == experiment.id,
                            ExperimentEvent.variant_id == variant.variant_id,
                            ExperimentEvent.event_name == experiment.primary_metric,
                        )
                    )
                    conversions = events_result.scalar() or 0

                    conversion_rate = conversions / sample_size

                    # Wilson score interval (95%)
                    import math

                    z = 1.96
                    p = conversions / sample_size
                    se = math.sqrt(p * (1 - p) / sample_size)
                    margin = z * se

                    variant_stats.append(
                        {
                            "variant_id": variant.variant_id,
                            "variant_name": variant.name,
                            "sample_size": sample_size,
                            "conversions": conversions,
                            "conversion_rate": conversion_rate,
                            "confidence_interval": [
                                round(max(0, p - margin), 4),
                                round(min(1, p + margin), 4),
                            ],
                        }
                    )

                recommendation = "keep_control"
                reason = "Not enough variants with data to analyse"
                primary_metric: dict = {}

                if len(variant_stats) >= 2:
                    control = min(variant_stats, key=lambda v: v["sample_size"])
                    treatment = max(variant_stats, key=lambda v: v["sample_size"])

                    # Two-proportion z-test
                    p1 = control["conversion_rate"]
                    p2 = treatment["conversion_rate"]
                    n1 = control["sample_size"]
                    n2 = treatment["sample_size"]

                    pooled_p = (control["conversions"] + treatment["conversions"]) / (n1 + n2)
                    denom = pooled_p * (1 - pooled_p) * (1 / n1 + 1 / n2)
                    se = math.sqrt(denom) if denom > 0 else 0.0
                    z_score = (p2 - p1) / se if se > 0 else 0.0
                    p_value = math.erfc(abs(z_score) / math.sqrt(2)) if se > 0 else 1.0

                    variance = pooled_p * (1 - pooled_p)
                    effect_size = (p2 - p1) / math.sqrt(variance) if variance > 0 else 0.0

                    se_diff = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
                    diff = p2 - p1
                    ci_low = diff - 1.96 * se_diff
                    ci_high = diff + 1.96 * se_diff

                    power = math.erfc((1.959964 - abs(z_score)) / math.sqrt(2))

                    primary_metric = {
                        "effect_size": round(effect_size, 3),
                        "p_value": round(p_value, 4),
                        "confidence_interval": [round(ci_low, 4), round(ci_high, 4)],
                        "statistical_significance": p_value < 0.05,
                        "power_achieved": round(power, 3),
                    }

                    if p_value < 0.05 and effect_size > 0.05:
                        recommendation = "implement_variant"
                        reason = (
                            f"Statistically significant improvement "
                            f"(p={p_value:.4f}, effect size={effect_size:.3f})"
                        )
                    elif p_value >= 0.05 and effect_size > 0.05:
                        recommendation = "extend_experiment"
                        reason = (
                            f"Promising effect but not yet significant "
                            f"(p={p_value:.4f}, effect size={effect_size:.3f})"
                        )
                    else:
                        recommendation = "keep_control"
                        reason = f"No significant difference (p={p_value:.4f}, effect size={effect_size:.3f})"

                return {
                    "experiment_id": experiment.id,
                    "status": experiment.status,
                    "variants": variant_stats,
                    "primary_metric": primary_metric,
                    "recommendation": recommendation,
                    "recommendation_reason": reason,
                }

        except Exception as e:
            logger.error("Results calculation failed", error=str(e))
            raise ABTestingError(f"Results calculation failed: {e!s}")

    async def stop_experiment(self, input_data: dict) -> dict:
        """Stop an experiment."""
        logger.info("Stopping experiment", experiment_id=input_data.get("experiment_id"))

        try:
            input_model = StopExperimentInput(**input_data)

            from src.infrastructure.database.models import Experiment

            async with get_db_session() as db_session:
                result = await db_session.execute(
                    select(Experiment).where(Experiment.id == input_data["experiment_id"])
                )
                experiment = result.scalar_one_or_none()

                if not experiment:
                    raise ABTestingError(f"Experiment {input_data['experiment_id']} not found")

                experiment.status = "stopped"
                experiment.stopped_at = datetime.utcnow()
                experiment.stop_reason = input_data.get("reason", "Manual stop")

                await db_session.commit()

                logger.info("Experiment stopped", experiment_id=input_data["experiment_id"])

                return {
                    "experiment_id": input_data["experiment_id"],
                    "status": "stopped",
                    "reason": input_data.get("reason", "Manual stop"),
                }

        except Exception as e:
            logger.error("Experiment stop failed", error=str(e))
            raise ABTestingError(f"Experiment stop failed: {e!s}")


# Skill entry points
async def execute(input_data: dict) -> dict:
    """Skill entry point for LangGraph invocation."""
    framework = ABTestingFramework()
    action = input_data.get("action")

    if action == "create_experiment":
        return await framework.create_experiment(input_data)
    if action == "assign_variant":
        return await framework.assign_variant(input_data)
    if action == "record_event":
        return await framework.record_event(input_data)
    if action == "get_results":
        return await framework.get_results(input_data)
    if action == "stop_experiment":
        return await framework.stop_experiment(input_data)
    raise ValueError(f"Unknown action: {input_data.get('action')}")


async def create_experiment(input_data: dict) -> dict:
    """Create a new A/B test experiment."""
    framework = ABTestingFramework()
    return await framework.create_experiment(input_data)


async def assign_variant(input_data: dict) -> dict:
    """Assign user to experiment variant."""
    framework = ABTestingFramework()
    return await framework.assign_variant(input_data)


async def record_event(input_data: dict) -> dict:
    """Record experiment event."""
    framework = ABTestingFramework()
    return await framework.record_event(input_data)


async def get_results(input_data: dict) -> dict:
    """Get experiment results."""
    framework = ABTestingFramework()
    return await framework.get_results(input_data)


async def stop_experiment(input_data: dict) -> dict:
    """Stop an experiment."""
    framework = ABTestingFramework()
    return await framework.stop_experiment(input_data)


# For testing
if __name__ == "__main__":
    import asyncio
    import uuid as uuid_module

    async def test() -> None:
        framework = ABTestingFramework()

        create_payload = {
            "action": "create_experiment",
            "experiment_config": {
                "name": "Homepage CTA Test",
                "hypothesis": "Green button increases CTR",
                "variants": [
                    {
                        "id": "control",
                        "name": "Blue Button",
                        "weight": 0.5,
                        "config": {"color": "blue"},
                    },
                    {
                        "id": "treatment",
                        "name": "Green Button",
                        "weight": 0.5,
                        "config": {"color": "green"},
                    },
                ],
                "primary_metric": "ctr",
                "success_criteria": {
                    "minimum_detectable_effect": 0.05,
                    "alpha": 0.05,
                    "power": 0.8,
                    "minimum_sample_size": 1000,
                },
            },
        }

        result = await framework.create_experiment(create_payload)
        print(f"Experiment created: {result['experiment_id']}")

        assign_result = await framework.assign_variant(
            {
                "experiment_id": result["experiment_id"],
                "user_id": str(uuid_module.uuid4()),
            }
        )
        print(f"Assigned variant: {assign_result['variant_name']}")

    asyncio.run(test())
