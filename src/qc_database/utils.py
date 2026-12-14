"""Utilities shared by the dataset registry and providers."""

from unicodedata import normalize


def normalize_and_casefold_string(text: str) -> str:
    """Normalize and case-fold a string for case-insensitive comparison.

    Parameters
    ----------
    text : str
        Dataset name or path to compare.

    Returns
    -------
    str
        Comparison key obtained by applying Unicode NFD normalization before
        and after case folding.
    """
    return normalize("NFD", normalize("NFD", text).casefold())
