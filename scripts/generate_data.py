"""Regenerate the synthetic household dataset (data/households.csv).

Seeded and deterministic. Synthetic only - it imitates the shape of
the sizing problem for offline evaluation, it is not survey data.

Run:  python scripts/generate_data.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from solar_sizing_estimator.config import get_settings  # noqa: E402
from solar_sizing_estimator.data import generate_households  # noqa: E402


def main() -> int:
    settings = get_settings()
    rows = generate_households(count=200, seed=settings.random_seed)
    out = Path(__file__).resolve().parents[1] / "data" / "households.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} synthetic households to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
