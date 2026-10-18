import json

from tau2.domains.retail.utils import RETAIL_DATA_DIR

from agentpass.subsets import retail_subset


def test_retail_subset_is_fixed_and_held_out() -> None:
    a = retail_subset("test", 30, 20261018)
    assert a == retail_subset("test", 30, 20261018)  # deterministic
    assert len(set(a)) == 30
    splits = json.loads((RETAIL_DATA_DIR / "split_tasks.json").read_text())
    assert set(a) <= set(splits["test"]) and not set(a) & set(splits["train"])
    assert a != retail_subset("test", 30, 1)
