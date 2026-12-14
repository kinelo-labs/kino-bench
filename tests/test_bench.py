import json
import random

import pytest

from kinobench import metrics, protocol, report
from kinobench.metrics import agreement_interval, kendall_tau, load_rows, score_model, spearman
from kinobench.pool import build_pool, load_board
from kinobench.providers import make_provider
from kinobench.ratings import bradley_terry, expected_score, kinelo_elo, ranking
from kinobench.runner import run_session


@pytest.fixture(autouse=True)
def quick_bootstrap(monkeypatch):
    """Published results use 500 replicates; tests only need the code path."""
    monkeypatch.setattr(metrics, "BOOTSTRAP_REPS", 20)


@pytest.fixture(scope="module")
def pool():
    return build_pool(load_board())


def test_pool_spans_board_and_skips_recent_films(pool):
    assert len(pool) == 48
    assert all(f.year < 2025 for f in pool)
    ranks = [f.human_rank for f in pool]
    assert ranks == sorted(ranks)
    assert ranks[0] == 1 and ranks[-1] == 152


def test_schedule_is_deterministic_and_balanced(pool):
    t1 = protocol.session_tasks(pool, 7)
    t2 = protocol.session_tasks(pool, 7)
    assert t1 == t2
    pairs = [t for t in t1 if t.kind == "pair"]
    assert 200 <= len(pairs) <= 240
    assert len({(min(t.a, t.b), max(t.a, t.b)) for t in pairs}) == len(pairs)
    anchors_1 = {(min(t.a, t.b), max(t.a, t.b)) for t in t1 if t.kind == "anchor"}
    anchors_2 = {(min(t.a, t.b), max(t.a, t.b)) for t in protocol.session_tasks(pool, 8) if t.kind == "anchor"}
    assert anchors_1 == anchors_2 and len(anchors_1) == protocol.ANCHOR_PAIRS
    swaps = [t for t in t1 if t.kind == "swap"]
    orig = {t.task_id: t for t in pairs}
    for s in swaps:
        o = orig[s.task_id[: -len("-swap")]]
        assert (s.a, s.b) == (o.b, o.a)


@pytest.mark.parametrize(
    "text,pick",
    [
        ('{"pick": "B", "confidence": 70, "why": "x"}', "B"),
        ('```json\n{"pick":"a","confidence":60,"why":"y"}\n```', "A"),
        ('Sure! {"pick": "A", "confidence": 90, "why": "z"} hope that helps', "A"),
        ('"pick": "B"', "B"),
        ("I can't choose between these.", None),
    ],
)
def test_parse_pair(text, pick):
    assert protocol.parse_pair(text)["pick"] == pick


def test_kinelo_elo_matches_backend_formula():
    # Same numbers as EloPolicy.calculateNewRating in backend/api/src/lib/eloPolicy.ts
    assert expected_score(800, 800) == 0.5
    r = kinelo_elo([("a", "b")], ["a", "b"], replays=1)
    assert r["a"] == pytest.approx(816.0)
    assert r["b"] == pytest.approx(784.0)


def test_bradley_terry_recovers_order():
    rng = random.Random(1)
    true = {c: s for c, s in zip("abcdef", [3, 2, 1, 0, -1, -2])}
    games = []
    for _ in range(3000):
        x, y = rng.sample(list(true), 2)
        p = 1 / (1 + 10 ** ((true[y] - true[x]) / 2))
        games.append((x, y) if rng.random() < p else (y, x))
    assert ranking(bradley_terry(games, true)) == list("abcdef")


def test_agreement_interval_brackets_the_estimate():
    rng = random.Random(2)
    ids = list("abcdefgh")
    human_rank = {c: i + 1 for i, c in enumerate(ids)}
    games_by_seed = {}
    for seed in (1, 2, 3):
        games = []
        for _ in range(200):
            x, y = rng.sample(ids, 2)
            p = 1 / (1 + 10 ** ((human_rank[x] - human_rank[y]) / 4))
            games.append((x, y) if rng.random() < p else (y, x))
        games_by_seed[seed] = games
    bt = bradley_terry([g for s in (1, 2, 3) for g in games_by_seed[s]], ids)
    rho = spearman([bt[i] for i in ids], [-human_rank[i] for i in ids])
    lo, hi = agreement_interval(games_by_seed, ids, human_rank, reps=200)
    assert lo <= rho <= hi <= 1
    # Same seed, same interval: published numbers can be reproduced exactly.
    assert agreement_interval(games_by_seed, ids, human_rank, reps=200) == [lo, hi]


def test_rank_stats():
    assert kendall_tau(list("abcd"), list("abcd")) == 1
    assert kendall_tau(list("abcd"), list("dcba")) == -1
    assert spearman([1, 2, 3], [10, 20, 30]) == pytest.approx(1)


def test_end_to_end_with_mock_models(pool, tmp_path):
    for spec in ("mock:taste", "mock:chaos", "mock:abias"):
        p = make_provider(spec)
        for seed in (1, 2):
            run_session(p, spec, pool, seed, tmp_path, workers=4)
    res = report.build(tmp_path, pool)
    taste = res["models"]["mock:taste"]
    chaos = res["models"]["mock:chaos"]
    abias = res["models"]["mock:abias"]
    assert taste["human_agreement"]["spearman_vs_board"] > 0.8
    assert abs(chaos["human_agreement"]["spearman_vs_board"]) < 0.5
    assert taste["consistency"]["rank_stability_tau"] > chaos["consistency"]["rank_stability_tau"]
    assert abias["consistency"]["share_picked_A"] > 0.7
    assert abias["consistency"]["swap_flip_rate"] > taste["consistency"]["swap_flip_rate"]
    assert taste["consistency"]["intransitive_triads"] < chaos["consistency"]["intransitive_triads"]
    assert (tmp_path / "index.html").read_text().startswith("<!DOCTYPE html>")
    assert "mock:taste" in (tmp_path / "summary.md").read_text()


def test_resume_skips_answered_tasks(pool, tmp_path):
    p = make_provider("mock:taste")
    path = run_session(p, "mock:taste", pool, 1, tmp_path, limit=20)
    n = len(path.read_text().splitlines())
    run_session(p, "mock:taste", pool, 1, tmp_path, limit=20)
    assert len(path.read_text().splitlines()) == n
    rows = load_rows(path.parent)
    assert len(rows) == 20
    assert all(json.dumps(r) for r in rows)


def test_profiles_json_matches_results():
    import json
    from pathlib import Path

    from kinobench.site import profiles

    rd = Path(__file__).resolve().parent.parent / "results" / "launch"
    results = json.loads((rd / "results.json").read_text())
    data = profiles(results, rd)
    assert data["version"] == 1
    assert len(data["models"]) == len(results["models"])
    for m in data["models"]:
        ranks = [r["rank"] for r in m["ranking"]]
        assert ranks == sorted(ranks) and len(ranks) == len(results["pool"])
        assert all(r["movieId"] and r["usersRank"] >= 1 for r in m["ranking"])
        # The apps show the quote on this film's page as the model's review.
        if m["quote"]:
            assert m["quoteMovieId"] in [r["movieId"] for r in m["ranking"][:3]]


def test_site_handles_a_single_session_model():
    import copy
    import json
    from pathlib import Path

    from kinobench.site import profiles, render

    rd = Path(__file__).resolve().parent.parent / "results" / "launch"
    results = copy.deepcopy(json.loads((rd / "results.json").read_text()))
    for m in results["models"].values():
        m["consistency"]["rank_stability_tau"] = None
    assert "n/a" in render(results, rd)
    assert all(m["stability"] is None for m in profiles(results, rd)["models"])


def test_same_model_through_two_routes_is_refused():
    import pytest
    from kinobench.site import check_unique_slugs
    check_unique_slugs(["openrouter:openai/gpt-6.3-astra", "pi:deepseek/deepseek-v4.1-flash"])
    with pytest.raises(ValueError):
        check_unique_slugs(["pi:openrouter/openai/gpt-6.1-terra", "openrouter:openai/gpt-6.1-terra"])


def test_methods_page_shows_the_real_prompts_runs_and_intervals():
    import json
    from pathlib import Path

    from kinobench.site import render, render_methods

    rd = Path(__file__).resolve().parent.parent / "results" / "launch"
    results = json.loads((rd / "results.json").read_text())
    page = render_methods(results, rd)
    assert "Reply with JSON only" in page and protocol.PROTOCOL_VERSION in page
    assert all(spec in page for spec in results["models"])
    assert "@misc{kinobench" in page and "/tree/main/results/launch" in page
    # Every model's agreement interval reaches the bench page.
    bench = render(results, rd)
    for m in results["models"].values():
        lo, hi = m["human_agreement"]["spearman_ci95"]
        assert f"{lo:.2f} to {hi:.2f}" in bench
