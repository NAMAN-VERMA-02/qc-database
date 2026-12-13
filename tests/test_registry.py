import pytest

from qc_data.registry import DatasetRegistry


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
