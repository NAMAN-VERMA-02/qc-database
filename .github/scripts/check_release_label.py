"""Check that a pull request has exactly one recognized release label."""

import json
import sys

MAJOR = "release:major-breaking"
MINOR = "release:minor-feature"
PATCH = "release:patch-fix"
NO_RELEASE = "release:none"
RELEASE_LABELS = (MAJOR, MINOR, PATCH, NO_RELEASE)


def selected_release_label(labels):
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
        selected_release_label(labels)
    except ValueError as error:
        sys.exit(str(error))
