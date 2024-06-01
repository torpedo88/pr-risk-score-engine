"""CLI interface for the PR Risk Score Engine."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import click

from pr_risk_engine.formatters import get_formatter, MarkdownFormatter
from pr_risk_engine.github_client import GitHubClient, PRReference
from pr_risk_engine.rules import RuleEngine
from pr_risk_engine.scorer import RiskScorer


DEFAULT_CONFIG = str(Path(__file__).resolve().parent.parent / "rules.yaml")

COMMENT_MARKER = "<!-- pr-risk-score-engine -->"


def _resolve_config(config: str | None) -> str:
    if config:
        return config
    if os.path.exists("rules.yaml"):
        return "rules.yaml"
    return DEFAULT_CONFIG


def _parse_changed_files(value: str) -> list[str]:
    """Parse changed files from a comma-separated string or a file path (one per line)."""
    path = Path(value)
    if path.is_file():
        return [line.strip() for line in path.read_text().splitlines() if line.strip()]
    return [f.strip() for f in value.split(",") if f.strip()]


@click.group()
@click.version_option(package_name="pr-risk-score-engine")
def cli() -> None:
    """PR Risk Score Engine - Assess risk level of pull requests."""


@cli.command()
@click.option("--config", default=None, help="Path to rules YAML config.")
@click.option("--changed-files", required=False, help="Comma-separated file list or path to a file with one path per line.")
@click.option("--pr-url", required=False, help="GitHub PR URL to fetch changed files from.")
@click.option("--token", envvar="GITHUB_TOKEN", required=False, help="GitHub token (or set GITHUB_TOKEN).")
@click.option("--output-format", type=click.Choice(["json", "markdown", "summary"]), default="summary", help="Output format.")
def score(
    config: str | None,
    changed_files: str | None,
    pr_url: str | None,
    token: str | None,
    output_format: str,
) -> None:
    """Score the risk of a pull request based on changed files."""
    config_path = _resolve_config(config)
    engine = RuleEngine.from_yaml(config_path)
    scorer = RiskScorer(engine)

    if changed_files:
        files = _parse_changed_files(changed_files)
    elif pr_url:
        if not token:
            click.echo("Error: --token or GITHUB_TOKEN required when using --pr-url", err=True)
            sys.exit(1)
        client = GitHubClient(token)
        pr = PRReference.from_url(pr_url)
        files = client.get_changed_files(pr)
    else:
        click.echo("Error: provide --changed-files or --pr-url", err=True)
        sys.exit(1)

    report = scorer.score(files)
    formatter = get_formatter(output_format)
    click.echo(formatter.format(report))

    if report.is_critical:
        sys.exit(2)
    if report.is_high_or_above:
        sys.exit(1)


@cli.command()
@click.option("--pr-url", required=True, help="GitHub PR URL.")
@click.option("--token", envvar="GITHUB_TOKEN", required=True, help="GitHub token.")
@click.option("--config", default=None, help="Path to rules YAML config.")
def comment(pr_url: str, token: str, config: str | None) -> None:
    """Post a risk score comment on a GitHub pull request."""
    config_path = _resolve_config(config)
    engine = RuleEngine.from_yaml(config_path)
    scorer = RiskScorer(engine)
    client = GitHubClient(token)

    pr = PRReference.from_url(pr_url)
    files = client.get_changed_files(pr)
    report = scorer.score(files)

    formatter = MarkdownFormatter()
    body = f"{COMMENT_MARKER}\n{formatter.format(report)}"

    url = client.update_or_create_comment(pr, body, COMMENT_MARKER)
    click.echo(f"Comment posted: {url}")


@cli.command()
@click.option("--config", required=True, help="Path to rules YAML config to validate.")
def validate(config: str) -> None:
    """Validate a rules YAML config file."""
    try:
        engine = RuleEngine.from_yaml(config)
    except Exception as e:
        click.echo(f"Failed to parse config: {e}", err=True)
        sys.exit(1)

    errors = engine.validate()
    if errors:
        click.echo("Validation errors:", err=True)
        for err in errors:
            click.echo(f"  - {err}", err=True)
        sys.exit(1)
    else:
        click.echo(f"Config is valid. {len(engine.config.rules)} rules loaded.")


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
