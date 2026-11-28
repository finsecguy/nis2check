"""Shared check for a citation that was read in a named text."""

from __future__ import annotations


def read_evidence(
    mapping: dict,
    where: str,
    error: type[Exception],
    *,
    required: bool = False,
) -> tuple[str, str, bool | None]:
    """Read ``verified``, ``evidence_quote`` and ``checked_against``.

    ``verified: true`` needs a quote and the text it was read in.
    When ``required`` is true, the mapping must contain ``verified``.
    """
    if required and "verified" not in mapping:
        raise error(f"{where}: missing verified")
    verified = mapping.get("verified", None)
    if verified is not None and not isinstance(verified, bool):
        raise error(f"{where}: verified must be true or false")
    quote = " ".join(str(mapping.get("evidence_quote") or "").split())
    checked = " ".join(str(mapping.get("checked_against") or "").split())
    if verified is True and (not quote or not checked):
        raise error(f"{where}: verified true needs evidence_quote and checked_against")
    return quote, checked, verified
