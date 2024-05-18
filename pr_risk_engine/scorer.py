"""Core scoring engine that computes risk scores from changed files."""

from __future__ import annotations

from dataclasses import dataclass, field

from pr_risk_engine.rules import Rule, RuleEngine, Thresholds


@dataclass(frozen=True)
class MatchedRule:
    """A rule that matched, along with the files that triggered it."""

    rule: Rule
    matched_files: list[str]


@dataclass(frozen=True)
class RiskReport:
    """The full risk assessment report for a pull request."""

    score: int
    label: str
    matched_rules: list[MatchedRule]
    recommendations: list[str]
    total_files: int

    @property
    def is_critical(self) -> bool:
        return self.label == "critical"

    @property
    def is_high_or_above(self) -> bool:
        return self.label in ("high", "critical")


# Mapping of categories to recommended actions.
_CATEGORY_RECOMMENDATIONS: dict[str, str] = {
    "infrastructure": "Request review from platform/infra team before merging.",
    "data": "Ensure migration has a rollback plan and has been tested against a staging DB.",
    "security": "Mandatory security review required. Check for secrets and access control changes.",
    "ci": "Verify CI changes in a feature branch build before merging to main.",
}


class RiskScorer:
    """Computes an aggregate risk score for a set of changed files."""

    MAX_RAW_SCORE = 100

    def __init__(self, engine: RuleEngine) -> None:
        self.engine = engine

    @classmethod
    def from_yaml(cls, path: str) -> RiskScorer:
        """Create a RiskScorer from a YAML config file."""
        return cls(RuleEngine.from_yaml(path))

    def score(self, changed_files: list[str]) -> RiskReport:
        """Compute the risk report for a list of changed file paths."""
        if not changed_files:
            return RiskReport(
                score=0,
                label="low",
                matched_rules=[],
                recommendations=[],
                total_files=0,
            )

        matched_rules: list[MatchedRule] = []
        raw_score = 0

        for rule in self.engine.config.rules:
            files_hit = [f for f in changed_files if rule.matches(f)]
            if files_hit:
                matched_rules.append(MatchedRule(rule=rule, matched_files=files_hit))
                raw_score += rule.weight

        # Normalize: max possible is sum of all rule weights.
        max_possible = sum(r.weight for r in self.engine.config.rules)
        if max_possible == 0:
            normalized = 0
        else:
            normalized = min(int((raw_score / max_possible) * 100), 100)

        thresholds = self.engine.config.thresholds
        label = thresholds.label_for(normalized)

        recommendations = self._build_recommendations(matched_rules)

        return RiskReport(
            score=normalized,
            label=label,
            matched_rules=matched_rules,
            recommendations=recommendations,
            total_files=len(changed_files),
        )

    def _build_recommendations(self, matched: list[MatchedRule]) -> list[str]:
        """Generate recommendations based on matched rule categories."""
        seen_categories: set[str] = set()
        recs: list[str] = []
        for m in matched:
            cat = m.rule.category
            if cat in _CATEGORY_RECOMMENDATIONS and cat not in seen_categories:
                recs.append(_CATEGORY_RECOMMENDATIONS[cat])
                seen_categories.add(cat)
        return recs
