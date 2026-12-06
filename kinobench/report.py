"""Build results.json, a Markdown summary and a self-contained HTML leaderboard."""

from __future__ import annotations

import html
import itertools
import json
from datetime import datetime, timezone
from pathlib import Path

from . import protocol
from .metrics import kendall_tau, load_rows, score_model
from .pool import Film

PRICING = Path(__file__).resolve().parent.parent / "data" / "pricing.json"


def cost_usd(spec: str, tin: int, tout: int) -> float | None:
    prices = json.loads(PRICING.read_text()) if PRICING.exists() else {}
    p = prices.get(spec)
    if not p:
        return None
    return round(tin / 1e6 * p[0] + tout / 1e6 * p[1], 4)


def build(out_dir: Path, pool: list[Film]) -> dict:
    trace_root = out_dir / "traces"
    models = {}
    for d in sorted(p for p in trace_root.iterdir() if p.is_dir()):
        rows = load_rows(d)
        if not rows:
            continue
        spec = rows[0]["model"]
        s = score_model(rows, pool)
        s["model"] = spec
        s["settings"] = rows[0].get("settings")
        s["served_model"] = next((r["served_model"] for r in rows if r.get("served_model")), None)
        billed = [(r.get("extra") or {}).get("cost_usd") for r in rows]
        if billed and all(c is not None for c in billed):
            s["cost_usd"], s["cost_source"] = round(sum(billed), 4), "billed by provider"
        else:
            s["cost_usd"], s["cost_source"] = cost_usd(spec, s["input_tokens"], s["output_tokens"]), "list price"
        models[spec] = s
    cross = {}
    for a, b in itertools.combinations(models, 2):
        ra = [r["movie_id"] for r in models[a]["ranking"]]
        rb = [r["movie_id"] for r in models[b]["ranking"]]
        cross[f"{a} vs {b}"] = round(kendall_tau(ra, rb), 3)
    results = {
        "protocol": protocol.PROTOCOL_VERSION,
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "pool": [f.__dict__ for f in pool],
        "models": models,
        "model_vs_model_tau": cross,
    }
    (out_dir / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    (out_dir / "summary.md").write_text(markdown(results))
    (out_dir / "index.html").write_text(html_page(results))
    return results


def _fmt(v, pct=False):
    if v is None:
        return "n/a"
    if pct:
        return f"{v * 100:.1f}%" if 0 < v < 0.1 else f"{v * 100:.0f}%"
    return f"{v}"


def markdown(res: dict) -> str:
    out = [f"# Kino Bench results ({res['protocol']})", "", f"Generated {res['generated']}.", ""]
    out += [
        "| Model | #1 free pick | Pairwise #1 | Agrees with KinElo humans (Spearman) | Session stability (tau) | Flips when A/B swapped | Picks A | Intransitive triads | Cost |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for spec, m in res["models"].items():
        c, h = m["consistency"], m["human_agreement"]
        first = max(m["free_list"]["number_one_by_session"].items(), key=lambda kv: kv[1], default=("n/a", 0))[0]
        cost = f"${m['cost_usd']:.2f}" if m["cost_usd"] is not None else "n/a"
        out.append(
            f"| {spec} | {first} | {m['ranking'][0]['film']} | {h['spearman_vs_board']} | {_fmt(c['rank_stability_tau'])} "
            f"| {_fmt(c['swap_flip_rate'], True)} | {_fmt(c['share_picked_A'], True)} | {_fmt(c['intransitive_triads'], True)} | {cost} |"
        )
    for spec, m in res["models"].items():
        c = m["consistency"]
        out += ["", f"## {spec}", ""]
        out.append(
            f"{m['sessions']} sessions, {m['calls_answered']} answered calls, {m['calls_unanswered']} unanswered. "
            f"Tokens {m['input_tokens']:,} in / {m['output_tokens']:,} out."
        )
        out += ["", "Top 10 from head-to-heads:", ""]
        for r in m["ranking"][:10]:
            why = f" ({r['sample_reason']})" if r["sample_reason"] else ""
            out.append(f"{r['rank']}. {r['film']} (humans: #{r['human_rank_in_pool']}){why}")
        out += ["", "Free top 10 by session:", ""]
        for seed, items in m["free_list"]["lists"].items():
            out.append(f"- seed {seed}: " + ", ".join(i["title"] for i in items))
        out += ["", "Rates it higher than KinElo users do: " + ", ".join(
            f"{x['film']} (#{x['model_rank']} vs #{x['human_rank']})" for x in m["human_agreement"]["loves_more_than_humans"])]
        out += ["Rates it lower than KinElo users do: " + ", ".join(
            f"{x['film']} (#{x['model_rank']} vs #{x['human_rank']})" for x in m["human_agreement"]["loves_less_than_humans"])]
        out += ["", "Consistency: " + ", ".join(f"{k} {v}" for k, v in c.items())]
    if res["model_vs_model_tau"]:
        out += ["", "## Model vs model agreement (Kendall tau of rankings)", ""]
        out += [f"- {k}: {v}" for k, v in res["model_vs_model_tau"].items()]
    return "\n".join(out) + "\n"


def html_page(res: dict) -> str:
    e = html.escape
    cards = []
    for spec, m in res["models"].items():
        c, h = m["consistency"], m["human_agreement"]
        top = "".join(
            f"<li><span>{e(r['film'])}</span><small>humans #{r['human_rank_in_pool']}</small></li>" for r in m["ranking"][:10]
        )
        free = next(iter(m["free_list"]["lists"].values()), [])
        free_html = "".join(f"<li>{e(i['title'])}</li>" for i in free)
        stats = [
            ("Agrees with KinElo users", f"{h['spearman_vs_board']}", "Spearman rank correlation with the human global board"),
            ("Same ranking next session", _fmt(c["rank_stability_tau"]), "Kendall tau between sessions (1 = identical)"),
            ("Changes its mind when A/B swap", _fmt(c["swap_flip_rate"], True), "Same pair, order swapped, different winner"),
            ("Picks the first film", _fmt(c["share_picked_A"], True), "50% means no position bias"),
            ("Rock-paper-scissors loops", _fmt(c["intransitive_triads"], True), "A beats B, B beats C, C beats A"),
        ]
        stat_html = "".join(f"<div class=stat title='{e(t)}'><b>{e(v)}</b><span>{e(k)}</span></div>" for k, v, t in stats)
        cards.append(
            f"<section class=card><h2>{e(spec)}</h2><div class=stats>{stat_html}</div>"
            f"<div class=cols><div><h3>Head-to-head top 10</h3><ol>{top}</ol></div>"
            f"<div><h3>Asked for a top 10</h3><ol>{free_html}</ol></div></div></section>"
        )
    return f"""<!DOCTYPE html>
<html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Kino Bench</title>
<style>
:root{{--bg:#0d0d10;--fg:#f2f0ea;--mut:#9a978f;--card:#17171c;--acc:#e8b84a}}
body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
main{{max-width:980px;margin:auto;padding:40px 20px}}
h1{{font-size:40px;margin:0}} .lede{{color:var(--mut);max-width:680px}}
.card{{background:var(--card);border-radius:16px;padding:24px;margin:24px 0}}
.card h2{{margin:0 0 16px;font-size:22px}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:16px}}
.stat{{background:#202027;border-radius:12px;padding:12px}} .stat b{{display:block;font-size:24px;color:var(--acc)}}
.stat span{{color:var(--mut);font-size:13px}}
.cols{{display:grid;grid-template-columns:1fr 1fr;gap:24px}} @media(max-width:640px){{.cols{{grid-template-columns:1fr}}}}
ol{{padding-left:22px;margin:0}} li{{margin:4px 0}} li small{{color:var(--mut);margin-left:8px}}
footer{{color:var(--mut);font-size:13px}}
</style></head><body><main>
<h1>Kino Bench</h1>
<p class=lede>AI models rank {len(res['pool'])} films head to head, the way people do on KinElo, then we check whether they agree with themselves. Each call is independent, every prompt and answer is published, and the human ranking is KinElo's global board.</p>
{''.join(cards)}
<footer>Protocol {e(res['protocol'])}. Generated {e(res['generated'])}. Outputs are AI generated.</footer>
</main></body></html>
"""


def rebuild(out_dir: Path, pool: list[Film]) -> dict:
    return build(out_dir, pool)


__all__ = ["build", "rebuild", "load_rows"]
