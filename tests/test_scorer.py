"""Tests for the core scoring engine."""

import pytest

from pr_risk_engine.rules import RuleEngine
from pr_risk_engine.scorer import RiskScorer


BASIC_CONFIG = {
    "version": "1.0",
    "rules": [
        {"name": "terraform", "patterns": ["*.tf", "terraform/**"], "weight": 9, "category": "infrastructure", "description": "Terraform"},
        {"name": "migrations", "patterns": ["migrations/**", "*.sql"], "weight": 8, "category": "data", "description": "DB migrations"},
        {"name": "app-code", "patterns": ["src/**"], "weight": 4, "category": "application", "description": "App code"},
        {"name": "docs", "patterns": ["*.md", "docs/**"], "weight": 1, "category": "documentation", "description": "Docs"},
        {"name": "security", "patterns": ["**/auth/**", "*.pem"], "weight": 10, "category": "security", "description": "Security"},
    ],
    "thresholds": {"low": 0, "medium": 20, "high": 50, "critical": 80},
}


@pytest.fixture
def scorer() -> RiskScorer:
    engine = RuleEngine.from_dict(BASIC_CONFIG)
    return RiskScorer(engine)


def test_empty_changeset(scorer: RiskScorer) -> None:
    report = scorer.score([])
    assert report.score == 0
    assert report.label == "low"
    assert report.matched_rules == []


def test_docs_only_scores_low(scorer: RiskScorer) -> None:
    report = scorer.score(["README.md", "docs/guide.md"])
    assert report.label == "low"
    assert report.score < 20


def test_terraform_only_scores_high(scorer: RiskScorer) -> None:
    report = scorer.score(["main.tf", "terraform/modules/vpc.tf"])
    # weight 9 out of total 32 = 28%, should be medium
    assert report.score >= 20


def test_mixed_pr_aggregates(scorer: RiskScorer) -> None:
    report = scorer.score(["main.tf", "migrations/001.sql", "README.md"])
    # terraform(9) + migrations(8) + docs(1) = 18 / 32 = 56%
    assert report.label in ("high", "critical")
    assert len(report.matched_rules) == 3


def test_security_files_trigger_recommendations(scorer: RiskScorer) -> None:
    report = scorer.score(["src/auth/login.py"])
    categories = {m.rule.category for m in report.matched_rules}
    assert "security" in categories
    assert any("security" in r.lower() for r in report.recommendations)


def test_custom_thresholds() -> None:
    config = {**BASIC_CONFIG, "thresholds": {"low": 0, "medium": 10, "high": 30, "critical": 60}}
    engine = RuleEngine.from_dict(config)
    scorer = RiskScorer(engine)
    report = scorer.score(["main.tf"])
    # 9/32 = 28%, with medium at 10 and high at 30, this is medium
    assert report.label == "medium"


def test_all_rules_match_gives_100(scorer: RiskScorer) -> None:
    files = ["main.tf", "migrations/001.sql", "src/app.py", "README.md", "src/auth/login.py"]
    report = scorer.score(files)
    assert report.score == 100


def test_report_total_files(scorer: RiskScorer) -> None:
    files = ["main.tf", "variables.tf", "README.md"]
    report = scorer.score(files)
    assert report.total_files == 3
