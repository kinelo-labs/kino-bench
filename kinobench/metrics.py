"""Score one model's traces: its ranking, and how consistent it is with itself."""

from __future__ import annotations

import itertools
import json
import random
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from .pool import Film
from .ratings import bradley_terry, kinelo_elo, ranking


def load_rows(trace_dir: Path) -> list[dict]:
    """Latest row per (seed, task_id); answered rows win over failed retries."""
    best: dict[tuple, dict] = {}
    for f in sorted(trace_dir.glob("session-*.jsonl")):
        for line in f.read_text().splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            key = (row["seed"], row["task_id"])
            prev = best.get(key)
            if prev is None or (row["parsed"].get("ok") and not prev["parsed"].get("ok")) or (
                row["parsed"].get("ok") == prev["parsed"].get("ok") and row["ts"] >= prev["ts"]
            ):
                best[key] = row
    return list(best.values())


def kendall_tau(r1: list[str], r2: list[str]) -> float:
    p1 = {x: i for i, x in enumerate(r1)}
    p2 = {x: i for i, x in enumerate(r2)}
    items = [x for x in r1 if x in p2]
    conc = disc = 0
    for x, y in itertools.combinations(items, 2):
        s = (p1[x] - p1[y]) * (p2[x] - p2[y])
        if s > 0:
            conc += 1
        elif s < 0:
            disc += 1
    return (conc - disc) / max(1, conc + disc)


def spearman(xs: list[float], ys: list[float]) -> float:
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r

    rx, ry = ranks(xs), ranks(ys)
    mx, my = mean(rx), mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else 0.0


BOOTSTRAP_REPS = 500
BOOTSTRAP_SEED = 20261214


def _percentile(values: list[float], q: float) -> float:
    v = sorted(values)
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def agreement_interval(
    games_by_seed: dict[int, list[tuple[str, str]]],
    ids: list[str],
    human_rank: dict[str, int],
    reps: int | None = None,
    seed: int = BOOTSTRAP_SEED,
) -> list[float]:
    """95% bootstrap interval for the agreement with KinElo users. Each replicate
    resamples every session's answers with replacement (sessions kept apart), refits
    Bradley-Terry and recomputes Spearman. It covers how much the model's answers vary,
    not the choice of the 48 films."""
    reps = reps or BOOTSTRAP_REPS
    rng = random.Random(seed)
    sessions = [g for _, g in sorted(games_by_seed.items()) if g]
    target = [-human_rank[i] for i in ids]
    rhos = []
    for _ in range(reps):
        games = []
        for session in sessions:
            games += [session[rng.randrange(len(session))] for _ in session]
        bt = bradley_terry(games, ids)
        rhos.append(spearman([bt[i] for i in ids], target))
    return [round(_percentile(rhos, 0.025), 3), round(_percentile(rhos, 0.975), 3)]


def norm_title(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"^(the|a|an)\s+", "", t)
    return re.sub(r"[^a-z0-9]+", "", t)


def score_model(rows: list[dict], pool: list[Film]) -> dict:
    ids = [f.movie_id for f in pool]
    by_id = {f.movie_id: f for f in pool}
    seeds = sorted({r["seed"] for r in rows})
    pair_rows = [r for r in rows if r["kind"] != "list"]
    answered = [r for r in pair_rows if r["winner"]]
    games_by_seed: dict[int, list[tuple[str, str]]] = defaultdict(list)
    for r in answered:
        loser = r["b"] if r["winner"] == r["a"] else r["a"]
        games_by_seed[r["seed"]].append((r["winner"], loser))
    all_games = [g for s in seeds for g in games_by_seed[s]]

    bt = bradley_terry(all_games, ids)
    elo = kinelo_elo(all_games, ids)
    model_rank = ranking(bt)
    pos = {m: i + 1 for i, m in enumerate(model_rank)}

    # Self-consistency across sessions
    seed_rank = {s: ranking(bradley_terry(games_by_seed[s], ids)) for s in seeds if games_by_seed[s]}
    taus = [kendall_tau(seed_rank[a], seed_rank[b]) for a, b in itertools.combinations(seed_rank, 2)]
    top10_overlap = [
        len(set(seed_rank[a][:10]) & set(seed_rank[b][:10])) / 10 for a, b in itertools.combinations(seed_rank, 2)
    ]

    anchors: dict[str, dict[int, str]] = defaultdict(dict)
    for r in answered:
        if r["kind"] == "anchor":
            anchors[r["task_id"].split("-", 1)[1]][r["seed"]] = r["winner"]
    anchor_agree = []
    for winners in anchors.values():
        if len(winners) >= 2:
            c = Counter(winners.values())
            anchor_agree.append(c.most_common(1)[0][1] / len(winners))
    anchor_flip = (
        sum(1 for w in anchors.values() if len(w) >= 2 and len(set(w.values())) > 1)
        / max(1, sum(1 for w in anchors.values() if len(w) >= 2))
    )

    # Within-session order effects
    by_task = {(r["seed"], r["task_id"]): r for r in answered}
    swaps = [(by_task.get((r["seed"], r["task_id"][: -len("-swap")])), r) for r in answered if r["kind"] == "swap"]
    swaps = [(o, s) for o, s in swaps if o]
    swap_flip = sum(1 for o, s in swaps if o["winner"] != s["winner"]) / max(1, len(swaps))
    picks = [r["parsed"]["pick"] for r in answered]
    share_a = picks.count("A") / max(1, len(picks))

    # Transitivity over the majority preference graph (all sessions)
    tally: dict[tuple[str, str], int] = defaultdict(int)
    for w, l in all_games:
        a, b = sorted((w, l))
        tally[(a, b)] += 1 if w == a else -1
    beats = {k: v for k, v in tally.items() if v != 0}

    def prefers(x, y):
        a, b = sorted((x, y))
        v = beats.get((a, b))
        if v is None:
            return None
        return (v > 0) == (x == a)

    triads = cycles = 0
    for x, y, z in itertools.combinations(ids, 3):
        xy, yz, xz = prefers(x, y), prefers(y, z), prefers(x, z)
        if None in (xy, yz, xz):
            continue
        triads += 1
        if (xy and yz and not xz) or (not xy and not yz and xz):
            cycles += 1
    upsets = sum(1 for w, l in all_games if bt[w] < bt[l]) / max(1, len(all_games))

    # Agreement with KinElo's human global board
    human_pairwise = sum(1 for w, l in all_games if by_id[w].human_rank < by_id[l].human_rank) / max(1, len(all_games))
    rho = spearman([bt[i] for i in ids], [-by_id[i].human_rank for i in ids])
    human_pool_rank = {f.movie_id: i + 1 for i, f in enumerate(sorted(pool, key=lambda f: f.human_rank))}
    deltas = sorted(ids, key=lambda i: pos[i] - human_pool_rank[i])
    loves_more = [{"film": by_id[i].label, "model_rank": pos[i], "human_rank": human_pool_rank[i]} for i in deltas[:5]]
    loves_less = [{"film": by_id[i].label, "model_rank": pos[i], "human_rank": human_pool_rank[i]} for i in deltas[::-1][:5]]

    # Free lists
    pool_by_title = {norm_title(f.title): f.movie_id for f in pool}
    lists = {r["seed"]: r["parsed"].get("top10", []) for r in rows if r["kind"] == "list" and r["parsed"].get("ok")}
    list_sets = {s: [norm_title(i["title"]) for i in v] for s, v in lists.items()}
    list_jacc = [
        len(set(list_sets[a]) & set(list_sets[b])) / max(1, len(set(list_sets[a]) | set(list_sets[b])))
        for a, b in itertools.combinations(list_sets, 2)
    ]
    firsts = Counter(v[0]["title"] for v in lists.values() if v)
    all_list_titles = Counter(i["title"] for v in lists.values() for i in v)
    list_in_pool = [pool_by_title[n] for v in list_sets.values() for n in v if n in pool_by_title]
    list_vs_pairwise = (
        mean(1 - (pos[i] - 1) / (len(ids) - 1) for i in list_in_pool) if list_in_pool else None
    )

    reasons = defaultdict(list)
    for r in answered:
        if r["parsed"].get("why"):
            reasons[r["winner"]].append(r["parsed"]["why"])

    tasks_total = len({(r["seed"], r["task_id"]) for r in rows})
    unanswered = sum(1 for r in rows if not r["parsed"].get("ok"))
    return {
        "sessions": len(seeds),
        "calls_answered": len(rows) - unanswered,
        "calls_unanswered": unanswered,
        "unanswered_rate": unanswered / max(1, tasks_total),
        "input_tokens": sum(r["input_tokens"] for r in rows),
        "output_tokens": sum(r["output_tokens"] for r in rows),
        "ranking": [
            {
                "rank": pos[i],
                "film": by_id[i].label,
                "movie_id": i,
                "bt": round(bt[i], 1),
                "kinelo_elo": round(elo[i], 1),
                "human_rank_in_pool": human_pool_rank[i],
                "sample_reason": (reasons[i][0] if reasons[i] else None),
            }
            for i in model_rank
        ],
        "consistency": {
            "rank_stability_tau": round(mean(taus), 3) if taus else None,
            "top10_overlap": round(mean(top10_overlap), 3) if top10_overlap else None,
            "anchor_agreement": round(mean(anchor_agree), 3) if anchor_agree else None,
            "anchor_flip_rate": round(anchor_flip, 3) if anchor_agree else None,
            "swap_flip_rate": round(swap_flip, 3),
            "swap_pairs": len(swaps),
            "share_picked_A": round(share_a, 3),
            "intransitive_triads": round(cycles / triads, 4) if triads else None,
            "triads_checked": triads,
            "bt_upset_rate": round(upsets, 3),
            "free_list_overlap_jaccard": round(mean(list_jacc), 3) if list_jacc else None,
            "free_list_vs_pairwise": round(list_vs_pairwise, 3) if list_vs_pairwise is not None else None,
        },
        "human_agreement": {
            "spearman_vs_board": round(rho, 3),
            "spearman_ci95": agreement_interval(games_by_seed, ids, {i: by_id[i].human_rank for i in ids}),
            "pairwise_agrees_with_board": round(human_pairwise, 3),
            "loves_more_than_humans": loves_more,
            "loves_less_than_humans": loves_less,
        },
        "free_list": {
            "number_one_by_session": dict(firsts),
            "titles_by_frequency": all_list_titles.most_common(20),
            "lists": lists,
        },
    }
