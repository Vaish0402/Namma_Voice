# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
"""Guards the Basic-mode understanding accuracy against regressions (see benchmarks/)."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "run_benchmark", Path(__file__).resolve().parent.parent / "benchmarks" / "run_benchmark.py"
)
bench = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bench)


def test_basic_mode_accuracy_does_not_regress():
    results = bench.run(bench.load(), use_ai=False)
    summary = bench.summarise(results)
    assert summary["correct"] / summary["total"] >= 0.90
    ok, n = summary["by_kind"]["category"]
    assert ok / n >= 0.90
    # Mumbles must never be guessed into a category.
    assert all(r["ok"] for r in results if r["expect"] == "noise")


def test_dataset_is_well_formed():
    items = bench.load()
    allowed = {"pothole", "garbage", "streetlight", "water_leak", "sewage", "ambiguous", "unsupported", "noise"}
    assert len(items) >= 50
    assert all(i["expect"] in allowed and i["lang"] in bench.LOCALES for i in items)
    assert {"en", "kn", "hi", "mixed"} <= {i["lang"] for i in items}
