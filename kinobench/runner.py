"""Run sessions for one model and write every call to a JSONL trace.

Traces are append-only and resumable: rerunning the same command skips tasks
that already have a parsed answer, so a crash or a 429 storm costs nothing.
"""

from __future__ import annotations

import hashlib
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from . import protocol
from .pool import Film
from .providers import MockProvider, Provider


def model_slug(spec: str) -> str:
    return spec.replace(":", "__").replace("/", "_")


def trace_path(out_dir: Path, spec: str, seed: int) -> Path:
    return out_dir / "traces" / model_slug(spec) / f"session-{seed}.jsonl"


def _done_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    done = set()
    for line in path.read_text().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("parsed", {}).get("ok"):
            done.add(row["task_id"])
    return done


def run_session(
    provider: Provider,
    spec: str,
    pool: list[Film],
    seed: int,
    out_dir: Path,
    workers: int = 8,
    max_attempts: int = 3,
    limit: int | None = None,
) -> Path:
    MockProvider.register_pool(pool)
    by_id = {f.movie_id: f for f in pool}
    path = trace_path(out_dir, spec, seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    tasks = protocol.session_tasks(pool, seed)
    if limit:
        tasks = tasks[:limit]
    done = _done_ids(path)
    todo = [t for t in tasks if t.task_id not in done]
    lock = threading.Lock()
    sys_hash = {
        "list": hashlib.sha256(protocol.LIST_SYSTEM.encode()).hexdigest()[:12],
        "pair": hashlib.sha256(protocol.PAIR_SYSTEM.encode()).hexdigest()[:12],
    }

    def one(task: protocol.Task) -> dict:
        if task.kind == "list":
            system, user = protocol.LIST_SYSTEM, protocol.LIST_USER
        else:
            system, user = protocol.PAIR_SYSTEM, protocol.pair_user(by_id[task.a], by_id[task.b])
        row: dict = {}
        for attempt in range(1, max_attempts + 1):
            t0 = time.time()
            try:
                reply = provider.complete(system, user)
                err = None
            except Exception as e:  # provider SDKs already retry transient errors
                reply, err = None, f"{type(e).__name__}: {e}"[:500]
            parsed = (
                protocol.parse_list(reply.text) if reply and task.kind == "list"
                else protocol.parse_pair(reply.text) if reply
                else {"ok": False}
            )
            row = {
                "protocol": protocol.PROTOCOL_VERSION,
                "model": spec,
                "settings": provider.settings(),
                "seed": seed,
                "task_id": task.task_id,
                "kind": task.kind,
                "a": task.a,
                "b": task.b,
                "a_title": by_id[task.a].label if task.a else None,
                "b_title": by_id[task.b].label if task.b else None,
                "system_sha": sys_hash["list" if task.kind == "list" else "pair"],
                "user": user,
                "response": reply.text if reply else None,
                "error": err,
                "parsed": parsed,
                "winner": (task.a if parsed.get("pick") == "A" else task.b if parsed.get("pick") == "B" else None)
                if task.kind != "list" else None,
                "input_tokens": reply.input_tokens if reply else 0,
                "output_tokens": reply.output_tokens if reply else 0,
                "stop_reason": reply.stop_reason if reply else None,
                "served_model": reply.raw_model if reply else None,
                "extra": reply.extra if reply and reply.extra else None,
                "attempt": attempt,
                "latency_s": round(time.time() - t0, 3),
                "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            with lock, path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            if parsed.get("ok"):
                break
            time.sleep(min(30, 2**attempt))
        return row

    ok = fail = 0
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futures = [ex.submit(one, t) for t in todo]
        for n, fut in enumerate(as_completed(futures), 1):
            row = fut.result()
            if row.get("parsed", {}).get("ok"):
                ok += 1
            else:
                fail += 1
            if n % 25 == 0 or n == len(futures):
                print(f"  {spec} seed {seed}: {n}/{len(futures)} done, {fail} unparsed", file=sys.stderr)
    return path
