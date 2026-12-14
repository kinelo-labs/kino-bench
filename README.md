# Kino Bench

AI models rank films head to head, the way people do on KinElo, and we check
whether they agree with themselves. Every prompt and every answer is kept as a
trace so anyone can re-score or re-run it.

Made by KinElo Labs. MIT licensed (see LICENSE). Results are published at
[kinelo.app/bench](https://www.kinelo.app/bench). This repository is mirrored from
KinElo's main repository on every change, so issues are welcome but pull requests
are applied by hand.

## What a run asks

One **session** is one seed: a set of independent, stateless API calls.

| Part | Calls per session | What it measures |
|---|---|---|
| Free list: "your 10 favourite films of all time" | 1 | The headline list. Unconstrained, so it can name anything. |
| Head-to-heads over a fixed 48-film pool | ~230 | The model's ranking, scored like KinElo (Bradley-Terry, plus KinElo's own Elo update). |
| Anchor pairs, the same 30 pairs every session | 30 | Does it give the same answer next time? |
| Swapped repeats, 10% of the session's pairs with A and B swapped | ~23 | Position bias: does the answer depend on which film is shown first? |

Three sessions (seeds 1, 2, 3) is the default: about 820 calls per model.

The pool is 48 films spread evenly across KinElo's global board as it stood on
5 December 2026 (`data/global_board_2026-12-05.tsv`), leaving out films released
in 2025 or later so every model has heard of them. `data/pool_v1.json` is the
frozen pool; changing it means a new protocol version.

## Metrics

- **Agrees with KinElo users**: Spearman correlation between the model's ranking and the human global board.
- **Session stability**: Kendall tau between the rankings from different sessions (1 = identical).
- **Anchor flip rate**: share of the 30 anchor pairs where sessions disagree.
- **Swap flip rate**: same pair, order swapped, different winner.
- **Picks A**: share of picks that went to the first film shown (50% = no position bias).
- **Intransitive triads**: among film triples where every pair has a majority answer, the share that loop (A > B > C > A).
- **Free list overlap / free list vs pairwise**: do its "favourite films" lists match across sessions, and do the films it names also win its head-to-heads?
- **Model vs model**: Kendall tau between two models' rankings.

## Run it

```bash
git clone https://github.com/kinelo-labs/kino-bench && cd kino-bench
pip install -r requirements.txt   # or only the SDK you need
python -m pytest -q tests         # mock models, no API calls

python -m kinobench estimate --model anthropic:claude-opus-5-5
python -m kinobench run --model anthropic:claude-opus-5-5 --limit 5      # smoke test
python -m kinobench run --model anthropic:claude-opus-5-5 --seeds 1 2 3
python -m kinobench run --model openai:gpt-5.5 --seeds 1 2 3
python -m kinobench report
```

Models are `provider:model`: `anthropic`, `openai`, `google`, `openrouter`,
`ollama` (local, free), `local` (any OpenAI-compatible server on this computer),
`pi` (any model the pi agent is signed in to, e.g. `pi:openrouter/deepseek/deepseek-v4.1-flash-1017`;
the key stays in pi, and pi adds a short `<cwd>` section to the system prompt) or `mock` (tests). Keys come from the provider's usual
environment variable. Runs resume: rerunning a command skips answered calls.

Output goes to `runs/latest/`: `traces/<model>/session-<seed>.jsonl` (one line
per call: prompt, raw answer, parsed pick, tokens, latency), `results.json`,
`summary.md` and a self-contained `index.html` leaderboard.

## Rules for publishing

- Publish the traces with the results, untouched.
- Say which settings each model ran with (`settings` in every trace line). Default
  settings for every model unless a run says otherwise.
- Mark outputs as AI generated. Show each model with its lab's own logo,
  unchanged, and say KinElo is not affiliated with the labs.
- Nothing here writes to KinElo. Bench runs never touch the human global board.
