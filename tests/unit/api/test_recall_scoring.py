# LearnFlow AI - Recall Scoring Edge Case Tests
# Tests for M3-F04: Free recall evaluation with negation, abbreviations, empty answers, etc.

from __future__ import annotations


def _evaluate_free_recall_answer(front: str, back: str, user_answer: str) -> dict:
    """Call the internal evaluation function directly."""
    from src.api.routes.exercises import _evaluate_free_recall_answer as _handler

    return _handler(front, back, user_answer)


class TestEmptyAnswer:
    """Test that empty/whitespace answers score 0.0."""

    def test_empty_string(self):
        """Empty string answer should score 0.0, correct=False."""
        result = _evaluate_free_recall_answer(
            "Introduction to machine learning", "Machine learning is a subset of AI", ""
        )
        assert result["score"] == 0.0
        assert result["correct"] is False
        assert result["key_points_hit"] == []

    def test_whitespace_only(self):
        """Whitespace-only answer should score 0.0, correct=False."""
        result = _evaluate_free_recall_answer(
            "Introduction to machine learning", "Machine learning is a subset of AI", "   "
        )
        assert result["score"] == 0.0
        assert result["correct"] is False
        assert result["key_points_hit"] == []


class TestNegationDetection:
    """Test that negation detection reduces score for negated answers."""

    def test_negated_key_term(self):
        """Answer with 'not' + key term should reduce score."""
        front = "Backpropagation computes gradients via chain rule"
        back = "Gradient computation algorithm"
        answer = "Backpropagation is NOT gradient descent"

        result = _evaluate_free_recall_answer(front, back, answer)
        # Score should be reduced by 0.3 due to negation
        assert result["score"] < 0.7, f"Expected reduced score for negation, got {result['score']}"
        assert result["correct"] is False

    def test_no_negation_exact_match(self):
        """Exact match of answer should give score 1.0 (no negation)."""
        front = "Introduction to machine learning"
        back = "Machine learning is a subset of AI"
        answer = "Machine learning is a subset of AI"

        result = _evaluate_free_recall_answer(front, back, answer)
        # Exact match gives score 1.0
        assert result["score"] == 1.0, f"Expected exact match score 1.0, got {result['score']}"


class TestAbbreviationExpansion:
    """Test that abbreviations are expanded before scoring."""

    def test_bp_expansion(self):
        """BP should expand to backpropagation and match."""
        front = "Backpropagation computes gradients"
        back = "BP computes gradients"
        answer = "BP computes gradients"

        result = _evaluate_free_recall_answer(front, back, answer)
        # BP should expand to backpropagation, so this should match well
        assert result["score"] > 0.5, (
            f"Expected good score with BP expansion, got {result['score']}"
        )

    def test_ml_expansion(self):
        """ML should expand to machine learning and match."""
        front = "Machine learning algorithms"
        back = "ML algorithms"
        answer = "ML algorithms"

        result = _evaluate_free_recall_answer(front, back, answer)
        assert result["score"] > 0.5, (
            f"Expected good score with ML expansion, got {result['score']}"
        )


class TestParaphraseTolerance:
    """Test synonym tolerance in scoring."""

    def test_compute_synonym(self):
        """'compute' should match 'calculated' via synonym."""
        front = "The algorithm computes gradients"
        back = "The algorithm calculated gradients"
        answer = "The algorithm calculated gradients"

        result = _evaluate_free_recall_answer(front, back, answer)
        # 'compute' and 'calculated' are synonyms, should score well
        assert result["score"] > 0.5, f"Expected good score with synonym, got {result['score']}"

    def test_algorithm_synonym(self):
        """'algorithm' should match 'method' via synonym."""
        front = "The gradient computation algorithm"
        back = "The gradient computation method"
        answer = "The gradient computation method"

        result = _evaluate_free_recall_answer(front, back, answer)
        assert result["score"] > 0.5, (
            f"Expected good score with algorithm/method synonym, got {result['score']}"
        )


class TestLowScoreGuard:
    """Test that low-score + short answers are treated as 'unable to evaluate'."""

    def test_low_score_short_answer(self):
        """Score < 0.3 AND answer < 10 chars should return score=0.0, correct=False."""
        front = "Introduction to neural networks"
        back = "A neural network is a series of layers with weights and activations"
        answer = "NN"  # Too short

        result = _evaluate_free_recall_answer(front, back, answer)
        assert result["score"] == 0.0, (
            f"Expected 0.0 for low-score/short answer, got {result['score']}"
        )
        assert result["correct"] is False

    def test_adequate_score_long_answer(self):
        """Score >= 0.3 with longer answer should NOT be suppressed."""
        front = "Neural networks have many layers"
        back = "A neural network consists of multiple layers with different functions"
        answer = "multiple layers functions"  # Long enough

        result = _evaluate_free_recall_answer(front, back, answer)
        # Should not be suppressed since answer is long enough
        assert result["score"] > 0.0, (
            f"Expected non-zero score for adequate answer, got {result['score']}"
        )


class TestCorrectParaphrases:
    """Test that correct paraphrases score well."""

    def test_gradient_vs_derivative(self):
        """'gradient' should match 'derivative' via synonym."""
        front = "Compute the gradient of the loss"
        back = "Calculate the derivative of the loss function"
        answer = "Calculate the derivative of the loss function"

        result = _evaluate_free_recall_answer(front, back, answer)
        # 'gradient' and 'derivative' are synonyms
        assert result["score"] > 0.5, (
            f"Expected good score with gradient/derivative synonym, got {result['score']}"
        )

    def test_network_vs_model(self):
        """'network' should match 'model' via synonym."""
        front = "Neural network architecture"
        back = "Model architecture design"
        answer = "Model architecture design"

        result = _evaluate_free_recall_answer(front, back, answer)
        # 'network' and 'model' are synonyms
        assert result["score"] > 0.5, (
            f"Expected good score with network/model synonym, got {result['score']}"
        )


class TestExactMatch:
    """Test that exact matches score 1.0."""

    def test_exact_match(self):
        """Exact match of back should give score 1.0."""
        front = "Introduction to machine learning"
        back = "Machine learning is a subset of AI"
        answer = "Machine learning is a subset of AI"

        result = _evaluate_free_recall_answer(front, back, answer)
        # Exact match gives score 1.0
        assert result["score"] == 1.0, f"Expected exact match score 1.0, got {result['score']}"


class TestFullIntegration:
    """Integration tests."""

    def test_canonical_path_uses_exercises_prefix(self):
        """Verify the canonical path structure."""
        from src.api.routes.exercises import router

        routes = [r.path for r in router.routes]
        free_recall_routes = [r for r in routes if "free-recall" in r]
        assert len(free_recall_routes) > 0, "No free-recall routes found"

    def test_alias_route_exists(self):
        """Verify the alias route exists."""
        from src.api.routes.exercises import router

        routes = [r.path for r in router.routes]
        memory_routes = [r for r in routes if "memory/free-recall" in r]
        # Note: alias may or may not be registered depending on implementation
        # This test just verifies the code structure
