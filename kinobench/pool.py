"""The fixed film pool every model is asked about.

The pool is drawn from a frozen snapshot of KinElo's public global board, so the
"human" ranking we compare against is fixed for a bench version. Films released
after POOL_RELEASE_CUTOFF are left out because most models' training data ends
before them, and a model can't have taste about a film it has never heard of.
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_BOARD = DATA_DIR / "global_board_2026-12-05.tsv"
POOL_RELEASE_CUTOFF = "2025-01-01"
DEFAULT_POOL_SIZE = 48


@dataclass(frozen=True)
class Film:
    movie_id: str
    title: str
    year: int
    human_rank: int  # rank on the KinElo global board snapshot (1 = best)
    human_score: float  # 1-10 global score on that snapshot

    @property
    def label(self) -> str:
        return f"{self.title} ({self.year})"


def load_board(path: Path = DEFAULT_BOARD) -> list[Film]:
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    return [
        Film(
            movie_id=r["movie_id"],
            title=r["title"],
            year=int(r["release_date"][:4]),
            human_rank=int(r["rank"]),
            human_score=float(r["global_score"]),
        )
        for r in rows
    ]


def build_pool(
    board: list[Film],
    size: int = DEFAULT_POOL_SIZE,
    release_cutoff: str = POOL_RELEASE_CUTOFF,
) -> list[Film]:
    """Evenly spaced films across the whole board, so the pool spans loved to disliked."""
    cutoff_year = int(release_cutoff[:4])
    eligible = [f for f in board if f.year < cutoff_year]
    eligible.sort(key=lambda f: f.human_rank)
    if size >= len(eligible):
        return eligible
    step = (len(eligible) - 1) / (size - 1)
    picked = [eligible[round(i * step)] for i in range(size)]
    assert len({f.movie_id for f in picked}) == size
    return picked


def save_pool(pool: list[Film], path: Path) -> None:
    path.write_text(json.dumps([asdict(f) for f in pool], indent=2, ensure_ascii=False) + "\n")


def load_pool(path: Path) -> list[Film]:
    return [Film(**row) for row in json.loads(path.read_text())]
