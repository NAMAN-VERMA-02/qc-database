"""Choose a stable release version for the checked-out commit of the default branch."""

import re
import subprocess

NUMBER = r"(?:0|[1-9][0-9]*)"
STABLE_VERSION = re.compile(rf"{NUMBER}\.{NUMBER}\.{NUMBER}")


def get_highest_release_tag(ref: str | None = None) -> str:
    """Return the highest vX.Y.Z tag in the history of the given branch or commit.

    The search includes the commit itself and all its ancestors, even those from
    before the branch was created. If ref is omitted, search all repository tags.
    Return an empty string if no tag matches.

    Parameters
    ----------
    ref : str | None
        A branch or commit to search, or None to search all tags in the repository.
        Defaults to None.

    Returns
    -------
    str
        The highest vX.Y.Z tag, or an empty string if none exists.
    """
    command = ["git", "tag", "--list", "v*", "--sort=-v:refname"]
    if ref is not None:
        command.extend(["--merged", ref])
    tags = subprocess.check_output(command, text=True)
    for tag in tags.splitlines():
        if STABLE_VERSION.fullmatch(tag[1:]):
            return tag
    return ""


def collect_pr_labels_and_unmatched_commits(
    commits: list[str], prs_by_sha: dict[str, list[dict]]
) -> tuple[dict[int, list[dict]], list[str]]:
    """For the given commits return labels by PR number and the commit SHAs with no associated PR.

    Parameters:
    -----------
    commits : list[str]
        A list of commit SHAs to match against merged PRs.
    prs_by_sha : dict[str, list[dict]]
        Maps each commit SHA in commits to a list of matching merged PRs. For example, if abc123
        belongs to PR #42 and def456 has no matching PR::

            {
                "abc123": [{"number": 42, "labels": [{"name": "release:patch-fix"}]}],
                "def456": [],
            }

    Returns:
    --------
    tuple[dict[int, list[dict]], list[str]]
        A tuple containing a dictionary mapping each PR number to its associated labels and a list
        of commit SHAs that do not have a matching PR.
    """
    # Initialize a dictionary to store labels for each PR
    labels_by_pr = {}
    unmatched_commits = []
    for commit in commits:
        prs = prs_by_sha[commit]
        if not prs:
            unmatched_commits.append(commit)
        for pr in prs:
            if pr["number"] not in labels_by_pr:
                labels_by_pr[pr["number"]] = pr["labels"]
    return labels_by_pr, unmatched_commits
