# PR Risk Score Engine

A CLI tool that automatically assesses the risk level of a pull request based on the files it changes. Configurable rules map file patterns to risk weights, producing a normalized 0-100 score with actionable recommendations.

## Why I Built This

Too many production incidents trace back to the same root cause: a high-risk pull request that was merged without adequate review. A Terraform change that deleted a security group. A database migration deployed on a Friday afternoon. A Helm values-prod.yaml edit that nobody on the platform team ever saw.

Code review tooling tells you *what* changed but not *how dangerous* the change is. This engine fills that gap. It gives teams an objective, configurable risk signal they can wire into their merge workflows, deploy pipelines, and on-call escalation logic.

## Problem Statement

Teams need a way to:
- Automatically flag high-risk PRs before they are merged
- Enforce review requirements based on what changed, not just who changed it
- Get a consistent, auditable risk assessment across all repositories
- Integrate risk awareness into CI/CD without manual checklists

## Architecture

```
┌──────────────┐     ┌────────────┐     ┌─────────────┐
│  CLI / CI    │────>│ RuleEngine │────>│ RiskScorer  │
│  (click)     │     │ (YAML)     │     │ (normalize) │
└──────────────┘     └────────────┘     └──────┬──────┘
       │                                        │
       │  ┌──────────────┐              ┌───────▼──────┐
       └─>│ GitHubClient │              │  RiskReport  │
          │ (API)        │              │  (dataclass) │
          └──────────────┘              └───────┬──────┘
                                                │
                                        ┌───────▼──────┐
                                        │  Formatters  │
                                        │ JSON/MD/Text │
                                        └──────────────┘
```

**Scoring formula:** Each rule that matches at least one changed file contributes its weight. The raw sum is normalized against the maximum possible score (sum of all rule weights), yielding a 0-100 scale. Thresholds in the config map the score to a label: low, medium, high, or critical.

## Installation

```bash
pip install -e ".[dev]"
```

## Usage

### Score a PR from a file list

```bash
pr-risk score --changed-files "main.tf,migrations/001.sql,README.md"
```

Output:
```
🟠 Risk: HIGH (56/100) | Files: 3 | Matched: terraform-changes, database-migrations, docs-only
```

### Score from a file containing paths

```bash
git diff --name-only origin/main > changed.txt
pr-risk score --changed-files changed.txt --output-format json
```

### Score directly from a GitHub PR

```bash
export GITHUB_TOKEN=ghp_...
pr-risk score --pr-url https://github.com/org/repo/pull/42 --output-format markdown
```

### Post a comment on a PR

```bash
pr-risk comment --pr-url https://github.com/org/repo/pull/42 --token $GITHUB_TOKEN
```

### Validate your config

```bash
pr-risk validate --config rules.yaml
# Config is valid. 7 rules loaded.
```

### JSON output

```json
{
  "score": 56,
  "label": "high",
  "total_files": 3,
  "matched_rules": [
    {
      "name": "terraform-changes",
      "category": "infrastructure",
      "weight": 9,
      "description": "Terraform changes affect cloud infrastructure",
      "matched_files": ["main.tf"]
    }
  ],
  "recommendations": [
    "Request review from platform/infra team before merging."
  ]
}
```

## Configuration

The engine is driven by `rules.yaml`. Each rule defines:

| Field | Description |
|-------|-------------|
| `name` | Unique identifier for the rule |
| `patterns` | List of glob patterns to match against changed file paths |
| `weight` | Risk weight from 1 (trivial) to 10 (critical) |
| `category` | Grouping for recommendations (infrastructure, data, security, ci, application, documentation) |
| `description` | Human-readable explanation shown in reports |

Thresholds control the label boundaries:

```yaml
thresholds:
  low: 0
  medium: 20
  high: 50
  critical: 80
```

## Design Tradeoffs

**Rule-based over ML-based.** A rules engine is transparent, auditable, and easy to customize per-team. ML models could catch subtler risk patterns but are opaque and require training data most teams don't have. Rules win for this use case.

**Normalized scoring over raw sums.** Raw weight sums depend on how many rules exist in the config. Normalizing to 0-100 makes thresholds portable across configs with different numbers of rules.

**Match-once per rule.** A rule contributes its weight once regardless of how many files match it. This prevents a PR that touches 50 `.tf` files from scoring higher than one that touches 1 `.tf` file and 1 migration -- the latter is arguably riskier because it spans more categories.

**Exit codes for CI integration.** The `score` command exits 0 for low/medium, 1 for high, and 2 for critical. This lets CI pipelines gate merges without parsing output.

**Comment upsert over append.** The `comment` command updates an existing bot comment rather than posting a new one on every push. This keeps PR threads clean.

## Real-World Use Cases

### Deploy freeze enforcement
Wire the score into your deploy pipeline. If the score exceeds your threshold, block the deploy and notify the release manager:
```bash
pr-risk score --changed-files changed.txt || { echo "Deploy blocked: high-risk PR"; exit 1; }
```

### Auto-adding reviewers
Use the matched rule categories to automatically request reviews from the right teams:
```bash
output=$(pr-risk score --changed-files changed.txt --output-format json)
if echo "$output" | jq -e '.matched_rules[] | select(.category == "infrastructure")' > /dev/null; then
  gh pr edit $PR_NUMBER --add-reviewer platform-team
fi
```

### Blocking merges on critical PRs
Add the GitHub Action (see `.github/workflows/pr-risk.yml`) to require the risk check to pass before merging. Critical PRs will fail the check and require explicit override.

### On-call awareness
Post the risk score to Slack when a PR is merged, so the on-call engineer knows what just shipped:
```bash
score=$(pr-risk score --changed-files changed.txt --output-format summary)
curl -X POST "$SLACK_WEBHOOK" -d "{\"text\": \"PR #$PR merged: $score\"}"
```

## Development

```bash
make dev        # Install in editable mode with dev deps
make test       # Run tests
make coverage   # Run tests with coverage
make lint       # Lint with ruff
make type-check # Type check with mypy
```

## License

MIT
