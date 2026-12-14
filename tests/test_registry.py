import copy
import pickle

import pytest

from qc_database.registry import DatasetRegistry


def test_from_toml():
    """Test parsing a TOML dataset registry."""
    toml = """
    [datasets.spherical]
    provider = "zenodo"
    record_id = "example_record_id"

    [datasets.atomic]
    provider = "federated"
    record_id = "1234567"
    """
    registry = DatasetRegistry.from_toml(toml)

    expected = {
        "spherical": {"provider": "zenodo", "record_id": "example_record_id"},
        "atomic": {"provider": "federated", "record_id": "1234567"},
    }

    assert registry.datasets == expected


def test_from_toml_requires_datasets_table():
    """When present, the top-level datasets value must be a TOML table."""
    with pytest.raises(ValueError, match="'datasets' must be a TOML table"):
        DatasetRegistry.from_toml("datasets = 1")


def test_from_toml_requires_table_for_each_dataset():
    """Test that each dataset in a TOML registry must be a table."""
    with pytest.raises(ValueError, match="Dataset 'slater' must be a TOML table"):
        DatasetRegistry.from_toml("datasets.slater = 1")


@pytest.mark.parametrize("name1, name2", [("nist", "NIST"), ("café", "cafe\u0301")])
def test_raise_equivalent_dataset_names(name1, name2):
    """Test that dataset names must be distinct after normalization and case folding."""
    toml = f"""
    [datasets."{name1}"]
    provider = "github"

    [datasets."{name2}"]
    provider = "github"
    """

    with pytest.raises(ValueError, match=f"'{name1}' and '{name2}' differ only in letter case"):
        DatasetRegistry.from_toml(toml)


@pytest.mark.parametrize("name1, name2", [("nist", "NIST"), ("café", "cafe\u0301")])
def test_init_raises_equivalent_dataset_names(name1, name2):
    """Test that a registry built from a dictionary also rejects equivalent dataset names."""
    datasets = {name1: {"provider": "github"}, name2: {"provider": "github"}}

    with pytest.raises(ValueError, match=f"'{name1}' and '{name2}' differ only in letter case"):
        DatasetRegistry(datasets)


def test_dataset_names_are_read_only():
    """Test that datasets cannot be added after the registry checks their names."""
    datasets = {"café": {"provider": "zenodo"}}
    registry = DatasetRegistry(datasets)

    # adding a dataset to the original dictionary does not change the registry
    datasets["unrelated_registry"] = {"provider": "zenodo"}
    assert list(registry.datasets) == ["café"]
    with pytest.raises(TypeError):
        registry.datasets["new_registry"] = {"provider": "zenodo"}
    with pytest.raises(AttributeError):
        registry.datasets = {"new_registry": {"provider": "zenodo"}}

    # the settings of a registered dataset can still be edited
    registry.datasets["café"]["record_id"] = 1
    assert registry.datasets["café"] == {"provider": "zenodo", "record_id": 1}


def test_registry_can_be_rebuilt_copied_and_pickled():
    """Rebuilding, copying, and pickling a registry preserve its contents."""
    datasets = {"nist": {"provider": "zenodo", "record_id": 1}}
    registry = DatasetRegistry(datasets)

    rebuilt_registry = DatasetRegistry(registry.datasets)
    copied_registry = copy.deepcopy(registry)
    pickled_registry = pickle.loads(pickle.dumps(registry))

    assert rebuilt_registry.datasets == registry.datasets
    assert copied_registry.datasets == registry.datasets
    assert pickled_registry.datasets == registry.datasets
