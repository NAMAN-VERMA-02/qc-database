"""Kernel functions for qc-database providers."""

import stat
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from pathlib import Path
from string import hexdigits

from ..utils import normalize_and_casefold_string

# Top-level folder with qc-database's own files (the manifest) in each dataset cache directory
RESERVED_DIR = ".qc-database"

# Windows reserves these device names even when they have a file extension.
_WINDOWS_DEVICE_NAMES = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} | {
    f"{prefix}{digit}" for prefix in ("COM", "LPT") for digit in "123456789¹²³"
}

# Hex digest length of each supported checksum algorithm.
DIGEST_LENGTHS = {"md5": 32, "sha256": 64}

# Reparse tag of a Windows directory junction, stat.IO_REPARSE_TAG_MOUNT_POINT on Windows only
_WINDOWS_JUNCTION_TAG = 0xA0000003


@dataclass(frozen=True)
class FileDownloadInfo:
    """Download URL and expected checksum for one file in a dataset.

    Attributes
    ----------
    url : str
        Download URL of the file, such as an HTTPS URL or a Pooch DOI URL,
        ``doi:<doi>/<file name>``.
    checksum : str
        Checksum of the file, as ``<algorithm>:<hex digest>``, such as ``"sha256:..."``. The
        algorithm must be ``md5`` or ``sha256``, and the digest must have its length.

    Raises
    ------
    ValueError
        If the URL is empty or the checksum is malformed.
    """

    url: str
    checksum: str

    def __post_init__(self):
        """Check that the URL and checksum are valid."""
        if not isinstance(self.url, str) or not self.url:
            raise ValueError(f"Invalid URL {self.url!r}: expected a non-empty string")

        if isinstance(self.checksum, str):
            algorithm, _, digest = self.checksum.partition(":")
            # check that algorithm is supported, digest has the expected length, and only hex digits
            expected_length = DIGEST_LENGTHS.get(algorithm.lower())
            if len(digest) == expected_length and all(char in hexdigits for char in digest):
                return
        raise ValueError(
            f"Invalid checksum {self.checksum!r}: expected 'md5:<hex digest>' or "
            "'sha256:<hex digest>'"
        )


def is_link(path: Path) -> bool:
    """Return True if path is a symlink or a Windows directory junction, False otherwise.

    Parameters
    ----------
    path : Path
        Path to check. A missing path is not a link.

    Returns
    -------
    bool
        True if the path is a symlink or a junction, False otherwise.
    """
    try:
        status = path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    # st_reparse_tag exists only on Windows
    reparse_tag = getattr(status, "st_reparse_tag", 0)
    return stat.S_ISLNK(status.st_mode) or reparse_tag == _WINDOWS_JUNCTION_TAG


def remove_empty_folders(folders: Iterable[Path]) -> None:
    """Remove empty directories in the supplied order, skipping links and nonempty folders.

    Parameters
    ----------
    folders : iterable of Path
        Candidate directories, with children before their parents.

    Raises
    ------
    OSError
        If an empty directory cannot be removed or a candidate cannot be inspected.
    """
    for folder in folders:
        if is_link(folder) or any(folder.iterdir()):
            continue
        folder.rmdir()


def list_paths(
    file_paths: Collection[str], target_path: str = "", recursive: bool = False
) -> list[str]:
    """List the files and folders from a collection of paths inside a requested path.

    Parameters
    ----------
    file_paths : Collection[str]
        Collection of relative paths to files and folders.
    target_path : str, optional
        File or folder to list. Defaults to "" (the collection's root).
    recursive : bool, optional
        List all descendant files if True, or only immediate children if False. Defaults to False.

    Returns
    -------
    list[str]
        Sorted paths relative to the collection's root. If the request names a file, return its path
        as the only entry.

    Raises
    ------
    FileNotFoundError
        If ``target_path`` is not a file or folder of the dataset.
    TypeError
        If ``file_paths`` is not a collection of strings, or is a string itself.
    """
    if not isinstance(file_paths, Collection) or isinstance(file_paths, str):
        raise TypeError("Expected a collection of file paths, such as ['data/a.csv'].")

    target_path = target_path.strip("/")
    # if requesting a file, return it as only entry
    if target_path in file_paths:
        return [target_path]

    # add / to prefix if not root ""
    prefix = f"{target_path}/" if target_path else ""
    entries = set()
    for file_path in file_paths:
        if not file_path.startswith(prefix):
            continue
        if recursive:
            entries.add(file_path)
        else:
            relative_path = file_path.removeprefix(prefix)
            # get only immediate children of the requested folder
            child_name = relative_path.split("/", 1)[0]
            entries.add(prefix + child_name)

    if target_path and not entries:
        raise FileNotFoundError(f"{target_path!r} is not a file or folder in the dataset")
    return sorted(entries)


def validate_paths(file_paths: Collection[str]) -> None:
    """Check that every file path of a collection can be saved safely in cache directory.

    Each path must name a file and be relative, with no empty components, ``.``, or ``..``. Paths
    cannot contain backslashes, colons, NUL, or other Windows-reserved characters. No component
    can end with a dot or a space, as Windows drops it, or be a Windows device name such as ``CON``
    or ``NUL.txt``. Files cannot be in the reserved :const:`RESERVED_DIR` folder. Paths are
    compared case-insensitively after Unicode normalization.

    Parameters
    ----------
    file_paths : Collection[str]
        Paths to files relative to a common root.

    Raises
    ------
    TypeError
        If ``file_paths`` is a single string.
    ValueError
        If a path is invalid or two entries conflict. The message names the paths involved.
    """
    if isinstance(file_paths, str):
        raise TypeError("Expected a collection of file paths, such as ['data/a.csv'].")

    paths = list(file_paths)
    # raise error and identify the first non-string path, if any
    for path in paths:
        if not isinstance(path, str):
            raise ValueError(f"Invalid dataset path {path!r}. Expected a string.")
    paths.sort()

    seen_file_paths = {}
    for path in paths:
        parts = path.split("/")
        if parts[0].casefold() == RESERVED_DIR.casefold():
            raise ValueError(
                f"Invalid dataset path {path!r}, it is inside the reserved {RESERVED_DIR!r} folder"
            )
        if not all(is_valid_path_component(part) for part in parts):
            raise ValueError(f"Invalid dataset path {path!r}. Use portable file and folder names.")

        # Collapses equivalent spellings such as "café.csv" and "cafe\u0301.csv".
        path_key = normalize_and_casefold_string(path)
        previous_path = seen_file_paths.get(path_key)
        if previous_path is not None and previous_path != path:
            raise ValueError(
                f"{previous_path!r} and {path!r} collide case-insensitively after Unicode "
                "normalization."
            )
        seen_file_paths[path_key] = path

    # for each parent folder of each path, check that the folder is not a file in file_paths,
    # and that it is spelled the same in every path (e.g. "data/a" and "Data/b" collide)
    seen_folders = {}
    for path in seen_file_paths.values():
        parent_dir = path
        while "/" in parent_dir:
            parent_dir = parent_dir.rsplit("/", 1)[0]
            parent_key = normalize_and_casefold_string(parent_dir)
            seen_parent = seen_folders.get(parent_key)
            # stop checking parents if we reach a parent that is already a parent of a previous path
            if seen_parent == parent_dir:
                break

            # raise an error if a parent folder is also a file in file_paths
            conflicting_file = seen_file_paths.get(parent_key)
            if conflicting_file is not None:
                raise ValueError(f"File {conflicting_file!r} is also a parent folder of {path!r}.")

            # check that the parent folder is spelled the same in every path
            if seen_parent is not None:
                raise ValueError(
                    f"Folders {seen_parent!r} and {parent_dir!r} collide case-insensitively "
                    "after Unicode normalization."
                )
            seen_folders[parent_key] = parent_dir


def is_valid_path_component(name: str) -> bool:
    """Return True if name is a valid path component (valid file or folder name), False otherwise.

    Parameters
    ----------
    name : str
        Name of a file or folder.

    Returns
    -------
    bool
        True if the name is valid, False otherwise.
    """
    # reject empty names, names ending with a dot or space (including "." and "..")
    if not name or name.endswith((".", " ")):
        return False

    # reject names with invalid characters
    forbidden_characters = ("/", "\\", ":", "*", "?", '"', "<", ">", "|")
    if any(char in name for char in forbidden_characters):
        return False

    # reject control characters U+0000 through U+001F
    if any(ord(char) < 32 for char in name):
        return False

    # reject device names (e.g. Windows treats "NUL .txt" as the device "NUL").
    base_name = name.partition(".")[0].rstrip(" ").upper()
    return base_name not in _WINDOWS_DEVICE_NAMES
