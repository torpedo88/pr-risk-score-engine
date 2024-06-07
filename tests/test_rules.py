"""Tests for the rule engine."""

import pytest

from pr_risk_engine.rules import Rule, RuleEngine, Thresholds


class TestRule:
    def test_matches_glob(self) -> None:
        rule = Rule(name="tf", patterns=["*.tf"], weight=5, category="infra", description="TF")
        assert rule.matches("main.tf")
        assert rule.matches("modules/vpc.tf")
        assert not rule.matches("main.py")

    def test_matches_directory_glob(self) -> None:
        rule = Rule(name="migrations", patterns=["migrations/**"], weight=5, category="data", description="DB")
        assert rule.matches("migrations/001_create.sql")
        assert not rule.matches("src/migrations.py")

    def test_matches_nested_glob(self) -> None:
        rule = Rule(name="auth", patterns=["**/auth/**"], weight=5, category="security", description="Auth")
        assert rule.matches("src/auth/login.py")
        assert rule.matches("app/api/auth/middleware.go")

    def test_invalid_weight_raises(self) -> None:
        with pytest.raises(ValueError):
            Rule(name="bad", patterns=["*"], weight=0, category="x", description="x")
        with pytest.raises(ValueError):
            Rule(name="bad", patterns=["*"], weight=11, category="x", description="x")


class TestThresholds:
    def test_label_boundaries(self) -> None:
        t = Thresholds(low=0, medium=20, high=50, critical=80)
        assert t.label_for(0) == "low"
        assert t.label_for(19) == "low"
        assert t.label_for(20) == "medium"
        assert t.label_for(49) == "medium"
        assert t.label_for(50) == "high"
        assert t.label_for(79) == "high"
        assert t.label_for(80) == "critical"
        assert t.label_for(100) == "critical"


class TestRuleEngine:
    def test_from_dict(self) -> None:
        data = {
            "version": "1.0",
            "rules": [
                {"name": "test", "patterns": ["*.py"], "weight": 3, "category": "app", "description": "Python"},
            ],
            "thresholds": {"low": 0, "medium": 25, "high": 50, "critical": 75},
        }
        engine = RuleEngine.from_dict(data)
        assert len(engine.config.rules) == 1
        assert engine.config.thresholds.medium == 25

    def test_evaluate_returns_matched_rules(self) -> None:
        data = {
            "rules": [
                {"name": "py", "patterns": ["*.py"], "weight": 3, "category": "app", "description": "Python"},
                {"name": "tf", "patterns": ["*.tf"], "weight": 9, "category": "infra", "description": "TF"},
            ],
        }
        engine = RuleEngine.from_dict(data)
        matched = engine.evaluate(["main.py", "README.md"])
        assert len(matched) == 1
        assert matched[0].name == "py"

    def test_validate_duplicate_names(self) -> None:
        data = {
            "rules": [
                {"name": "dup", "patterns": ["*.py"], "weight": 3, "category": "app", "description": "A"},
                {"name": "dup", "patterns": ["*.tf"], "weight": 5, "category": "infra", "description": "B"},
            ],
        }
        engine = RuleEngine.from_dict(data)
        errors = engine.validate()
        assert any("Duplicate" in e for e in errors)

    def test_validate_bad_thresholds(self) -> None:
        data = {
            "rules": [],
            "thresholds": {"low": 50, "medium": 20, "high": 10, "critical": 5},
        }
        engine = RuleEngine.from_dict(data)
        errors = engine.validate()
        assert any("ascending" in e for e in errors)
