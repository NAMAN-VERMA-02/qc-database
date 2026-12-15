"""Tests for reading a GitHub dataset's checksum file."""

from unittest.mock import ANY, Mock

import pytest
import requests

from qc_database.providers.github import GitHubProvider
from qc_database.providers.kernels import FileDownloadInfo
from qc_database.registry import DatasetRegistry

SETTINGS = {
    "repository": "owner/repo",
    "ref": "v1",
    "root": "data files",
    "checksums": "SHA256SUMS",
}
EXPECTED_FOLDER_URL = "https://raw.githubusercontent.com/owner/repo/v1/data%20files/"


def test_get_download_links_reads_github_checksums(tmp_path, monkeypatch):
    """Text and binary checksum lines supply the original filename and its encoded URL."""
    provider = GitHubProvider(DatasetRegistry(), tmp_path)
    file1_checksum, file2_checksum = "1" * 64, "2" * 64
    # mock requests.get() to return the sample checksum file when _get_download_links calls it.
    response = Mock(text=f"{file1_checksum}  ./dir/my file.dat\n{file2_checksum} *a#1%20?.dat\n")
    get = Mock(return_value=response)
    monkeypatch.setattr(requests, "get", get)

    files = provider._get_download_links(SETTINGS)

    get.assert_called_once_with(EXPECTED_FOLDER_URL + "SHA256SUMS", timeout=ANY)
    # check that _get_download_links gives expected return dictionary
    assert files == {
        "dir/my file.dat": FileDownloadInfo(
            url=EXPECTED_FOLDER_URL + "dir/my%20file.dat", checksum=f"sha256:{file1_checksum}"
        ),
        "a#1%20?.dat": FileDownloadInfo(
            url=EXPECTED_FOLDER_URL + "a%231%2520%3F.dat", checksum=f"sha256:{file2_checksum}"
        ),
    }


@pytest.mark.parametrize(
    ("second_line", "message"),
    [
        pytest.param("missing checksum", "not in sha256sum format", id="missing-checksum"),
        pytest.param("0" * 64 + "  ", "not in sha256sum format", id="missing-filename"),
        pytest.param("z" * 64 + "  other.dat", "Invalid checksum", id="non-hex checksum"),
        pytest.param("1" * 64 + " *./a.dat", "duplicate path", id="duplicate-path"),
    ],
)
def test_get_download_links_reports_invalid_checksum_line(
    tmp_path, monkeypatch, second_line, message
):
    """Test that _get_download_links raises ValueError when checksum file has a malformed line."""
    provider = GitHubProvider(DatasetRegistry(), tmp_path)
    # mock requests.get() to return a checksum file with a second line that is invalid.
    response = Mock(text="0" * 64 + f"  a.dat\n{second_line}\n")
    monkeypatch.setattr(requests, "get", Mock(return_value=response))

    with pytest.raises(ValueError, match=f"SHA256SUMS, line 2: {message}"):
        provider._get_download_links(SETTINGS)


def test_get_download_links_propagates_checksum_file_http_error(tmp_path, monkeypatch):
    """Test that _get_download_links raises HTTPError when the checksum file is not found."""
    provider = GitHubProvider(DatasetRegistry(), tmp_path)
    response = requests.Response()
    response.status_code = 404
    monkeypatch.setattr(requests, "get", Mock(return_value=response))

    with pytest.raises(requests.HTTPError, match="404"):
        provider._get_download_links(SETTINGS)
