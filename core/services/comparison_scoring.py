"""
Comparison Scoring Service

Deterministic, transparent heuristic for ranking products within a
same-category comparison (spec section 18). NOT a machine-learned
ranking — this is intentionally simple and explainable, and is meant to
be swappable for a real ranking model later without changing the API
shape (see core/services/ranking_service.py for the equivalent AI
Advisor scoring path, which follows the same philosophy).

Key design point: not every numeric spec is "higher is better". Weight,
response time, and TDP are specs where LOWER is generally the more
desirable value; RAM, storage, battery capacity, and camera resolution
are specs where HIGHER is better. Blindly summing raw magnitudes
(ignoring this) previously made the /winner endpoint's score
meaningless across mixed spec sets. This module fixes that by
classifying each numeric spec key's direction before scoring.
"""
from __future__ import annotations

import re

# Spec keys (or key substrings) where a LOWER numeric value is better.
# Matched by substring so this generalizes across categories without
# needing every category's exact key spelled out (e.g. "weight_kg" and
# "weight_g" both match "weight").
LOWER_IS_BETTER_HINTS = (
    "weight",
    "response_time",
    "tdp",
    "latency",
    "thickness",
)

# Spec keys where direction is not meaningful for scoring at all (identifiers,
# free text, or booleans/enums that aren't inherently better/worse).
NOT_SCORABLE_HINTS = (
    "socket", "chipset", "type", "form_factor", "connectivity", "interface",
    "panel_type", "hdr", "modular", "layout", "side_panel", "resolution",
)


def _direction_for_key(spec_key: str) -> str:
    """Return 'higher', 'lower', or 'skip' for a given spec key."""
    key_lower = spec_key.lower()
    if any(hint in key_lower for hint in NOT_SCORABLE_HINTS):
        return "skip"
    if any(hint in key_lower for hint in LOWER_IS_BETTER_HINTS):
        return "lower"
    return "higher"


def _extract_numeric(value: str) -> float | None:
    """Pull the first numeric token out of a spec value string.

    Handles values like "16GB", "1TB", "144Hz", "3.5" — returns None for
    non-numeric text (e.g. "Intel Core i7-13700H", "Yes").
    """
    if value is None:
        return None
    match = re.search(r"-?\d+(\.\d+)?", str(value))
    if match is None:
        return None
    try:
        return float(match.group())
    except ValueError:
        return None


def score_product_specs(specs: dict[str, str]) -> tuple[float, int]:
    """Compute a normalized 0-1 spec desirability score for one product's
    specs dict, plus the count of specs that actually contributed.

    Each contributing spec is normalized to a 0-1 scale using a fixed
    reference ceiling per direction so specs with very different units
    (GB vs Hz vs hours) don't dominate one another disproportionately,
    then averaged. This is a heuristic, not a scientific model — see
    module docstring.
    """
    REFERENCE_CEILING = 100.0  # generic normalization ceiling for "higher is better" specs
    LOWER_REFERENCE = 10.0     # generic ceiling for "lower is better" specs (e.g. kg, ms)

    total = 0.0
    count = 0
    for key, value in specs.items():
        direction = _direction_for_key(key)
        if direction == "skip":
            continue
        numeric = _extract_numeric(value)
        if numeric is None:
            continue

        if direction == "higher":
            normalized = min(numeric / REFERENCE_CEILING, 1.0)
        else:  # lower is better — invert so smaller raw values score higher
            normalized = min(LOWER_REFERENCE / numeric, 1.0) if numeric > 0 else 1.0

        total += normalized
        count += 1

    if count == 0:
        return 0.0, 0
    return total / count, count


def score_price(price: float, reference_price: float = 100_000.0) -> float:
    """Lower price scores higher, normalized against a reference price."""
    if price <= 0:
        return 1.0
    return min(reference_price / price, 1.0)
