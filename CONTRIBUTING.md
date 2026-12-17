# Contributing to qc-database

For help getting started, see the [QC-Devs contributing guide](https://github.com/theochem/.github/blob/main/CONTRIBUTING.md).

## Pull requests

Describe what changed, how you tested it, and anything users need to update.
In the PR template, select the largest release impact. Before approval, the
reviewer applies exactly one matching `release:` label.

| Label | When to use it |
| --- | --- |
| `release:major-breaking` | Users must change their code or inputs. |
| `release:minor-feature` | A new feature is backward compatible. |
| `release:patch-fix` | A compatible fix or an update to docs, tests, or internals. |
| `release:none` | Only CI or repository tooling changed. |
