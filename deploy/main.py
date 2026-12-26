"""LapCast server entrypoint.

Embarko (and any PaaS) runs this file: it reads PORT, binds 0.0.0.0, and keeps
debug off. Cache and artifacts live under DATA_DIR when it is provided so they
survive a redeploy.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Persistent location for the OpenF1 cache when the host provides DATA_DIR.
_data_dir = Path(os.environ.get("DATA_DIR", str(BASE_DIR / "data")))
os.environ.setdefault("LAPCAST_CACHE_DIR", str(_data_dir / "openf1"))

# Serve a model artifact if one was shipped or mounted; otherwise the API falls
# back to the transparent, uncalibrated persistence predictor and says so.
os.environ.setdefault("LAPCAST_MODEL_PATH", str(BASE_DIR / "artifacts" / "persistence.pkl"))

import uvicorn  # noqa: E402

from lapcast.api import app  # noqa: E402

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
