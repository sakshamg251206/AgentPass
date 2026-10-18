"""Fixed, seeded task subsets."""

from __future__ import annotations

import json
import random

from tau2.domains.retail.utils import RETAIL_DATA_DIR


def retail_subset(split: str, n: int, seed: int) -> list[str]:
    """n task ids sampled (seeded, without replacement) from tau2's retail `split`, sorted."""
    splits = json.loads((RETAIL_DATA_DIR / "split_tasks.json").read_text())
    return sorted(random.Random(seed).sample(sorted(splits[split]), n))
