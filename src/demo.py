"""Demo mode: render the bundled sample snapshot without touching the network.

The sample is a real snapshot captured from Yahoo Finance during the build
(see ``data/README.md`` for the capture timestamp), not fabricated prices —
``--demo`` exists so the dashboard can be run and reviewed when Yahoo is
rate-limiting the network, which it does regularly from shared IPs.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

SAMPLE_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_snapshot.csv"


def load_sample() -> pd.DataFrame:
    """Load the bundled sample snapshot, sorted the way live data is."""
    df = pd.read_csv(SAMPLE_PATH)
    return df.sort_values(
        "Change %", ascending=False, na_position="last"
    ).reset_index(drop=True)
