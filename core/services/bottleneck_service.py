"""
Bottleneck Detection Service (spec section 20)

A transparent, deterministic heuristic — NOT a scientifically accurate
performance model. It estimates whether a CPU or GPU is likely to be the
limiting factor for a build at a given resolution/workload, based on a
simple relative-tier comparison. This is intentionally simple so the
reasoning is inspectable; it is designed to be replaced or augmented by
a real ML/benchmark-data-driven model later without changing the API
shape (same philosophy as ranking_service.py / comparison_scoring.py).

Tier scale: 1 (entry) - 10 (flagship). Tiers are inferred from spec
strings (CPU family + generation, GPU model tier keywords) since the
seeded catalog doesn't carry benchmark scores. This is a heuristic
proxy, not a real performance number.
"""
from __future__ import annotations

import re

# CPU tier keywords, roughly ordered entry -> flagship. Matched by
# substring against the lowercased CPU spec string.
CPU_TIER_KEYWORDS: list[tuple[str, int]] = [
    ("i3", 3), ("ryzen 3", 3),
    ("i5", 5), ("ryzen 5", 5),
    ("i7", 7), ("ryzen 7", 7),
    ("i9", 9), ("ryzen 9", 9), ("threadripper", 10),
]

# GPU tier keywords. Matched by substring; more specific (higher-tier)
# entries are checked first so e.g. "rtx 4090" doesn't match "rtx 40" as
# a lower tier by accident (checked in the order below, first match wins).
GPU_TIER_KEYWORDS: list[tuple[str, int]] = [
    ("rtx 4090", 10), ("rtx 4080", 9), ("rtx 4070", 7), ("rtx 4060", 6), ("rtx 4050", 5),
    ("rtx 3090", 9), ("rtx 3080", 8), ("rtx 3070", 7), ("rtx 3060", 6), ("rtx 3050", 4),
    ("rtx 2080", 7), ("rtx 2070", 6), ("rtx 2060", 5),
    ("gtx 1660", 4), ("gtx 1650", 3), ("gtx 1060", 3),
    ("rx 7900", 9), ("rx 7800", 8), ("rx 7600", 5),
    ("rx 6800", 7), ("rx 6700", 6), ("rx 6600", 5),
    ("integrated", 1), ("iris", 1), ("uhd graphics", 1),
]

# Resolution -> relative GPU demand multiplier. Higher resolutions need
# more GPU horsepower relative to CPU to stay balanced.
RESOLUTION_GPU_DEMAND = {
    "1080p": 1.0,
    "1440p": 1.3,
    "4k": 1.7,
}

# Workload -> how CPU-bound vs GPU-bound the task tends to be. Values are
# illustrative weightings, not measured data.
WORKLOAD_CPU_WEIGHT = {
    "gaming": 0.4,
    "streaming": 0.6,     # encoding load adds CPU demand
    "video_editing": 0.7,
    "programming": 0.8,
    "general": 0.5,
}


def _match_tier(text: str, keyword_table: list[tuple[str, int]], default: int = 4) -> int:
    text_lower = text.lower()
    for keyword, tier in keyword_table:
        if keyword in text_lower:
            return tier
    return default


def detect_bottleneck(
    cpu_spec: str | None,
    gpu_spec: str | None,
    resolution: str = "1080p",
    workload: str = "gaming",
) -> dict:
    """Return a transparent bottleneck assessment.

    Returns a dict with:
      - cpu_tier, gpu_tier: inferred 1-10 tiers (heuristic, not benchmarked)
      - concern_level: "low" | "moderate" | "potential_cpu_limitation" | "potential_gpu_limitation"
      - explanation: human-readable reasoning behind the result
    """
    if not cpu_spec or not gpu_spec:
        return {
            "cpu_tier": None,
            "gpu_tier": None,
            "concern_level": "unknown",
            "explanation": "Select both a CPU and GPU to check for potential bottlenecks.",
        }

    cpu_tier = _match_tier(cpu_spec, CPU_TIER_KEYWORDS)
    gpu_tier = _match_tier(gpu_spec, GPU_TIER_KEYWORDS)

    resolution_key = re.sub(r"\s+", "", resolution.lower())
    gpu_demand_multiplier = RESOLUTION_GPU_DEMAND.get(resolution_key, 1.0)
    cpu_weight = WORKLOAD_CPU_WEIGHT.get(workload, 0.5)

    # Tier gap, then adjust the flagging threshold by context instead of
    # distorting the gap itself. This avoids two failure modes from earlier
    # iterations of this heuristic:
    #  1) A fixed absolute threshold with a multiplicative resolution factor
    #     over-flagged well-matched high-tier builds (e.g. i9-13900H + RTX
    #     4090 @ 4K, a textbook balanced flagship pairing, was flagged
    #     "potential_gpu_limitation" purely because tier * 1.7 grows with
    #     tier for ANY equal-tier pair, not because of a real imbalance).
    #  2) Subtracting a per-context "baseline gap" to correct (1) instead
    #     over-corrected in the other direction for CPU-heavy workloads,
    #     making an obviously mismatched i3 CPU + RTX 4090 pairing read as
    #     "reasonably matched" for programming.
    # Adjusting the threshold (how much raw gap is tolerated) rather than
    # the gap itself keeps a genuinely large gap flagged regardless of
    # context, while still requiring a somewhat larger gap to trigger a
    # flag at higher resolution / more GPU-bound workloads (where a modest
    # CPU-GPU tier difference is normal and not actually limiting).
    raw_gap = cpu_tier - gpu_tier  # positive => CPU stronger => GPU may be the limiter

    # Resolution shifts load toward the GPU, so a stronger CPU is expected
    # and shouldn't be flagged unless the gap is unusually large.
    gpu_threshold = 2.0 + (gpu_demand_multiplier - 1.0) * 4.0  # 1080p: 2.0, 1440p: 3.2, 4K: 4.8
    # A CPU-heavy workload (higher cpu_weight) expects the CPU to matter
    # more, so a weak CPU relative to the GPU should be flagged sooner.
    cpu_threshold = 2.0 + (0.5 - cpu_weight) * 4.0  # gaming(0.4): 2.4, programming(0.8): 0.8

    gpu_gap = raw_gap - gpu_threshold          # > 0 => GPU likely the limiter
    cpu_gap = (-raw_gap) - cpu_threshold       # > 0 => CPU likely the limiter

    # Margin below zero that still counts as "moderate" rather than "low" —
    # i.e. the pairing isn't flagged as a likely bottleneck, but it's close
    # enough to the threshold to be worth a soft mention.
    MODERATE_MARGIN = 1.5

    if gpu_gap > 0:
        concern_level = "potential_gpu_limitation"
        explanation = (
            f"Your CPU (tier {cpu_tier}/10) looks considerably stronger than your GPU "
            f"(tier {gpu_tier}/10) for {workload} at {resolution} — the GPU is likely to be "
            f"the limiting factor. Consider a higher-tier GPU or a lower resolution/settings."
        )
    elif cpu_gap > 0:
        concern_level = "potential_cpu_limitation"
        explanation = (
            f"Your GPU (tier {gpu_tier}/10) looks considerably stronger than your CPU "
            f"(tier {cpu_tier}/10) for {workload} — the CPU may hold back overall performance, "
            f"especially at lower resolutions or CPU-heavy workloads."
        )
    elif abs(gpu_gap) < MODERATE_MARGIN or abs(cpu_gap) < MODERATE_MARGIN:
        concern_level = "moderate"
        explanation = (
            f"CPU (tier {cpu_tier}/10) and GPU (tier {gpu_tier}/10) are reasonably matched "
            f"for {workload} at {resolution}, with a slight imbalance that's unlikely to be "
            f"a major issue in practice."
        )
    else:
        concern_level = "low"
        explanation = (
            f"CPU (tier {cpu_tier}/10) and GPU (tier {gpu_tier}/10) are well balanced for "
            f"{workload} at {resolution} — no significant bottleneck expected."
        )

    return {
        "cpu_tier": cpu_tier,
        "gpu_tier": gpu_tier,
        "concern_level": concern_level,
        "explanation": explanation,
    }
