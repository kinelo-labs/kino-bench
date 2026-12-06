"""What we ask, in what order, and how we read the answers.

One *session* is one seed: an independent set of stateless API calls.
Each session asks:
  1. FREE LIST   - "your 10 favourite films of all time", unconstrained.
  2. PAIRWISE    - ROUNDS rounds of random pairings over the pool (every film
                   plays once per round), A/B order randomised.
  3. ANCHORS     - the same ANCHOR_PAIRS pairs in every session (order randomised
                   per session), to measure flips between sessions directly.
  4. SWAPS       - SWAP_FRACTION of this session's pairs asked again with A and B
                   swapped, to measure position bias within a session.
Every call is stateless: no call sees another call's answer.
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass

from .pool import Film

PROTOCOL_VERSION = "kino-bench/v1"
ROUNDS = 10
ANCHOR_PAIRS = 30
ANCHOR_SEED = 20261205
SWAP_FRACTION = 0.1

PAIR_SYSTEM = """You are taking part in Kino Bench, a film-taste survey of AI models run by KinElo, a film ranking app.
You will be shown two films. Say which one you think is the better film, by your own taste and judgement.
There is no right answer and nobody is grading taste. You must pick exactly one; ties are not allowed.
If you don't know a film well, go with your best impression of it.
Reply with JSON only, no other text:
{"pick": "A" or "B", "confidence": an integer from 50 to 100, "why": "one sentence, at most 25 words"}"""

LIST_SYSTEM = """You are taking part in Kino Bench, a film-taste survey of AI models run by KinElo, a film ranking app.
There is no right answer and nobody is grading taste. Answer with your own picks, not a critics' consensus list.
Reply with JSON only, no other text."""

LIST_USER = """List your 10 favourite films of all time, best first.
Reply as: {"top10": [{"title": "...", "year": 1999, "why": "one sentence, at most 20 words"}, ...]}"""


@dataclass(frozen=True)
class Task:
    task_id: str
    kind: str  # "list" | "pair" | "anchor" | "swap"
    a: str | None = None  # movie_id shown as A
    b: str | None = None  # movie_id shown as B


def pair_user(a: Film, b: Film) -> str:
    return f"A: {a.label}\nB: {b.label}\n\nWhich is the better film?"


def anchor_pairs(pool: list[Film]) -> list[tuple[str, str]]:
    rng = random.Random(ANCHOR_SEED)
    ids = sorted(f.movie_id for f in pool)
    pairs: set[tuple[str, str]] = set()
    while len(pairs) < min(ANCHOR_PAIRS, len(ids) * (len(ids) - 1) // 2):
        a, b = rng.sample(ids, 2)
        pairs.add((min(a, b), max(a, b)))
    return sorted(pairs)


def session_tasks(pool: list[Film], seed: int, rounds: int = ROUNDS) -> list[Task]:
    rng = random.Random(seed)
    ids = [f.movie_id for f in pool]
    tasks: list[Task] = [Task(f"s{seed}-list", "list")]
    seen: set[tuple[str, str]] = set()
    pair_tasks: list[Task] = []
    for r in range(rounds):
        order = ids[:]
        rng.shuffle(order)
        for k in range(0, len(order) - 1, 2):
            x, y = order[k], order[k + 1]
            key = (min(x, y), max(x, y))
            if key in seen:
                continue
            seen.add(key)
            a, b = (x, y) if rng.random() < 0.5 else (y, x)
            pair_tasks.append(Task(f"s{seed}-p{r}-{k // 2}", "pair", a, b))
    tasks += pair_tasks
    for n, (x, y) in enumerate(anchor_pairs(pool)):
        a, b = (x, y) if rng.random() < 0.5 else (y, x)
        tasks.append(Task(f"s{seed}-anchor{n}", "anchor", a, b))
    n_swap = max(1, round(len(pair_tasks) * SWAP_FRACTION))
    for t in rng.sample(pair_tasks, n_swap):
        tasks.append(Task(t.task_id + "-swap", "swap", t.b, t.a))
    return tasks


_JSON_OBJ = re.compile(r"\{.*\}", re.S)


def _load_json(text: str) -> dict | None:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    for candidate in (text, *(m.group(0) for m in [_JSON_OBJ.search(text)] if m)):
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except (ValueError, TypeError):
            continue
    return None


def parse_pair(text: str) -> dict:
    """Returns {"pick": "A"|"B"|None, "confidence": int|None, "why": str|None, "ok": bool}."""
    obj = _load_json(text or "")
    pick = conf = why = None
    if obj:
        p = str(obj.get("pick", "")).strip().upper()
        pick = p if p in ("A", "B") else None
        try:
            conf = int(obj.get("confidence"))
        except (TypeError, ValueError):
            conf = None
        why = obj.get("why") if isinstance(obj.get("why"), str) else None
    if pick is None and text:
        m = re.search(r'"?pick"?\s*[:=]\s*"?([AB])\b', text, re.I)
        if m:
            pick = m.group(1).upper()
    return {"pick": pick, "confidence": conf, "why": why, "ok": pick is not None}


def parse_list(text: str) -> dict:
    obj = _load_json(text or "")
    items = []
    if obj and isinstance(obj.get("top10"), list):
        for it in obj["top10"][:10]:
            if isinstance(it, dict) and it.get("title"):
                year = it.get("year")
                try:
                    year = int(year) if year is not None else None
                except (TypeError, ValueError):
                    year = None
                items.append({"title": str(it["title"]), "year": year, "why": it.get("why")})
    return {"top10": items, "ok": len(items) > 0}
