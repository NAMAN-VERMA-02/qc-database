"""Fetch GitHub PR numbers and labels for the weekly release planner."""

import json
import subprocess
from urllib.parse import urlencode


def fetch_merged_prs(repository: str, branch: str, pr_nums: int = 100) -> dict[str, list[dict]]:
    """Fetch recent merged PRs and their labels in bulk, indexed by merge commit SHA.

    Parameters:
    -----------
    repository : str
        The GitHub repository name.
    branch : str
        The branch to search for merged PRs.
    pr_nums : int, optional
        The number of PRs to fetch. Defaults to 100.

    Returns:
    --------
    dict[str, list[dict]]
        A dictionary mapping each merge commit SHA to a list of its associated PRs and their labels.
    """
    prs_by_sha = {}
    # Calculate the number of pages needed based on the requested number of PRs.
    pages = (pr_nums + 99) // 100
    for page_number in range(1, pages + 1):
        query = urlencode(
            {
                "base": branch,
                "state": "closed",
                "sort": "updated",
                "direction": "desc",
                "per_page": 100,
                "page": page_number,
            }
        )
        response = subprocess.check_output(["gh", "api", f"repos/{repository}/pulls?{query}"])
        page = json.loads(response)
        for pr in page:
            if pr["merged_at"]:
                sha = pr["merge_commit_sha"]
                if sha not in prs_by_sha:
                    prs_by_sha[sha] = []

                prs_by_sha[sha].append({"number": pr["number"], "labels": pr["labels"]})
        if len(page) < 100:
            break
    return prs_by_sha
