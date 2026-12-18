# KO overlay: cost of the KO setText wrapper (10,000 calls per case; numbers go to reports/display_core.md).
from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_display_support as support  # noqa: E402

from PySide6 import QtWidgets  # noqa: E402


def setUpModule():
    support.activate()


def tearDownModule():
    support.deactivate()


CALLS = 10_000


def measure(setter, label, texts) -> float:
    """Microseconds per call; QLabel ignores an unchanged text, so two texts alternate."""
    first, second = texts
    for _ in range(200):
        setter(label, first)
        setter(label, second)
    start = time.perf_counter()
    for index in range(CALLS // 2):
        setter(label, first)
        setter(label, second)
    return (time.perf_counter() - start) / CALLS * 1e6


class SetTextCostTest(unittest.TestCase):
    def test_ko_set_text_wrapper_cost(self):
        state = support.ko_display()
        display = state["display"]
        name = support.official_name("character")
        other = next(n for n in sorted(state["excluded"]) if n != name and len(n) >= 2 and display.tr(n) != n)
        catalog = state["catalog"]
        ui = (catalog.render("common.cancel"), catalog.render("common.save"))
        cases = {
            "Korean UI text (no CJK)": ui,
            "Chinese game name": (name, other),
            "mixed line": (f"{name} · Lv.90 · 4/5", f"{other} · Lv.80 · 2/5"),
        }
        qt = display._original(QtWidgets.QLabel, "setText")
        ko = display._wrappers[(QtWidgets.QLabel, "setText")]
        chain = QtWidgets.QLabel.setText
        label = QtWidgets.QLabel()
        rows = []
        for case, texts in cases.items():
            qt_cost = measure(qt, label, texts)
            ko_cost = measure(ko, label, texts)
            chain_cost = measure(chain, label, texts)
            rows.append((case, qt_cost, ko_cost, chain_cost))
        print(f"\nQLabel.setText, {CALLS} calls per case (microseconds per call)")
        print("case | Qt original | KO wrapper -> Qt | upstream -> KO -> Qt (app) | KO overhead")
        for case, qt_cost, ko_cost, chain_cost in rows:
            print(f"{case} | {qt_cost:.2f} | {ko_cost:.2f} | {chain_cost:.2f} | {ko_cost - qt_cost:+.2f}")
        for case, qt_cost, ko_cost, _chain in rows:
            # Generous bound so a busy machine does not flake: the wrapper must stay in the microsecond range.
            self.assertLess(ko_cost - qt_cost, 25.0, case)


if __name__ == "__main__":
    unittest.main()
