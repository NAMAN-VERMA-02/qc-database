# qc-database

## About

qc-database is a package that provides a common Python interface for accessing
scientific datasets hosted on GitHub or Zenodo. Each dataset is declared as a
table in a TOML file. When a package requests files, qc-database fetches them,
verifies their checksums, and caches them. The package can then reuse the cached
files offline.

It is designed for QC-Devs packages that need external data sources.

## Installation

qc-database requires Python 3.11 or later. From the root of a local checkout, run:

    python -m pip install .

## Examples

See the [example notebooks](examples/) for walkthroughs.
