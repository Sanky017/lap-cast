"""Small, environment-driven configuration; process environment wins over .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    api_base_url: str = "https://api.openf1.org/v1"
    cache_dir: Path = Path("data/cache/openf1")
    model_path: Path = Path("artifacts/hist_gradient_boosting.pkl")
    request_timeout_seconds: float = 20.0
    max_retries: int = 4
    backoff_seconds: float = 1.0
    polite_delay_seconds: float = 0.25
    lag_count: int = 5
    random_seed: int = 42

    @classmethod
    def from_env(cls, env_file: Path | str = Path(".env")) -> "Settings":
        """Load optional dotenv values without overriding already-set environment values."""
        load_dotenv(dotenv_path=Path(env_file), override=False)
        return cls(
            api_base_url=os.getenv("LAPCAST_API_BASE_URL", cls.api_base_url),
            cache_dir=Path(os.getenv("LAPCAST_CACHE_DIR", str(cls.cache_dir))),
            model_path=Path(os.getenv("LAPCAST_MODEL_PATH", str(cls.model_path))),
            request_timeout_seconds=float(
                os.getenv("LAPCAST_REQUEST_TIMEOUT_SECONDS", str(cls.request_timeout_seconds))
            ),
            max_retries=max(0, int(os.getenv("LAPCAST_MAX_RETRIES", str(cls.max_retries)))),
            backoff_seconds=max(0.0, float(os.getenv("LAPCAST_BACKOFF_SECONDS", str(cls.backoff_seconds)))),
            polite_delay_seconds=max(
                0.0, float(os.getenv("LAPCAST_POLITE_DELAY_SECONDS", str(cls.polite_delay_seconds)))
            ),
            lag_count=max(1, int(os.getenv("LAPCAST_LAG_COUNT", str(cls.lag_count)))),
            random_seed=int(os.getenv("LAPCAST_RANDOM_SEED", str(cls.random_seed))),
        )
