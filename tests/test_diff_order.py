from __future__ import annotations

import random
import unittest

from reqtable.core import CsvTable, _ordered_diff_ids


def _reference_ordered_diff_ids(old: CsvTable, new: CsvTable) -> list[str]:
    result = list(new.ids)
    old_positions = {value: index for index, value in enumerate(old.ids)}
    removed = [value for value in old.ids if value not in new.by_id]
    for removed_id in removed:
        following = next(
            (
                value
                for value in old.ids[old_positions[removed_id] + 1 :]
                if value in result
            ),
            None,
        )
        if following is None:
            result.append(removed_id)
        else:
            result.insert(result.index(following), removed_id)
    return result


def _table(ids: list[str]) -> CsvTable:
    rows = [{"ID": value} for value in ids]
    return CsvTable(
        label="t",
        filename="t.csv",
        headers=["ID"],
        rows=rows,
        ids=list(ids),
        by_id=dict(zip(ids, rows)),
    )


class OrderedDiffIdsTests(unittest.TestCase):
    def test_matches_reference_on_random_inputs(self) -> None:
        for seed in range(500):
            rng = random.Random(seed)
            old_ids = [f"R{i}" for i in range(rng.randint(0, 40))]
            new_ids = [v for v in old_ids if rng.random() < 0.6]
            if rng.random() < 0.5:
                rng.shuffle(new_ids)
            for i in range(rng.randint(0, 10)):
                new_ids.insert(rng.randint(0, len(new_ids)), f"N{i}")
            old, new = _table(old_ids), _table(new_ids)
            with self.subTest(seed=seed):
                self.assertEqual(
                    _ordered_diff_ids(old, new),
                    _reference_ordered_diff_ids(old, new),
                )


if __name__ == "__main__":
    unittest.main()
