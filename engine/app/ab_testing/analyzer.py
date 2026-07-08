"""
Statistical analysis engine for A/B test experiments.

Provides:
- Welch's t-test for continuous metrics (revenue per user, average rating of recommended items)
- Chi-squared test for proportional metrics (click-through rate, conversion rate)
- Minimum sample size enforcement before declaring significance
"""

import logging
from typing import Optional

import numpy as np
from scipy import stats
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.tables import ABExperiment, ABAssignment, ABMetric, Event
from app.config import settings

logger = logging.getLogger(__name__)


def welch_t_test(group_a: list[float], group_b: list[float]) -> Optional[dict]:
    """
    Welch's t-test for comparing means of two independent groups
    with potentially unequal variances.
    """
    if len(group_a) < 2 or len(group_b) < 2:
        return None

    t_stat, p_value = stats.ttest_ind(group_a, group_b, equal_var=False)

    mean_a = float(np.mean(group_a))
    mean_b = float(np.mean(group_b))
    std_a = float(np.std(group_a, ddof=1))
    std_b = float(np.std(group_b, ddof=1))

    # Cohen's d effect size
    pooled_std = np.sqrt((std_a ** 2 + std_b ** 2) / 2)
    cohens_d = (mean_b - mean_a) / pooled_std if pooled_std > 0 else 0.0

    # 95% confidence interval for the difference in means
    se_diff = np.sqrt(std_a ** 2 / len(group_a) + std_b ** 2 / len(group_b))
    ci_lower = (mean_b - mean_a) - 1.96 * se_diff
    ci_upper = (mean_b - mean_a) + 1.96 * se_diff

    return {
        "test": "welch_t_test",
        "t_statistic": float(t_stat),
        "p_value": float(p_value),
        "significant": p_value < settings.SIGNIFICANCE_LEVEL,
        "mean_a": mean_a,
        "mean_b": mean_b,
        "std_a": std_a,
        "std_b": std_b,
        "effect_size_cohens_d": float(cohens_d),
        "confidence_interval_95": {"lower": float(ci_lower), "upper": float(ci_upper)},
        "sample_size_a": len(group_a),
        "sample_size_b": len(group_b),
    }


def chi_squared_test(successes_a: int, total_a: int, successes_b: int, total_b: int) -> Optional[dict]:
    """
    Chi-squared test for comparing proportions (e.g., CTR, conversion rate).
    """
    if total_a < 1 or total_b < 1:
        return None

    contingency = np.array([
        [successes_a, total_a - successes_a],
        [successes_b, total_b - successes_b],
    ])

    # Avoid degenerate tables
    if np.any(contingency < 0):
        return None

    chi2, p_value, dof, expected = stats.chi2_contingency(contingency, correction=True)

    rate_a = successes_a / total_a if total_a > 0 else 0.0
    rate_b = successes_b / total_b if total_b > 0 else 0.0
    relative_lift = (rate_b - rate_a) / rate_a if rate_a > 0 else 0.0

    return {
        "test": "chi_squared",
        "chi2_statistic": float(chi2),
        "p_value": float(p_value),
        "significant": p_value < settings.SIGNIFICANCE_LEVEL,
        "degrees_of_freedom": int(dof),
        "rate_a": float(rate_a),
        "rate_b": float(rate_b),
        "relative_lift_percent": round(relative_lift * 100, 2),
        "sample_size_a": total_a,
        "sample_size_b": total_b,
    }


def analyze_experiment(db: Session, experiment_id: int) -> dict:
    """
    Run full statistical analysis on an experiment by computing CTR and
    conversion metrics from event data, then applying significance tests.
    """
    experiment = db.query(ABExperiment).filter(ABExperiment.id == experiment_id).first()
    if experiment is None:
        return {"error": "Experiment not found"}

    # Get assignments per variant
    assignments_a = (
        db.query(ABAssignment.user_id)
        .filter(ABAssignment.experiment_id == experiment_id, ABAssignment.variant == "A")
        .all()
    )
    assignments_b = (
        db.query(ABAssignment.user_id)
        .filter(ABAssignment.experiment_id == experiment_id, ABAssignment.variant == "B")
        .all()
    )

    users_a = {row[0] for row in assignments_a}
    users_b = {row[0] for row in assignments_b}

    n_a = len(users_a)
    n_b = len(users_b)
    sufficient = n_a >= settings.MIN_SAMPLE_SIZE and n_b >= settings.MIN_SAMPLE_SIZE

    # ---- Click-Through Rate ----
    # CTR = users who clicked / users who received recommendations
    # Guard: skip SQL IN query when the user set is empty (avoids empty IN clause)
    clicks_a = 0
    clicks_b = 0
    if users_a:
        clicks_a = db.query(func.count(func.distinct(Event.user_id))).filter(
            Event.user_id.in_(users_a),
            Event.event_type == "click",
            Event.ab_experiment_id == experiment_id,
        ).scalar() or 0
    if users_b:
        clicks_b = db.query(func.count(func.distinct(Event.user_id))).filter(
            Event.user_id.in_(users_b),
            Event.event_type == "click",
            Event.ab_experiment_id == experiment_id,
        ).scalar() or 0

    ctr_test = chi_squared_test(clicks_a, n_a, clicks_b, n_b) if n_a and n_b else None

    # ---- Conversion Rate (purchase) ----
    purchases_a = 0
    purchases_b = 0
    if users_a:
        purchases_a = db.query(func.count(func.distinct(Event.user_id))).filter(
            Event.user_id.in_(users_a),
            Event.event_type == "purchase",
            Event.ab_experiment_id == experiment_id,
        ).scalar() or 0
    if users_b:
        purchases_b = db.query(func.count(func.distinct(Event.user_id))).filter(
            Event.user_id.in_(users_b),
            Event.event_type == "purchase",
            Event.ab_experiment_id == experiment_id,
        ).scalar() or 0

    conversion_test = chi_squared_test(purchases_a, n_a, purchases_b, n_b) if n_a and n_b else None

    # ---- Revenue per User (from recorded metrics or events) ----
    revenue_a = (
        db.query(ABMetric.metric_value)
        .filter(ABMetric.experiment_id == experiment_id, ABMetric.variant == "A", ABMetric.metric_name == "revenue")
        .all()
    )
    revenue_b = (
        db.query(ABMetric.metric_value)
        .filter(ABMetric.experiment_id == experiment_id, ABMetric.variant == "B", ABMetric.metric_name == "revenue")
        .all()
    )
    rev_a_vals = [r[0] for r in revenue_a]
    rev_b_vals = [r[0] for r in revenue_b]
    revenue_test = welch_t_test(rev_a_vals, rev_b_vals) if rev_a_vals and rev_b_vals else None

    # Determine recommendation
    recommendation = _determine_recommendation(ctr_test, conversion_test, revenue_test, sufficient)

    return {
        "experiment_id": experiment_id,
        "experiment_name": experiment.name,
        "status": experiment.status,
        "metrics": {
            "ctr": {"variant_a": clicks_a / n_a if n_a else 0,
                    "variant_b": clicks_b / n_b if n_b else 0},
            "conversion": {"variant_a": purchases_a / n_a if n_a else 0,
                          "variant_b": purchases_b / n_b if n_b else 0},
        },
        "sample_sizes": {"variant_a": n_a, "variant_b": n_b},
        "statistical_tests": {
            "ctr_chi_squared": ctr_test,
            "conversion_chi_squared": conversion_test,
            "revenue_t_test": revenue_test,
        },
        "recommendation": recommendation,
        "sufficient_data": sufficient,
    }


def _determine_recommendation(ctr_test, conversion_test, revenue_test, sufficient) -> str:
    if not sufficient:
        return "Insufficient sample size. Continue running the experiment."

    # Check conversion first (strongest signal), then CTR, then revenue
    for test_result, metric_name in [
        (conversion_test, "conversion rate"),
        (ctr_test, "click-through rate"),
        (revenue_test, "revenue per user"),
    ]:
        if test_result and test_result.get("significant"):
            if metric_name == "revenue per user":
                if test_result["mean_b"] > test_result["mean_a"]:
                    return f"Variant B is significantly better on {metric_name} (p={test_result['p_value']:.4f})"
                else:
                    return f"Variant A is significantly better on {metric_name} (p={test_result['p_value']:.4f})"
            else:
                if test_result["rate_b"] > test_result["rate_a"]:
                    return f"Variant B is significantly better on {metric_name} (p={test_result['p_value']:.4f})"
                else:
                    return f"Variant A is significantly better on {metric_name} (p={test_result['p_value']:.4f})"

    return "No statistically significant difference detected between variants."
