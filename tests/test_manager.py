"""Tests for accessing a mixed-provider registry through DatasetManager."""

from unittest.mock import Mock

import pytest

from qc_database import DatasetManager, DatasetRegistry
from qc_database.providers.github import GitHubProvider
from qc_database.providers.zenodo import ZenodoProvider


@pytest.fixture
def registry():
    return DatasetRegistry({"slater": {"provider": "github"}, "nist": {"provider": "zenodo"}})


def test_list_registered_names(registry, tmp_path):
    """Test that the manager lists the registered dataset names"""
    cache_root = tmp_path / "cache"
    manager = DatasetManager(registry, cache_root)
    assert manager.list() == ["nist", "slater"]
    assert DatasetManager(DatasetRegistry(), cache_root).list() == []
    assert not cache_root.exists()


def test_manager_routes_requests_to_the_registered_provider(registry, tmp_path, monkeypatch):
    """Test that the manager routes list, fetch, and delete requests to the registered provider."""
    manager = DatasetManager(registry, tmp_path)
    list_files = Mock(return_value=["data/a.dat"])
    fetch_files = Mock(return_value=[tmp_path / "slater" / "b.dat"])
    delete_files = Mock(return_value=[tmp_path / "nist" / "a.dat"])

    monkeypatch.setattr(ZenodoProvider, "list", list_files)
    assert manager.list("nist", "data", recursive=True) == list_files.return_value
    list_files.assert_called_once_with("nist", path="data", recursive=True)

    monkeypatch.setattr(GitHubProvider, "fetch", fetch_files)
    assert manager.fetch("slater", "b.dat", recursive=False) == fetch_files.return_value
    fetch_files.assert_called_once_with("slater", path="b.dat", recursive=False)

    monkeypatch.setattr(ZenodoProvider, "delete", delete_files)
    assert manager.delete("nist", "a.dat") == delete_files.return_value
    delete_files.assert_called_once_with("nist", path="a.dat")


def test_list_paths_requires_dataset_name(tmp_path):
    """Test that listing paths within a dataset requires a dataset name."""
    manager = DatasetManager(DatasetRegistry(), tmp_path)

    with pytest.raises(ValueError, match="dataset name"):
        manager.list(path="data")

    with pytest.raises(ValueError, match="dataset name"):
        manager.list(recursive=True)


def test_unknown_dataset_name(tmp_path, registry):
    """Test that an unknown dataset name raises a KeyError."""
    manager = DatasetManager(registry, tmp_path)
    with pytest.raises(KeyError, match="missing"):
        manager.fetch("missing")


@pytest.mark.parametrize(
    "settings",
    [
        pytest.param({}, id="missing-provider"),
        pytest.param({"provider": "other"}, id="unsupported-provider"),
        pytest.param({"provider": ["github"]}, id="non-string-provider"),
    ],
)
def test_init_rejects_unsupported_provider(settings, tmp_path):
    registry = DatasetRegistry({"example": settings})

    with pytest.raises(ValueError, match="Dataset 'example' has unsupported provider"):
        DatasetManager(registry, tmp_path)
