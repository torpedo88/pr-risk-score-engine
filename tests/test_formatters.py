"""Tests for output formatters."""

import json

from pr_risk_engine.rules import Rule
from pr_risk_engine.scorer import MatchedRule, RiskReport
from pr_risk_engine.formatters import JSONFormatter, MarkdownFormatter, SummaryFormatter, get_formatter


def _sample_report() -> RiskReport:
    rule = Rule(name="terraform", patterns=["*.tf"], weight=9, category="infrastructure", description="Terraform changes")
    return RiskReport(
        score=56,
        label="high",
        matched_rules=[MatchedRule(rule=rule, matched_files=["main.tf", "variables.tf"])],
        recommendations=["Request review from platform/infra team before merging."],
        total_files=3,
    )


class TestJSONFormatter:
    def test_valid_json(self) -> None:
        output = JSONFormatter().format(_sample_report())
        data = json.loads(output)
        assert data["score"] == 56
        assert data["label"] == "high"
        assert len(data["matched_rules"]) == 1

    def test_empty_report(self) -> None:
        report = RiskReport(score=0, label="low", matched_rules=[], recommendations=[], total_files=0)
        data = json.loads(JSONFormatter().format(report))
        assert data["score"] == 0


class TestMarkdownFormatter:
    def test_contains_badge(self) -> None:
        output = MarkdownFormatter().format(_sample_report())
        assert "risk-high" in output

    def test_contains_table(self) -> None:
        output = MarkdownFormatter().format(_sample_report())
        assert "| terraform |" in output

    def test_contains_recommendations(self) -> None:
        output = MarkdownFormatter().format(_sample_report())
        assert "Recommendations" in output


class TestSummaryFormatter:
    def test_one_line(self) -> None:
        output = SummaryFormatter().format(_sample_report())
        assert "HIGH" in output
        assert "56/100" in output
        assert "terraform" in output


class TestGetFormatter:
    def test_known_formats(self) -> None:
        for name in ("json", "markdown", "summary"):
            assert get_formatter(name) is not None

    def test_unknown_raises(self) -> None:
        try:
            get_formatter("xml")
            assert False, "Should have raised"
        except ValueError:
            pass
