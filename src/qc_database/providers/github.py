"""Implementation of GitHub data provider."""

from urllib.parse import quote

import requests

from .base import BaseProvider
from .kernels import FileDownloadInfo

RAW_URL = "https://raw.githubusercontent.com"


class GitHubProvider(BaseProvider):
    """List and fetch files from a folder in a public GitHub repository.

    Register the dataset in a ``[datasets.<name>]`` table with ``provider = "github"``.
    Set ``repository`` to ``"owner/name"`` and ``ref`` to a tag or commit (full commit SHA).
    The ``root`` setting names the dataset folder within the repository,
    and ``checksums`` gives the path to the checksum file relative to that folder.

    The checksum file uses the ``sha256sum`` format, with one line per file. Text mode uses
    ``<sha256>  <path>`` and binary mode uses ``<sha256> *<path>``. Each path is relative to
    ``root`` and may contain spaces. Paths must be unique after removing a leading ``./``.
    The cache manifest records the download URL and expected SHA-256 checksum for each listed file.

    Examples
    --------
    The following TOML registers the ``slater`` folder at tag ``v1`` as a dataset.

    .. code-block:: toml

        [datasets.slater]
        provider = "github"
        repository = "example/atomic-data"
        ref = "v1"
        root = "slater"
        checksums = "SHA256SUMS"
    """

    provider = "github"
    required_settings = ("repository", "ref", "root", "checksums")
    # encode all settings as strings to avoid issues with TOML parsing of non-string values
    setting_types = dict.fromkeys(required_settings, str)

    def _get_download_links(self, dataset: dict) -> dict[str, FileDownloadInfo]:
        folder = f"{dataset['repository']}/{dataset['ref']}/{dataset['root']}"
        # quote() encodes "data/a#1.dat" as "data/a%231.dat"
        base_url = f"{RAW_URL}/{quote(folder)}/"
        checksums_url = base_url + quote(dataset["checksums"])
        response = requests.get(checksums_url, timeout=30)
        response.raise_for_status()

        files = {}
        for line_number, line in enumerate(response.text.splitlines(), start=1):
            # sha256sum writes 64 hex digits, then "  " or " *", then the file path.
            digest = line[:64]
            mode_marker = line[64:66]
            file_path = line[66:].removeprefix("./")
            location = f"{checksums_url}, line {line_number}"
            if mode_marker not in ("  ", " *") or not file_path:
                raise ValueError(f"{location}: not in sha256sum format: {line!r}")
            if file_path in files:
                raise ValueError(f"{location}: duplicate path {file_path!r}")
            try:
                files[file_path] = FileDownloadInfo(
                    url=base_url + quote(file_path), checksum=f"sha256:{digest}"
                )
            except ValueError as error:
                raise ValueError(f"{location}: {error}") from error
        return files
