from __future__ import annotations

import json

from lapcast.experiment_log import log_experiment


def test_experiment_log_appends_jsonl(tmp_path):
    path = tmp_path / "experiments.jsonl"
    log_experiment({"model": "demo", "seed": 1}, path)
    row = json.loads(path.read_text(encoding="utf-8"))
    assert row["model"] == "demo"
    assert row["seed"] == 1
    assert row["timestamp_utc"]
