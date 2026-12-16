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


def is_version_approval_required(
    proposed_version: str, base_tag: str, *, changes_require_approval: bool = False
) -> bool:
    """Validate a proposed release version and return whether it needs approval.

    Parameters
    ----------
    proposed_version : str
        Version entered by a maintainer or computed from PR labels, such as "1.2.0".
    base_tag : str
        Highest release tag reachable from the commit being released, such as "v1.1.0",
        or an empty string before the first release.
    changes_require_approval : bool
        Whether the changes themselves need review, for example because a PR has a breaking label.

    Returns
    -------
    bool
        True if the major number increases or the changes require approval.

    Raises
    ------
    ValueError
        If the proposed version is not a stable X.Y.Z version or does not advance past base_tag.
    """
    if not STABLE_VERSION.fullmatch(proposed_version):
        raise ValueError(f"The proposed version {proposed_version} is not a stable X.Y.Z version.")
    previous_version = base_tag.removeprefix("v") or "0.0.0"
    previous_parts = tuple(map(int, previous_version.split(".")))
    proposed_parts = tuple(map(int, proposed_version.split(".")))
    if base_tag and proposed_parts <= previous_parts:
        raise ValueError(f"The proposed version must be greater than {previous_version}.")
    return proposed_parts[0] > previous_parts[0] or changes_require_approval


def format_unmatched_commits(commits: list[str]) -> str:
    """List commits without a merged PR in the workflow summary.

    Parameters
    ----------
    commits : list[str]
        List of unmatched commit SHAs to format for the summary.

    Returns
    -------
    str
        Formatted string of commits without a matching merged PR.
    """
    if not commits:
        return ""
    shas = "\n".join(f"- `{sha}`" for sha in commits)
    return f"\n\n**Commits without a matching merged PR**\n\n{shas}"
