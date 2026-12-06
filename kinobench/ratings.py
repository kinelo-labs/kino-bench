"""Turn pairwise picks into rankings.

Two scorers:
- KinElo Elo: the exact update KinElo uses (backend/api/src/lib/eloPolicy.ts,
  start 800, K 32). Elo depends on the order games are played, so we replay the
  picks in many shuffled orders and average. This is the "what would KinElo show"
  number.
- Bradley-Terry: order-free maximum likelihood strength. This is the score used
  for every consistency metric, because it doesn't move with replay order.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from collections.abc import Iterable

DEFAULT_ELO = 800.0
DEFAULT_K = 32.0

Game = tuple[str, str]  # (winner_id, loser_id)


def expected_score(player: float, opponent: float) -> float:
    return 1 / (1 + math.pow(10, (opponent - player) / 400))


def kinelo_elo(games: list[Game], ids: Iterable[str], replays: int = 50, seed: int = 0) -> dict[str, float]:
    ids = list(ids)
    rng = random.Random(seed)
    totals = {i: 0.0 for i in ids}
    order = list(games)
    for _ in range(max(1, replays)):
        rng.shuffle(order)
        r = {i: DEFAULT_ELO for i in ids}
        for w, l in order:
            ew = expected_score(r[w], r[l])
            el = expected_score(r[l], r[w])
            r[w] = r[w] + DEFAULT_K * (1 - ew)
            r[l] = r[l] + DEFAULT_K * (0 - el)
        for i in ids:
            totals[i] += r[i]
    return {i: totals[i] / max(1, replays) for i in ids}


def bradley_terry(games: list[Game], ids: Iterable[str], iters: int = 500, prior: float = 0.5) -> dict[str, float]:
    """MM algorithm (Hunter 2004) with a small prior: every film gets `prior` virtual
    wins and losses against a neutral film, so a film that won every game stays finite.
    Returns log-strengths centred on 0, scaled to Elo points (400/ln10) for readability."""
    ids = list(ids)
    wins: dict[str, float] = defaultdict(float)
    n_ij: dict[tuple[str, str], float] = defaultdict(float)
    for w, l in games:
        wins[w] += 1
        a, b = (w, l) if w < l else (l, w)
        n_ij[(a, b)] += 1
    neighbours: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for (a, b), n in n_ij.items():
        neighbours[a].append((b, n))
        neighbours[b].append((a, n))
    p = {i: 1.0 for i in ids}
    for _ in range(iters):
        new = {}
        for i in ids:
            denom = sum(n / (p[i] + p[j]) for j, n in neighbours[i])
            denom += 2 * prior / (p[i] + 1.0)  # virtual games vs a strength-1 film
            new[i] = (wins[i] + prior) / denom if denom > 0 else p[i]
        # normalise geometric mean to 1
        g = math.exp(sum(math.log(v) for v in new.values()) / len(new))
        new = {i: v / g for i, v in new.items()}
        delta = max(abs(math.log(new[i]) - math.log(p[i])) for i in ids)
        p = new
        if delta < 1e-9:
            break
    scale = 400 / math.log(10)
    return {i: scale * math.log(p[i]) for i in ids}


def ranking(scores: dict[str, float]) -> list[str]:
    return sorted(scores, key=lambda i: (-scores[i], i))
