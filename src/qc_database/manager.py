"""Access datasets by their registered names."""

from __future__ import annotations

from pathlib import Path

from .providers.base import BaseProvider
from .providers.github import GitHubProvider
from .providers.zenodo import ZenodoProvider
from .registry import DatasetRegistry

_SUPPORTED_PROVIDERS = (GitHubProvider, ZenodoProvider)


class DatasetManager:
    """List, fetch, and delete files by dataset name using a client's registry.

    The manager uses each dataset's ``provider`` setting to select its provider.
    All providers share a cache root and store each dataset under ``<cache_root>/<dataset name>/``.

    Examples
    --------
    Read a registry from TOML and list the registered dataset names.

    >>> from qc_database import DatasetRegistry, DatasetManager
    >>> registry = DatasetRegistry.from_toml('''
    ... [datasets.footstep_obesity]
    ... provider = "zenodo"
    ... record_id = 23916360
    ... ''')
    >>> manager = DatasetManager(registry, cache_root="cache")
    >>> manager.list()
    ['footstep_obesity']
    """

    def __init__(self, registry: DatasetRegistry, cache_root: str | Path):
        """Initialize the providers for a dataset registry and a shared cache root.

        Parameters
        ----------
        registry : DatasetRegistry
            Registry containing the provider and settings for each named dataset.
        cache_root : str or Path
            Parent directory for the per-dataset cache directories.

        Raises
        ------
        ValueError
            If a dataset is missing its ``provider`` setting or names an unsupported provider.
        """
        self.registry = registry
        self._providers: dict[str, BaseProvider] = {}
        for provider_class in _SUPPORTED_PROVIDERS:
            provider = provider_class(registry, cache_root)
            self._providers[provider_class.provider] = provider

        # Report an invalid provider when the manager is created, before a dataset is requested.
        for name in registry.datasets:
            self._get_provider(name)

    def list(self, name: str | None = None, path: str = "", recursive: bool = False) -> list[str]:
        """List registered dataset names or paths within a dataset.

        Listing datasets reads only the in-memory registry. Listing paths refreshes the dataset
        cache manifest and removes obsolete cached files when the registered dataset version changes.

        Parameters
        ----------
        name : str, optional
            Registered dataset name. Omit it to list all registered names.
        path : str, optional
            File or folder relative to the named dataset's root. Defaults to the root.
        recursive : bool, optional
            List immediate files and folders by default. Set to True to list files recursively.

        Returns
        -------
        list[str]
            Sorted dataset names, or sorted paths relative to the named dataset's root.

        Raises
        ------
        KeyError
            If the registry has no dataset called ``name``.
        ValueError
            If a nonempty ``path`` or ``recursive=True`` is given without a dataset name,
            or if the named dataset has invalid provider settings.
        FileNotFoundError
            If the requested path is missing from the dataset.
        """
        if name is None:
            if path or recursive:
                raise ValueError("A dataset name is required to use path or recursive")
            return sorted(self.registry.datasets)
        return self._get_provider(name).list(name, path=path, recursive=recursive)

    def fetch(self, name: str, path: str = "", recursive: bool = True) -> list[Path]:
        """Fetch files into the named dataset's cache directory.

        Parameters
        ----------
        name : str
            Name of the dataset in the registry.
        path : str, optional
            File or folder relative to the dataset root. Defaults to the whole dataset.
        recursive : bool, optional
            Fetch all files beneath a folder by default. Set to False to fetch its immediate files.

        Returns
        -------
        list[Path]
            Local paths to the fetched files.

        Raises
        ------
        KeyError
            If the registry has no dataset called ``name``.
        ValueError
            If the dataset has invalid provider settings or a file fails checksum verification.
        FileNotFoundError
            If the requested path is missing from the dataset.
        """
        return self._get_provider(name).fetch(name, path=path, recursive=recursive)

    def delete(self, name: str, path: str = "") -> list[Path]:
        """Delete cached files using the named dataset's saved manifest.

        Parameters
        ----------
        name : str
            Name of the dataset in the registry.
        path : str, optional
            File or folder relative to the dataset root. Omit it to delete all manifest-listed
            files from the cache and remove the manifest.

        Returns
        -------
        list[Path]
            Local paths of the files removed. A missing or invalid manifest gives an empty list.

        Raises
        ------
        KeyError
            If the registry has no dataset called ``name``.
        ValueError
            If the dataset name or its declared provider is invalid.
        FileNotFoundError
            If a valid manifest lists no file at or below the requested nonempty path.
        OSError
            If the manifest cannot be read or a cached file cannot be deleted.
        """
        return self._get_provider(name).delete(name, path=path)

    def _get_provider(self, name: str) -> BaseProvider:
        """Return the provider declared for the named dataset in the current registry."""
        provider_name = self.registry.datasets[name].get("provider")
        if not isinstance(provider_name, str) or provider_name not in self._providers:
            raise ValueError(f"Dataset {name!r} has unsupported provider {provider_name!r}")
        return self._providers[provider_name]
