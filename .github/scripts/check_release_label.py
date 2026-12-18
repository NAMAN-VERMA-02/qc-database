"""Check that a pull request has exactly one recognized release label."""

import json
import sys

MAJOR = "release:major-breaking"
MINOR = "release:minor-feature"
PATCH = "release:patch-fix"
NO_RELEASE = "release:none"
RELEASE_LABELS = (MAJOR, MINOR, PATCH, NO_RELEASE)


def get_pr_release_label(labels):
    """Return the PR's release label.

    Parameters
    ----------
    labels : list[dict[str, str]]
        The PR's labels, as returned by the GitHub API. Each label is a dictionary with at least a
        "name" key.

    Raises
    ------
    ValueError
        If the PR has zero or multiple recognized release labels.
    """
    names = [label["name"] for label in labels if label["name"] in RELEASE_LABELS]
    if len(names) != 1:
        raise ValueError(
            f"Choose one of {', '.join(RELEASE_LABELS)}. "
            f"Found {len(names)} recognized release labels."
        )
    return names[0]


if __name__ == "__main__":
    labels = json.load(sys.stdin)["labels"]
    try:
        get_pr_release_label(labels)
    except ValueError as error:
        sys.exit(str(error))
