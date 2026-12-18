"""Plan a weekly release or report the highest stable release tag.

With ``--latest-tag REF``, the script prints the highest vX.Y.Z tag on the first-parent history
of REF to standard output and exits. If no tag matches, it prints an empty line. Omit REF to search
all repository tags.

When called without arguments, the script plans a release. It reads these settings from the GitHub
Actions workflow:

- ``DEFAULT_BRANCH``: The branch to release from. The workflow must be run on this branch.
- ``GITHUB_REPOSITORY``: The repository to read PRs from, such as "theochem/qc-database".
- ``PROPOSED_VERSION``: The version entered by a maintainer, or empty in a scheduled run.

If ``PROPOSED_VERSION`` is empty, the version is computed from the labels of merged PRs since the
last release. In that case, a PR with conflicting labels or no release label is an error, and
commits without a merged PR require approval. It is also an error if the version is invalid or its
tag already exists.

The last release is the highest vX.Y.Z tag on the main line of the branch. The main line has the
commits made directly on the branch and its merge commits, but not the commits of merged branches.

The script prints the decision to standard output for the job log. If the planner rejects a version
or PR label, it prints the error to standard error and exits. In either case, it appends the message
to the file named by ``GITHUB_STEP_SUMMARY`` for display on the workflow run's Summary page.
On success, it also writes the following outputs to the file named by ``GITHUB_OUTPUT`` for later
workflow jobs:

- ``version``: The version to tag, or empty to skip tagging.
- ``requires_approval``: Whether a maintainer must approve the release, or the decision to skip it.
- ``base_tag``: The first-parent release tag used to choose the version, or empty before the first
  release. The workflow checks the default branch again before tagging.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

from check_release_label import (
    MAJOR,
    MINOR,
    NO_RELEASE,
    PATCH,
    get_pr_release_label,
)
from fetch_release_prs import fetch_merged_prs, fetch_prs_for_commit

FIRST_VERSION = "0.1.0"
NUMBER = r"(?:0|[1-9][0-9]*)"
STABLE_VERSION = re.compile(rf"{NUMBER}\.{NUMBER}\.{NUMBER}")


def get_highest_release_tag(ref: str | None = None) -> str:
    """Return the highest vX.Y.Z tag on the main line of the given branch or commit.

    The main line has the commits made directly on the branch and its merge commits. Tags on the
    commits of merged branches are ignored. If ref is omitted, search all repository tags. Return an
    empty string if no tag matches.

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
    tags = subprocess.check_output(command, text=True).splitlines()
    release_tags = [tag for tag in tags if STABLE_VERSION.fullmatch(tag[1:])]
    if ref is None:
        return release_tags[0] if release_tags else ""

    command = ["git", "rev-list", "--first-parent", ref]
    main_line = subprocess.check_output(command, text=True).splitlines()
    for tag in release_tags:
        # get the commit that the tag points to
        commit = subprocess.check_output(["git", "rev-list", "-n", "1", tag], text=True).strip()
        if commit in main_line:
            return tag
    return ""


def collect_pr_labels_and_unmatched_commits(
    commits: list[str], prs_by_sha: dict[str, list[dict]]
) -> tuple[dict[int, list[dict]], list[str]]:
    """For the given commits return labels by PR number and the commit SHAs with no associated PR.

    Parameters
    ----------
    commits : list[str]
        A list of commit SHAs to match against merged PRs.
    prs_by_sha : dict[str, list[dict]]
        Maps each commit SHA in commits to a list of matching merged PRs. For example, if abc123
        belongs to PR #42 and def456 has no matching PR::

            {
                "abc123": [{"number": 42, "labels": [{"name": "release:patch-fix"}]}],
                "def456": [],
            }

    Returns
    -------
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
        Highest release tag on the main line of the commit being released, such as "v1.1.0",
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


def propose_scheduled_release(
    base_tag: str, labels_by_pr: dict[int, list[dict]], unmatched_commits: list[str]
) -> tuple[str, str, bool]:
    """Return the version proposed by PR labels, the summary, and whether changes need review.

    The proposed version is computed from the labels of merged PRs since the base_tag. If any merged
    PR has conflicting labels or no release label, it raises a ValueError. The boolean is True if
    there are commits without a matching merged PR (e.g. directly pushed to main) or a PR has a
    breaking label.

    Parameters
    ----------
    base_tag : str
        The base tag from which to calculate the proposed version.
    labels_by_pr : dict[int, list[dict]]
        A dictionary mapping PR numbers to their labels for merged PRs since the base_tag.
    unmatched_commits : list[str]
        A list of commit SHAs that do not have a matching merged PR since the base_tag.

    Returns
    -------
    tuple[str, str, bool]
        The proposed version, the summary, and a boolean indicating whether changes need review.

    Raises
    ------
    ValueError
        If any PR has conflicting labels or no release label.
    """
    release_label_by_pr = {}
    label_errors = []
    # for each PR, get its release label
    for number, pr_labels in labels_by_pr.items():
        try:
            release_label_by_pr[number] = get_pr_release_label(pr_labels)
        except ValueError as error:
            label_errors.append(f"PR #{number}: {error}")
    if label_errors:
        details = "\n".join(label_errors)
        unmatched = format_unmatched_commits(unmatched_commits)
        raise ValueError(
            f"Release needs maintainer review:\n{details}{unmatched}\n\n"
            "Correct the PR labels and rerun, or manually dispatch a reviewed version."
        )
    # propose new version based on the highest bump requested by merged PRs since the base_tag
    release_labels = set(release_label_by_pr.values())
    major, minor, patch = map(int, base_tag.removeprefix("v").split("."))
    if MAJOR in release_labels and major > 0:
        bump, proposed_version = "major", f"{major + 1}.0.0"
    # If the base tag is 0.x.y, a major bump is treated as a minor bump
    elif MAJOR in release_labels or MINOR in release_labels:
        bump, proposed_version = "minor", f"{major}.{minor + 1}.0"
    elif PATCH in release_labels:
        bump, proposed_version = "patch", f"{major}.{minor}.{patch + 1}"
    else:
        bump, proposed_version = "none", ""

    # if unmatched commits exist, list them in the summary and ask for approval
    if unmatched_commits:
        if proposed_version:
            summary = f"**Proposed version `{proposed_version}`** ({bump} bump from `{base_tag}`)."
            review_instructions = (
                "These commits will ship. Approve if the proposed bump covers them. "
                "To choose a different version, reject and run **Weekly release** manually."
            )
        else:
            summary = "**No version change proposed.** No classified PR requests a release."
            review_instructions = (
                "Review these commits. Approve to skip this release, or reject and run "
                "**Weekly release** manually with a reviewed version."
            )
        if release_label_by_pr:
            summary += "\n\n**Classified PRs**\n\n" + "\n".join(
                f"- PR #{number} selected `{label}`"
                for number, label in release_label_by_pr.items()
            )
        summary += f"{format_unmatched_commits(unmatched_commits)}\n\n{review_instructions}"
        return proposed_version, summary, True
    if not proposed_version:
        return "", f"All changes since {base_tag} are labeled {NO_RELEASE}.", False
    summary = f"Weekly release {proposed_version} from changes since {base_tag}."
    return proposed_version, summary, MAJOR in release_labels


def choose_release_version(
    repository: str, branch: str, proposed_version: str = "", *, base_tag: str | None = None
) -> tuple[str, str, bool]:
    """Return the version to release, the summary, and whether the release needs approval.

    Tags and commits are read from the local Git checkout, which must be a clone of repository. PR
    labels are read from GitHub.

    The version is the one proposed by a maintainer or, if none is given, the one computed from the
    labels of merged PRs since the highest release tag on the main line of HEAD. It is empty if
    this run should not release anything, and the summary explains why.

    Parameters
    ----------
    repository : str
        The GitHub repository to read PRs from, such as "theochem/qc-database".
    branch : str
        The branch to search for merged PRs.
    proposed_version : str
        Version entered by a maintainer, such as "1.2.0", or an empty string to compute it from PR
        labels. Defaults to an empty string.
    base_tag : str | None
        Highest release tag on the first-parent history of HEAD, or an empty string before the first
        release. If omitted, look it up in the checkout.

    Returns
    -------
    tuple[str, str, bool]
        The version to release, the summary, and a boolean indicating whether approval is needed.

    Raises
    ------
    ValueError
        If the proposed version is not a stable X.Y.Z version or does not advance past the highest
        release tag, or if no version is proposed and any PR has conflicting labels or no release
        label. Requesting the same version again on the tagged commit skips the release.
    """
    if base_tag is None:
        base_tag = get_highest_release_tag("HEAD")
    commit_range = f"{base_tag}..HEAD" if base_tag else "HEAD"
    # List commits since last release, newest first. For merged branches, list only merge commits.
    commits = subprocess.check_output(
        ["git", "rev-list", "--first-parent", commit_range], text=True
    ).splitlines()
    # Don't propose a release when no previous release exists and a version is not proposed
    if not base_tag and not proposed_version:
        summary = (
            f"No version is proposed and no vX.Y.Z release tag was found on `{branch}`.\n"
            f"To make the first release, run **Weekly release** manually from "
            f"`{branch}` with version `{FIRST_VERSION}`."
        )
        return "", summary, False

    # Allow a maintainer to request the same version again on the tagged commit.
    same_version_rerun = not commits and f"v{proposed_version}" == base_tag
    increases_major = False
    if proposed_version and not same_version_rerun:
        increases_major = is_version_approval_required(proposed_version, base_tag)

    if not commits:
        return "", f"HEAD is already released as {base_tag}, so there is nothing to release.", False

    print(f"Looking up merged PRs for {len(commits)} commits on {branch}.", flush=True)
    # map each merge commit to its merged PRs
    prs_by_sha = fetch_merged_prs(repository, branch, pr_nums=len(commits))
    # fetch PRs for commits not found above, add them to prs_by_sha
    for commit in commits:
        if commit not in prs_by_sha:
            prs_by_sha[commit] = fetch_prs_for_commit(repository, branch, commit)

    # collect the labels of each merged PR, and commits that were directly pushed to the branch
    labels_by_pr, unmatched_commits = collect_pr_labels_and_unmatched_commits(commits, prs_by_sha)
    # If maintainer manually proposed a version
    if proposed_version:
        if base_tag:
            summary = f"Maintainer selected {proposed_version} after {base_tag}."
        else:
            summary = f"Preparing the first release, {proposed_version}."
        if increases_major:
            summary += " The major version increase requires additional approval."
        # ask for confirmation if any PR has a breaking label, and name those PRs in the summary
        changes_require_approval = False
        for number, pr_labels in labels_by_pr.items():
            if any(label["name"] == MAJOR for label in pr_labels):
                changes_require_approval = True
                summary += f"\n\nPR #{number} is labeled `{MAJOR}` and requires approval."
        summary += format_unmatched_commits(unmatched_commits)
    else:
        proposed_version, summary, changes_require_approval = propose_scheduled_release(
            base_tag, labels_by_pr, unmatched_commits
        )
        # no version change is needed, but unmatched commits may require version bump (ask user)
        if not proposed_version:
            return "", summary, changes_require_approval

    # check for approval now that changes are known
    requires_approval = is_version_approval_required(
        proposed_version, base_tag, changes_require_approval=changes_require_approval
    )
    return proposed_version, summary, requires_approval


if __name__ == "__main__":
    # With --latest-tag, only print the highest release tag.
    if len(sys.argv) in (2, 3) and sys.argv[1] == "--latest-tag":
        ref = sys.argv[2] if len(sys.argv) == 3 else None
        print(get_highest_release_tag(ref))
        sys.exit(0)
    if sys.argv[1:]:
        sys.exit("Usage: release_plan.py [--latest-tag [REF]]")

    # Read the settings passed by the workflow.
    branch = os.environ["DEFAULT_BRANCH"]
    if os.environ["GITHUB_REF"] != f"refs/heads/{branch}":
        sys.exit(f"Releases run only from {branch}.")
    repository = os.environ["GITHUB_REPOSITORY"]
    proposed_version = os.environ.get("PROPOSED_VERSION", "")
    # use github actions summary page for workflow summary output
    summary_path = Path(os.environ["GITHUB_STEP_SUMMARY"])
    # use github actions output file for later workflow jobs
    output_path = Path(os.environ["GITHUB_OUTPUT"])

    # get the highest release tag on the main line of HEAD
    base_tag = get_highest_release_tag("HEAD")

    # Choose the version to release, and check that it is not already tagged.
    try:
        version, summary, requires_approval = choose_release_version(
            repository, branch, proposed_version, base_tag=base_tag
        )
        # Tag names are shared by the whole repository.
        if version and subprocess.check_output(["git", "tag", "--list", f"v{version}"], text=True):
            raise ValueError(
                f"Tag v{version} already exists. "
                "Run Weekly release manually with a higher version or delete the existing tag."
            )
    except ValueError as error:
        with summary_path.open("a") as file:
            print(error, file=file)
        sys.exit(str(error))

    # Write the decision to the job log and the GitHub Actions summary.
    print(summary)
    with summary_path.open("a") as file:
        print(summary, file=file)

    # Write the outputs used by later workflow jobs.
    with output_path.open("a") as file:
        print(f"base_tag={base_tag}", file=file)
        print(f"version={version}", file=file)
        print(f"requires_approval={str(requires_approval).lower()}", file=file)
