"""
GitHub REST client (Phase 5).

Plain `requests` calls — no GitHub SDK. Every call is read-only
except none: this module only READS GitHub (validate a repo, fetch
its recent events, fetch one issue/PR for linking). It never writes
to GitHub, so a DevSync bug can never create or close anything
there. The token (if any) is sent in the Authorization header,
never in a URL or a log.
"""
import requests

API_BASE = "https://api.github.com"
TIMEOUT = 10


class GitHubError(Exception):
    """GitHub said no (bad token, missing repo, rate limit, offline)."""


def _headers(token):
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def get_repo(full_name, token=""):
    """Validate a repo exists and return its public fields.

    Raises GitHubError with a plain message the API can return.
    """
    try:
        response = requests.get(
            f"{API_BASE}/repos/{full_name}", headers=_headers(token), timeout=TIMEOUT
        )
    except requests.RequestException as exc:
        raise GitHubError(f"Could not reach GitHub: {exc}") from exc
    if response.status_code == 404:
        raise GitHubError(f"Repository '{full_name}' was not found on GitHub.")
    if response.status_code == 401:
        raise GitHubError("GitHub rejected the token (unauthorised).")
    if response.status_code == 403:
        raise GitHubError("GitHub refused the request (rate limit or forbidden).")
    if response.status_code != 200:
        raise GitHubError(f"GitHub returned HTTP {response.status_code}.")
    data = response.json()
    return {
        "full_name": data["full_name"],
        "html_url": data["html_url"],
        "default_branch": data.get("default_branch", "main"),
    }


def get_issue_or_pr(full_name, number, token=""):
    """Fetch one issue or PR (the issues endpoint covers both)."""
    try:
        response = requests.get(
            f"{API_BASE}/repos/{full_name}/issues/{number}",
            headers=_headers(token),
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise GitHubError(f"Could not reach GitHub: {exc}") from exc
    if response.status_code == 404:
        raise GitHubError(f"Issue/PR #{number} was not found in {full_name}.")
    if response.status_code != 200:
        raise GitHubError(f"GitHub returned HTTP {response.status_code}.")
    data = response.json()
    state = data.get("state", "open")
    if "pull_request" in data:
        kind = "pr"
        if state == "closed" and data.get("pull_request", {}).get("merged_at"):
            state = "merged"
    else:
        kind = "issue"
    return {
        "kind": kind,
        "number": data["number"],
        "title": data.get("title", ""),
        "state": state,
        "url": data.get("html_url", ""),
    }


def list_events(full_name, token=""):
    """Recent public events for a repo (newest first, up to 20)."""
    try:
        response = requests.get(
            f"{API_BASE}/repos/{full_name}/events?per_page=20",
            headers=_headers(token),
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise GitHubError(f"Could not reach GitHub: {exc}") from exc
    if response.status_code != 200:
        raise GitHubError(f"GitHub returned HTTP {response.status_code}.")
    return response.json()
