"""Command line.

  python -m kinobench pool                       # (re)build data/pool_v1.json
  python -m kinobench estimate --model anthropic:claude-opus-5-5
  python -m kinobench run --model anthropic:claude-opus-5-5 --seeds 1 2 3
  python -m kinobench report
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import protocol, report
from .pool import DATA_DIR, build_pool, load_board, load_pool, save_pool
from .providers import make_provider
from .runner import run_session

POOL_FILE = DATA_DIR / "pool_v1.json"


def _pool() -> list:
    if not POOL_FILE.exists():
        save_pool(build_pool(load_board()), POOL_FILE)
    return load_pool(POOL_FILE)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="kinobench")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pool")

    est = sub.add_parser("estimate", help="calls and rough cost before spending anything")
    est.add_argument("--model", required=True)
    est.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    est.add_argument("--in-tokens", type=int, default=260, help="average input tokens per call")
    est.add_argument("--out-tokens", type=int, default=400, help="average output tokens per call, thinking included")

    run = sub.add_parser("run")
    run.add_argument("--model", required=True, help="provider:model, e.g. anthropic:claude-opus-5-5")
    run.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    run.add_argument("--effort", default=None, help="provider effort/thinking level; default = provider default")
    run.add_argument("--max-tokens", type=int, default=4000)
    run.add_argument("--workers", type=int, default=8)
    run.add_argument("--limit", type=int, default=None, help="only the first N tasks per session (smoke test)")
    run.add_argument("--out", type=Path, default=Path("runs/latest"))

    site = sub.add_parser("site", help="render the kinelo.app/bench page")
    site.add_argument("--results", type=Path, required=True)
    site.add_argument("--out", type=Path, default=Path("../../website/bench.html"))

    rep = sub.add_parser("report")
    rep.add_argument("--out", type=Path, default=Path("runs/latest"))

    a = ap.parse_args(argv)
    if a.cmd == "pool":
        pool = build_pool(load_board())
        save_pool(pool, POOL_FILE)
        print(f"{len(pool)} films -> {POOL_FILE}")
    elif a.cmd == "estimate":
        pool = _pool()
        n = sum(len(protocol.session_tasks(pool, s)) for s in a.seeds)
        tin, tout = n * a.in_tokens, n * a.out_tokens
        cost = report.cost_usd(a.model, tin, tout)
        print(json.dumps({"calls": n, "input_tokens": tin, "output_tokens": tout, "cost_usd": cost}, indent=2))
    elif a.cmd == "run":
        pool = _pool()
        provider = make_provider(a.model, effort=a.effort, max_tokens=a.max_tokens)
        for seed in a.seeds:
            p = run_session(provider, a.model, pool, seed, a.out, workers=a.workers, limit=a.limit)
            print(f"trace: {p}")
        report.build(a.out, pool)
        print(f"report: {a.out / 'summary.md'}")
    elif a.cmd == "site":
        from .site import build_site

        print(build_site(a.results, a.out))
    elif a.cmd == "report":
        report.build(a.out, _pool())
        print((a.out / "summary.md").read_text())
