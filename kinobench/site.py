"""Render the public kinelo.app/bench page from a results folder.

  python -m kinobench site --results results/launch --out ../../website/bench.html

The page is static HTML in the site's own chrome (website/lib/public-board.mjs),
so it needs no Pages Function, no API and no database.
"""

from __future__ import annotations

import html
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from .metrics import load_rows

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SITE = "https://www.kinelo.app"
APP_STORE_URL = "https://apps.apple.com/au/app/kinelo/id6504458446"

e = html.escape


def _pct(v: float | None) -> str:
    if v is None:
        return "n/a"
    return f"{v * 100:.1f}%" if 0 < v < 0.1 else f"{v * 100:.0f}%"


def _num(v: float | None) -> str:
    """Two decimals; n/a where a run has nothing to compare (one session gives no stability)."""
    return "n/a" if v is None else f"{v:.2f}"


def _round(v: float | None) -> float | None:
    return None if v is None else round(v, 3)


def _title_year(label: str) -> tuple[str, str]:
    title, _, year = label.rpartition(" (")
    return title, year.rstrip(")")


def _thinking(trace_dir: Path) -> str | None:
    if not trace_dir.exists():
        return None
    levels = Counter((r.get("extra") or {}).get("thinking") for r in load_rows(trace_dir))
    levels.pop(None, None)
    return levels.most_common(1)[0][0] if levels else None


POSTER_BASE = "https://image.tmdb.org/t/p/w185"
POSTER_PATH = re.compile(r"^/[A-Za-z0-9._-]{1,128}$")


def posters() -> dict[str, str]:
    """TMDB poster paths for the pool's films (data/posters.json), checked like the site's board posters."""
    path = DATA_DIR / "posters.json"
    if not path.exists():
        return {}
    return {k: v for k, v in json.loads(path.read_text()).items() if isinstance(v, str) and POSTER_PATH.match(v)}


def _film_row(rank: int, movie_id: str, label: str, human_rank: int, poster: str | None = None) -> str:
    title, year = _title_year(label)
    art = (
        f'\n          <img class="board-poster" src="{POSTER_BASE}{e(poster)}" alt="" width="92" height="138" loading="lazy" decoding="async">'
        if poster
        else '\n          <span class="bench-art-gap" aria-hidden="true"></span>'
    )
    return f"""<li class="bench-row">
          <span class="board-rank{' board-rank-podium' if rank <= 3 else ''}">{rank}</span>{art}
          <a class="board-title" href="/movies/{e(movie_id)}">{e(title)} <span class="board-year">{e(year)}</span></a>
          <span class="bench-human" title="Where KinElo users rank it among these 48 films">Users #{human_rank}</span>
        </li>"""


def _run_dates(results: dict, results_dir: Path) -> str:
    """When the models were run, from the trace timestamps: "5 December 2026" or
    "5 to 13 December 2026". Falls back to when the report was generated."""
    days = {
        r["ts"][:10]
        for spec in results["models"]
        for r in load_rows(results_dir / "traces" / spec.replace(":", "__").replace("/", "_"))
        if r.get("ts")
    } if (results_dir / "traces").exists() else set()
    ds = sorted(date.fromisoformat(x) for x in days) or [date.fromisoformat(results["generated"][:10])]
    a, b = ds[0], ds[-1]
    if a == b:
        return f"{a.day} {a.strftime('%B %Y')}"
    if (a.year, a.month) == (b.year, b.month):
        return f"{a.day} to {b.day} {b.strftime('%B %Y')}"
    if a.year == b.year:
        return f"{a.day} {a.strftime('%B')} to {b.day} {b.strftime('%B %Y')}"
    return f"{a.day} {a.strftime('%B %Y')} to {b.day} {b.strftime('%B %Y')}"


def _logo(info: dict, size: int) -> str:
    path = logo_path(info)
    if not path:
        return ""
    return f'<img class="bench-logo" src="{e(path)}" alt="{e(info.get("maker") or "")}" width="{size}" height="{size}">'


def render(results: dict, results_dir: Path) -> str:
    names = json.loads((DATA_DIR / "models.json").read_text())
    pool_size = len(results["pool"])
    run_date = _run_dates(results, results_dir)
    models = results["models"]

    def name(spec: str) -> str:
        return names.get(spec, {}).get("name", spec)

    order = sorted(models, key=lambda s: -(models[s]["consistency"]["rank_stability_tau"] or 0))

    rows = []
    for spec in order:
        m = models[spec]
        c, h = m["consistency"], m["human_agreement"]
        fav = Counter(m["free_list"]["number_one_by_session"]).most_common(1)
        rows.append(
            f"""<tr>
            <th scope="row"><a class="bench-name" href="#{e(_slug(spec))}">{_logo(names.get(spec, {}), 20)}{e(name(spec))}</a></th>
            <td>{e(fav[0][0]) if fav else 'n/a'}</td>
            <td>{_num(h['spearman_vs_board'])}</td>
            <td>{_num(c['rank_stability_tau'])}</td>
            <td>{_pct(c['swap_flip_rate'])}</td>
            <td>{_pct(c['intransitive_triads'])}</td>
          </tr>"""
        )

    cards = []
    art = posters()
    for spec in order:
        m = models[spec]
        info = names.get(spec, {})
        top = "\n        ".join(
            _film_row(r["rank"], r["movie_id"], r["film"], r["human_rank_in_pool"], art.get(r["movie_id"]) if r["rank"] <= 3 else None)
            for r in m["ranking"][:10]
        )
        free = next(iter(m["free_list"]["lists"].values()), [])
        free_html = "\n          ".join(
            "<li>" + e(i["title"]) + (f' <span class="board-year">{i["year"]}</span>' if i.get("year") else "") + "</li>"
            for i in free
        )
        quote = next((r["sample_reason"] for r in m["ranking"][:3] if r.get("sample_reason")), None)
        more = ", ".join(e(_title_year(x["film"])[0]) for x in m["human_agreement"]["loves_more_than_humans"][:3])
        less = ", ".join(e(_title_year(x["film"])[0]) for x in m["human_agreement"]["loves_less_than_humans"][:3])
        thinking = _thinking(results_dir / "traces" / spec.replace(":", "__").replace("/", "_"))
        settings = f"Ran through {e(info.get('via', m['settings']['provider']))}"
        if thinking:
            settings += f", thinking set to {e(thinking)}"
        settings += f". {m['sessions']} sessions, {m['calls_answered']:,} answers."
        cards.append(
            f"""<section class="bench-model" id="{e(_slug(spec))}" aria-labelledby="{e(_slug(spec))}-h">
      <h2 class="bench-name" id="{e(_slug(spec))}-h">{_logo(info, 32)}{e(name(spec))}</h2>
      {f'<blockquote class="bench-quote">“{e(quote)}”<cite>{e(name(spec))} on its #1 pick</cite></blockquote>' if quote else ''}
      <div class="bench-cols">
        <div>
          <h3>Head to head, its top 10</h3>
          <ol class="bench-list">
        {top}
          </ol>
        </div>
        <div>
          <h3>Asked for its 10 favourites</h3>
          <ol class="bench-free">
          {free_html}
          </ol>
        </div>
      </div>
      <p class="bench-meta">Rates higher than KinElo users do: {more}. Lower: {less}.</p>
      <details class="bench-run"><summary>Settings</summary><p>{settings}</p></details>
    </section>"""
        )

    description = f"AI models rank {pool_size} films head to head, the way people do on KinElo. See their picks and whether they agree with themselves."
    title = "Kinobench: How AI Models Rank Films"
    return f"""<!DOCTYPE html>
<html lang="en-AU">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{e(title)}</title>
  <meta name="description" content="{e(description)}">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <meta name="theme-color" content="#16161b">
  <link rel="canonical" href="{SITE}/bench">
  <meta name="apple-itunes-app" content="app-id=6504458446">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="KinElo">
  <meta property="og:url" content="{SITE}/bench">
  <meta property="og:title" content="Kinobench">
  <meta property="og:description" content="{e(description)}">
  <meta property="og:image" content="{SITE}/assets/kinelo-social-card.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="KinElo: rate films two at a time on iPhone">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="Kinobench">
  <meta name="twitter:description" content="{e(description)}">
  <meta name="twitter:image" content="{SITE}/assets/kinelo-social-card.png">
  <meta name="twitter:image:alt" content="KinElo: rate films two at a time on iPhone">
  <link rel="preload" href="/assets/fonts/league-gothic-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="/style.css">
  <link rel="icon" type="image/png" sizes="192x192" href="/favicon.png">
  <link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
</head>
<body class="page-board">
  <a class="skip-link" href="#main-content">Skip to content</a>
  <header class="site-header">
    <div class="site-header-inner">
      <a class="brand-link" href="/" aria-label="KinElo home"><img src="/kinelo-logo.svg" alt="KinElo" width="120" height="48"></a>
      <nav class="site-nav" aria-label="Primary">
        <a href="/top">Top 50</a>
        <a href="/hot">This week</a>
        <a href="/#assistants">ChatGPT &amp; Claude</a>
        <a href="/mcp">Docs</a>
      </nav>
      <a class="button button-small header-cta" href="{APP_STORE_URL}">Get the app</a>
    </div>
  </header>

  <main class="board-page bench-page" id="main-content">
    <header class="board-head">
      <h1>Kinobench</h1>
    </header>

    <section class="board-section" aria-labelledby="scores-h">
      <h2 id="scores-h">The models</h2>
      <p class="board-updated">Run {e(run_date)}</p>
      <div class="bench-table-wrap">
        <table class="bench-table">
          <thead>
            <tr>
              <th scope="col">Model</th>
              <th scope="col">Favourite film</th>
              <th scope="col">Agrees with KinElo users</th>
              <th scope="col">Same ranking next time</th>
              <th scope="col">Changes its pick when the order swaps</th>
              <th scope="col">Rock-paper-scissors loops</th>
            </tr>
          </thead>
          <tbody>
          {''.join(rows)}
          </tbody>
        </table>
      </div>
    </section>

    {''.join(cards)}

    <details class="bench-method">
      <summary>How it works</summary>
      <p>We ask AI models to rank {pool_size} films head to head, the way people do on KinElo, then check whether they agree with themselves and with you.</p>
      <p>Each model sees two films and picks the better one, about 270 times per session, over {pool_size} films spread across the <a href="/top">KinElo board</a>. Every question is a fresh API call. Each model runs three sessions, with the settings shown under its name, and is also asked for its 10 favourite films.</p>
      <dl class="bench-defs">
        <dt>Agrees with KinElo users</dt><dd>Rank correlation with KinElo users' ranking of the same films. 1 is identical, 0 is unrelated.</dd>
        <dt>Same ranking next time</dt><dd>How closely its rankings from different sessions match. 1 is identical.</dd>
        <dt>Changes its pick when the order swaps</dt><dd>Some pairs are asked again with the films the other way round.</dd>
        <dt>Rock-paper-scissors loops</dt><dd>Three films where it prefers A to B, B to C, and C to A.</dd>
      </dl>
    </details>
    <p class="bench-note">Picks are AI generated by the models named, run by KinElo through their public APIs. KinElo is not affiliated with their makers, and bench runs never touch KinElo's rankings.</p>

    <aside class="board-cta" aria-label="Get KinElo">
      <p class="board-cta-line">Better taste than an AI?</p>
      <a class="store-badge" href="{APP_STORE_URL}"><img src="/assets/brand/app-store-badge.svg" alt="Download on the App Store" width="150" height="50"></a>
    </aside>
  </main>

  <footer class="site-footer">
    <div class="footer-inner">
      <div class="footer-brand">
        <img src="/kinelo-logo.svg" alt="KinElo" width="100" height="40">
        <p>Rate films. Find kino.</p>
      </div>
      <nav class="footer-nav" aria-label="Footer">
        <a href="/top">Top 50</a>
        <a href="/hot">This week</a>
        <a href="/about">About</a>
        <a href="/mcp">Connector docs</a>
        <a href="/support">Support</a>
        <a href="/privacy">Privacy</a>
        <a href="{APP_STORE_URL}">App Store</a>
      </nav>
      <p class="footer-tmdb"><img src="/assets/brand/tmdb.svg" alt="TMDB" width="110" height="14">Film data and posters from TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB.</p>
      <p class="copyright">© {date.today().year} AKHNAI PTY LTD, Sydney, Australia</p>
    </div>
  </footer>
</body>
</html>
"""


def _slug(spec: str) -> str:
    return "m-" + "".join(ch if ch.isalnum() else "-" for ch in spec.split("/")[-1].lower()).strip("-")


def check_unique_slugs(specs) -> None:
    """A model's page anchor and app id come from the last part of its spec, so the same
    model run through two routes (pi and OpenRouter) would collide. Refuse to build then."""
    seen: dict[str, str] = {}
    for spec in specs:
        slug = _slug(spec)
        if slug in seen:
            raise ValueError(f"{spec} and {seen[slug]} share the id {slug!r}; publish one of them")
        seen[slug] = spec


PROFILES_VERSION = 1


def _median(xs: list[float]) -> float:
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def _quantile(xs: list[float], q: float) -> float:
    """percentile_cont, as Postgres computes it."""
    xs = sorted(xs)
    pos = (len(xs) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def personal_scores(elos: list[float]) -> list[float]:
    """1-10 scores for a ranked list, the way KinElo scores a person's own films
    (personalFilmScore in backend/api/src/lib/filmLogging.ts): distance from the
    median film in the library's own spread, through Elo's logistic curve, the
    median at 6.5, the favourite at 10 and the least favourite at 1.

    Returned best first, so the scores never run against the list's order."""
    import math

    median = _median(elos)
    mad = _median([abs(x - median) for x in elos])
    iqr = _quantile(elos, 0.75) - _quantile(elos, 0.25)
    spread = max(mad * 1.4826, (iqr / 1.349) * 0.5, 25)
    lo, hi = min(elos), max(elos)

    def curve(v: float) -> float:
        return 1 / (1 + math.exp(-(v - median) / (1.5 * spread))) - 0.5

    out = []
    for elo in elos:
        pos = curve(min(hi, max(lo, elo)))
        score = 6.5
        if pos > 0:
            score += (10 - 6.5) * (pos / curve(hi))
        elif pos < 0:
            score -= (6.5 - 1) * (pos / curve(lo))
        out.append(round(min(10, max(1, score)) * 10) / 10)
    return sorted(out, reverse=True)


def logo_path(info: dict) -> str | None:
    return f"/assets/labs/{info['lab']}.svg" if info.get("lab") else None


def profiles(results: dict, results_dir: Path) -> dict:
    """The data behind the app's read-only AI profiles, served as /kino-bench.json.

    Each model is a profile built from bench results only: it is never a KinElo
    account and never touches the global board.
    """
    names = json.loads((DATA_DIR / "models.json").read_text())
    models = results["models"]
    order = sorted(models, key=lambda s: -(models[s]["consistency"]["rank_stability_tau"] or 0))
    out = []
    for spec in order:
        m = models[spec]
        info = names.get(spec, {})
        fav = Counter(m["free_list"]["number_one_by_session"]).most_common(1)
        quoted = next((r for r in m["ranking"][:3] if r.get("sample_reason")), None)
        quote = quoted["sample_reason"] if quoted else None
        scores = personal_scores([r["kinelo_elo"] for r in m["ranking"]])
        out.append(
            {
                "id": _slug(spec)[2:],
                "name": info.get("name", spec),
                "maker": info.get("maker"),
                "logo": f"{SITE}/assets/labs/{info['lab']}.png" if info.get("lab") else None,
                "thinking": _thinking(results_dir / "traces" / spec.replace(":", "__").replace("/", "_")),
                "favourite": fav[0][0] if fav else None,
                "quote": quote,
                # The film the quote is about, where the apps show it as the model's review.
                "quoteMovieId": quoted["movie_id"] if quoted else None,
                "usersAgreement": _round(m["human_agreement"]["spearman_vs_board"]),
                "stability": _round(m["consistency"]["rank_stability_tau"]),
                "ranking": [
                    {
                        "movieId": r["movie_id"],
                        "title": _title_year(r["film"])[0],
                        "year": _title_year(r["film"])[1],
                        "rank": r["rank"],
                        "score": scores[i],
                        "usersRank": r["human_rank_in_pool"],
                    }
                    for i, r in enumerate(m["ranking"])
                ],
            }
        )
    return {
        "version": PROFILES_VERSION,
        "protocol": results["protocol"],
        "run": results["generated"][:10],
        "page": f"{SITE}/bench",
        "models": out,
    }


def build_site(results_dir: Path, out: Path) -> Path:
    results = json.loads((results_dir / "results.json").read_text())
    check_unique_slugs(results["models"])
    out.write_text(render(results, results_dir))
    data = json.dumps(profiles(results, results_dir), ensure_ascii=False, separators=(",", ":"))
    out.with_name("kino-bench.json").write_text(data + "\n")
    return out
