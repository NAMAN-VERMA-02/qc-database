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
