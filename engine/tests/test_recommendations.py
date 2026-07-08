"""
Tests for the recommendation engine models (SVD, FM) and the A/B testing framework.
"""

import pytest
import pandas as pd
import numpy as np


class TestSVDEngine:

    def _make_interactions(self, n_users=20, n_items=30, n_interactions=200):
        """Generate a synthetic interactions DataFrame."""
        rng = np.random.default_rng(42)
        return pd.DataFrame({
            "user_id": rng.integers(1, n_users + 1, size=n_interactions),
            "product_id": rng.integers(1, n_items + 1, size=n_interactions),
            "rating": rng.uniform(1.0, 5.0, size=n_interactions).round(1),
        }).drop_duplicates(subset=["user_id", "product_id"])

    def test_svd_train_and_predict(self):
        from app.recommendations.svd_engine import SVDEngine

        engine = SVDEngine()
        df = self._make_interactions()

        assert not engine.is_trained
        result = engine.fit(df)
        assert result is True
        assert engine.is_trained

        # Should return recommendations for a known user
        candidates = list(range(1, 31))
        recs = engine.get_recommendations(user_id=1, candidate_product_ids=candidates, n=5)
        assert len(recs) > 0
        assert len(recs) <= 5
        # Each rec is (product_id, score)
        for pid, score in recs:
            assert isinstance(pid, (int, np.integer))
            assert isinstance(score, float)

    def test_svd_insufficient_data(self):
        from app.recommendations.svd_engine import SVDEngine

        engine = SVDEngine()
        df = pd.DataFrame({"user_id": [1], "product_id": [1], "rating": [3.0]})
        result = engine.fit(df)
        assert result is False

    def test_svd_cold_user(self):
        from app.recommendations.svd_engine import SVDEngine

        engine = SVDEngine()
        df = self._make_interactions()
        engine.fit(df)

        # User 9999 never appears in training data
        recs = engine.get_recommendations(user_id=9999, candidate_product_ids=[1, 2, 3], n=5)
        # SVD with Surprise will still predict (it returns global mean for unknown users)
        assert isinstance(recs, list)


class TestFMEngine:

    def _make_data(self, n_users=20, n_items=30, n_interactions=200):
        rng = np.random.default_rng(42)
        interactions = pd.DataFrame({
            "user_id": rng.integers(1, n_users + 1, size=n_interactions),
            "product_id": rng.integers(1, n_items + 1, size=n_interactions),
            "rating": rng.uniform(1.0, 5.0, size=n_interactions).round(1),
        }).drop_duplicates(subset=["user_id", "product_id"])

        features = []
        categories = ["electronics", "fashion", "books", "sports"]
        for pid in range(1, n_items + 1):
            features.append({"product_id": pid, "feature_name": f"cat:{rng.choice(categories)}"})
            features.append({"product_id": pid, "feature_name": f"price:{'budget' if pid % 2 == 0 else 'premium'}"})
        features_df = pd.DataFrame(features)

        return interactions, features_df

    def test_fm_train_and_predict(self):
        from app.recommendations.fm_engine import FMEngine

        engine = FMEngine()
        interactions, features = self._make_data()

        assert not engine.is_trained
        result = engine.fit(interactions, features)
        assert result is True
        assert engine.is_trained

        # Get recommendations for a user in the training set
        user_ids = interactions["user_id"].unique()
        candidates = list(range(1, 31))
        recs = engine.get_recommendations(user_id=int(user_ids[0]), candidate_product_ids=candidates, n=5)
        assert len(recs) > 0
        assert len(recs) <= 5

    def test_fm_cold_user_returns_empty(self):
        from app.recommendations.fm_engine import FMEngine

        engine = FMEngine()
        interactions, features = self._make_data()
        engine.fit(interactions, features)

        recs = engine.get_recommendations(user_id=99999, candidate_product_ids=[1, 2, 3], n=5)
        assert recs == []


class TestABAssignment:

    def test_deterministic_assignment(self):
        from app.ab_testing.assigner import _deterministic_variant

        # Same inputs should always produce the same output
        v1 = _deterministic_variant(user_id=42, experiment_id=1, traffic_split=0.5)
        v2 = _deterministic_variant(user_id=42, experiment_id=1, traffic_split=0.5)
        assert v1 == v2
        assert v1 in ("A", "B")

    def test_split_distribution(self):
        from app.ab_testing.assigner import _deterministic_variant

        # With 50/50 split, distribution should be roughly even over many users
        counts = {"A": 0, "B": 0}
        for uid in range(1, 1001):
            v = _deterministic_variant(uid, experiment_id=1, traffic_split=0.5)
            counts[v] += 1

        # Allow 10% deviation from perfect 50/50
        assert 400 <= counts["A"] <= 600
        assert 400 <= counts["B"] <= 600


class TestABAnalyzer:

    def test_welch_t_test(self):
        from app.ab_testing.analyzer import welch_t_test

        rng = np.random.default_rng(42)
        group_a = rng.normal(loc=10.0, scale=2.0, size=100).tolist()
        group_b = rng.normal(loc=12.0, scale=2.0, size=100).tolist()

        result = welch_t_test(group_a, group_b)
        assert result is not None
        assert "p_value" in result
        assert "t_statistic" in result
        assert result["significant"] is True  # means are clearly different

    def test_chi_squared_test(self):
        from app.ab_testing.analyzer import chi_squared_test

        # Variant A: 30 clicks out of 100, Variant B: 50 clicks out of 100
        result = chi_squared_test(successes_a=30, total_a=100, successes_b=50, total_b=100)
        assert result is not None
        assert result["significant"] is True
        assert result["rate_a"] == 0.3
        assert result["rate_b"] == 0.5

    def test_chi_squared_no_difference(self):
        from app.ab_testing.analyzer import chi_squared_test

        result = chi_squared_test(successes_a=50, total_a=100, successes_b=51, total_b=100)
        assert result is not None
        assert result["significant"] is False
