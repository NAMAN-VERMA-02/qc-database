"""Parse TOML dataset registries provided by client packages."""

import tomllib
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

from .utils import normalize_and_casefold_string


class DatasetRegistry:
    """Datasets registry of client packages, each with their providers and settings.

    The registry is read from a TOML string with all settings needed by the provider to fetch
    the datasets. Each ``[datasets.<name>]`` table corresponds to a dataset where ``<name>`` is the
    dataset name. A registry can have several datasets, each one with its own provider. A dataset
    ``provider`` key names its corresponding provider class, e.g., ``"zenodo"`` for
    ``ZenodoProvider``. The other keys are dataset-specific provider settings. Each provider's
    settings are described in its documentation. This class only parses and stores the data.

    Parameters
    ----------
    datasets : Mapping[str, dict[str, Any]], optional
        Settings corresponding to each dataset, keys are the dataset names, values are the dataset
        settings as a dictionary. The registry keeps a copy. Defaults to no datasets.

    Attributes
    ----------
    datasets : Mapping[str, dict[str, Any]]
        Read-only view of the settings of each dataset, so datasets cannot be added or replaced
        after their names are checked, but the settings of each dataset can be edited.

    Raises
    ------
    ValueError
        If ``datasets`` is not a table, a dataset's settings are not a table, or two dataset
        names differ only in letter case or Unicode normalization.
    """

    def __init__(self, datasets: Mapping[str, dict[str, Any]] | None = None):
        """Validate the tables and reject name collisions before making the mapping read-only.

        Parameters
        ----------
        datasets : Mapping[str, dict[str, Any]] | None
            Settings corresponding to each dataset, keys are the dataset names, values are the dataset
            settings as a dictionary. The registry keeps a copy. Defaults to no datasets.
        Raises
        ------
        ValueError
            If ``datasets`` is not a table, a dataset's settings are not a table, or two dataset names differ only in letter case or Unicode normalization.
        """
        if datasets is None:
            datasets = {}
        if not isinstance(datasets, Mapping):
            raise ValueError("'datasets' must be a TOML table.")
        # Validate the same copy that the registry will store.
        datasets = dict(datasets)

        # dict mapping normalized, case-folded dataset names to their original names
        folded2full_names = {}
        for name, settings in datasets.items():
            if not isinstance(settings, dict):
                raise ValueError(f"Dataset {name!r} must be a TOML table.")
            key = normalize_and_casefold_string(name)
            # if key in folded2full_names, names differ only in letter case or Unicode normalization
            if key in folded2full_names:
                stored_name = folded2full_names[key]
                raise ValueError(
                    f"Datasets {stored_name!r} and {name!r} differ only in letter case "
                    "or Unicode normalization."
                )
            folded2full_names[key] = name

        self._datasets = datasets

    @property
    def datasets(self) -> Mapping[str, dict[str, Any]]:
        """Return registered dataset names and their settings as a read-only view."""
        return MappingProxyType(self._datasets)

    @classmethod
    def from_toml(cls, toml_string: str) -> "DatasetRegistry":
        """Create a DatasetRegistry from a TOML string after validating its table structure.

        Parameters
        ----------
        toml_string : str
            A string containing the TOML representation of the dataset registry.

        Returns
        -------
        DatasetRegistry
            Registry holding the settings of each dataset in the ``datasets`` table. It is empty
            if the TOML string has no ``datasets`` table.

        Raises
        ------
        tomllib.TOMLDecodeError
            If the input is not valid TOML. It is a subclass of ``ValueError``.
        ValueError
            If ``datasets`` is not a table, a dataset's settings are not a table, or two dataset
            names differ only in letter case or Unicode normalization.
        """
        data = tomllib.loads(toml_string)
        return cls(datasets=data.get("datasets", {}))
