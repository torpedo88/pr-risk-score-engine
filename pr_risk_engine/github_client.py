"""GitHub API integration for fetching PR data and posting comments."""

from __future__ import annotations

import re
from dataclasses import dataclass

import requests


@dataclass(frozen=True)
class PRReference:
    """Parsed GitHub pull request reference."""

    owner: str
    repo: str
    number: int

    @classmethod
    def from_url(cls, url: str) -> PRReference:
        """Parse a PR URL like https://github.com/owner/repo/pull/123."""
        match = re.match(r"https?://github\.com/([^/]+)/([^/]+)/pull/(\d+)", url)
        if not match:
            raise ValueError(f"Invalid GitHub PR URL: {url}")
        return cls(owner=match.group(1), repo=match.group(2), number=int(match.group(3)))

    @property
    def api_base(self) -> str:
        return f"https://api.github.com/repos/{self.owner}/{self.repo}"


class GitHubClient:
    """Minimal GitHub API client for PR risk scoring."""

    def __init__(self, token: str) -> None:
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github.v3+json",
                "X-GitHub-Api-Version": "2022-11-28",
            }
        )

    def get_changed_files(self, pr: PRReference) -> list[str]:
        """Fetch the list of changed file paths for a pull request."""
        url = f"{pr.api_base}/pulls/{pr.number}/files"
        files: list[str] = []
        page = 1
        while True:
            resp = self.session.get(url, params={"per_page": 100, "page": page})
            resp.raise_for_status()
            data = resp.json()
            if not data:
                break
            files.extend(item["filename"] for item in data)
            page += 1
        return files

    def post_comment(self, pr: PRReference, body: str) -> str:
        """Post a comment on a pull request. Returns the comment URL."""
        url = f"{pr.api_base}/issues/{pr.number}/comments"
        resp = self.session.post(url, json={"body": body})
        resp.raise_for_status()
        return resp.json()["html_url"]

    def update_or_create_comment(self, pr: PRReference, body: str, marker: str) -> str:
        """Update an existing comment containing the marker, or create a new one."""
        comments_url = f"{pr.api_base}/issues/{pr.number}/comments"
        resp = self.session.get(comments_url, params={"per_page": 100})
        resp.raise_for_status()

        for comment in resp.json():
            if marker in comment.get("body", ""):
                update_url = f"{pr.api_base}/issues/comments/{comment['id']}"
                resp = self.session.patch(update_url, json={"body": body})
                resp.raise_for_status()
                return resp.json()["html_url"]

        return self.post_comment(pr, body)
