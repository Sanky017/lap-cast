from __future__ import annotations

import numpy as np

from lapcast.dataset import make_examples
from lapcast.synthetic import generate_synthetic_race


def test_multistep_examples_are_race_grouped_and_synthetic_labelled():
    races = []
    for race_id in range(1, 4):
        race = generate_synthetic_race(race_id=race_id, drivers=2, total_laps=20)
        races.append({
            "session": race.session, "laps": race.laps, "stints": race.stints,
            "weather": race.weather, "race_control": race.race_control,
            "is_synthetic": True,
        })
    x, y, meta = make_examples(races, horizon=3, include_control=True)
    assert len(x) == len(y) == len(meta)
    assert y.shape[1] == 3
    assert meta["race_id"].nunique() == 3
    assert meta["is_synthetic"].all()
    assert np.isfinite(y).all()
