"""Rule definitions and rule engine for PR risk scoring."""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

import yaml


@dataclass(frozen=True)
class Rule:
    """A single risk scoring rule."""

    name: str
    patterns: list[str]
    weight: int
    category: str
    description: str

    def __post_init__(self) -> None:
        if not 1 <= self.weight <= 10:
            raise ValueError(f"Rule weight must be 1-10, got {self.weight}")

    def matches(self, filepath: str) -> bool:
        """Check if a file path matches any of this rule's glob patterns."""
        normalized = PurePosixPath(filepath).as_posix()
        for pattern in self.patterns:
            if fnmatch.fnmatch(normalized, pattern):
                return True
            # Also check the basename for simple patterns without /
            if "/" not in pattern and fnmatch.fnmatch(PurePosixPath(filepath).name, pattern):
                return True
        return False


@dataclass
class Thresholds:
    """Score thresholds for risk labels."""

    low: int = 0
    medium: int = 20
    high: int = 50
    critical: int = 80

    def label_for(self, score: int) -> str:
        """Return the risk label for a given score."""
        if score >= self.critical:
            return "critical"
        if score >= self.high:
            return "high"
        if score >= self.medium:
            return "medium"
        return "low"


@dataclass
class RuleConfig:
    """Full rule configuration loaded from YAML."""

    version: str
    rules: list[Rule]
    thresholds: Thresholds


class RuleEngine:
    """Loads rules from YAML config and evaluates file lists against them."""

    def __init__(self, config: RuleConfig) -> None:
        self.config = config

    @classmethod
    def from_yaml(cls, path: str) -> RuleEngine:
        """Load a RuleEngine from a YAML config file."""
        with open(path, "r") as f:
            data = yaml.safe_load(f)
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RuleEngine:
        """Load a RuleEngine from a parsed dict."""
        rules = [
            Rule(
                name=r["name"],
                patterns=r["patterns"],
                weight=r["weight"],
                category=r["category"],
                description=r["description"],
            )
            for r in data.get("rules", [])
        ]
        thresholds_data = data.get("thresholds", {})
        thresholds = Thresholds(
            low=thresholds_data.get("low", 0),
            medium=thresholds_data.get("medium", 20),
            high=thresholds_data.get("high", 50),
            critical=thresholds_data.get("critical", 80),
        )
        config = RuleConfig(
            version=data.get("version", "1.0"),
            rules=rules,
            thresholds=thresholds,
        )
        return cls(config)

    def evaluate(self, filepaths: list[str]) -> list[Rule]:
        """Return all rules that match at least one file in the changeset."""
        matched: list[Rule] = []
        for rule in self.config.rules:
            for fp in filepaths:
                if rule.matches(fp):
                    matched.append(rule)
                    break
        return matched

    def validate(self) -> list[str]:
        """Validate the loaded config. Returns a list of error strings (empty if valid)."""
        errors: list[str] = []
        names = set()
        for rule in self.config.rules:
            if rule.name in names:
                errors.append(f"Duplicate rule name: {rule.name}")
            names.add(rule.name)
            if not rule.patterns:
                errors.append(f"Rule '{rule.name}' has no patterns")
        t = self.config.thresholds
        if not (t.low <= t.medium <= t.high <= t.critical):
            errors.append("Thresholds must be in ascending order: low <= medium <= high <= critical")
        return errors
