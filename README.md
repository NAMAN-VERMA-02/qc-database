# qc-database

## About

qc-database is a package that provides a common Python interface for accessing
scientific datasets hosted on GitHub or Zenodo. Each dataset is declared as a
table in a TOML file. When a package requests files, qc-database fetches them,
verifies their checksums, and caches them. Later requests reuse the cached
files offline.

It is designed for QC-Devs packages that need external data sources.

## Installation

qc-database requires Python 3.11 or later. Install it from GitHub with:

    python -m pip install git+https://github.com/theochem/qc-database.git

or, from the root of a local checkout, run:

    python -m pip install .

## Examples

See the [example notebooks](examples/) for walkthroughs of the
[DatasetManager](examples/dataset_manager.ipynb),
[GitHub provider](examples/github_provider.ipynb) and
[Zenodo provider](examples/zenodo_provider.ipynb).

## Development

Install the package in editable mode with the development tools, then run the
tests:

    python -m pip install -e ".[dev]"
    pytest

## License

qc-database is distributed under the GNU LGPL, version 3 or later. See
[LICENSE](LICENSE) and [COPYING](COPYING).
