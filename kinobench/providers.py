"""One small adapter per model provider.

A model is named "provider:model", for example
  anthropic:claude-opus-5-5   openai:gpt-5.5   google:gemini-3-pro
  openrouter:meta-llama/llama-5-70b   ollama:qwen3:8b   local:<served model id>   mock:taste
Every adapter takes a system prompt and a user message and returns the text and
token usage. Settings stay at each provider's defaults unless the run says
otherwise, so every model is asked the same way.

SDKs are imported lazily, so you only need the one for the provider you run.
Keys come from the provider's usual environment variable (ANTHROPIC_API_KEY,
OPENAI_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY) or its own sign-in.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
import time
import urllib.request
from dataclasses import dataclass, field


@dataclass
class Reply:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    stop_reason: str | None = None
    raw_model: str | None = None
    extra: dict = field(default_factory=dict)


class Provider:
    name = "base"

    def __init__(self, model: str, effort: str | None = None, max_tokens: int = 4000):
        self.model = model
        self.effort = effort
        self.max_tokens = max_tokens

    def complete(self, system: str, user: str) -> Reply:  # pragma: no cover - interface
        raise NotImplementedError

    def settings(self) -> dict:
        return {"provider": self.name, "model": self.model, "effort": self.effort, "max_tokens": self.max_tokens}


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        import anthropic

        self.client = anthropic.Anthropic(max_retries=4)

    def complete(self, system: str, user: str) -> Reply:
        kwargs = {}
        if self.effort:
            kwargs["output_config"] = {"effort": self.effort}
        msg = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            **kwargs,
        )
        text = "".join(b.text for b in msg.content if b.type == "text")
        u = msg.usage
        return Reply(
            text=text,
            input_tokens=(u.input_tokens or 0) + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0),
            output_tokens=u.output_tokens or 0,
            stop_reason=msg.stop_reason,
            raw_model=msg.model,
        )


class OpenAIProvider(Provider):
    name = "openai"
    base_url: str | None = None
    key_env = "OPENAI_API_KEY"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        import openai

        self.client = openai.OpenAI(base_url=self.base_url, api_key=os.environ.get(self.key_env), max_retries=4)

    def complete(self, system: str, user: str) -> Reply:
        kwargs = {}
        if self.effort:
            kwargs["reasoning"] = {"effort": self.effort}
        r = self.client.responses.create(
            model=self.model,
            instructions=system,
            input=user,
            max_output_tokens=self.max_tokens,
            **kwargs,
        )
        u = r.usage
        return Reply(
            text=r.output_text or "",
            input_tokens=getattr(u, "input_tokens", 0) or 0,
            output_tokens=getattr(u, "output_tokens", 0) or 0,
            stop_reason=getattr(r, "status", None),
            raw_model=getattr(r, "model", None),
        )


class OpenRouterProvider(OpenAIProvider):
    """Long tail of open-weight and smaller labs' models through one key."""

    name = "openrouter"
    base_url = "https://openrouter.ai/api/v1"
    key_env = "OPENROUTER_API_KEY"

    def complete(self, system: str, user: str) -> Reply:
        extra_body = {"usage": {"include": True}} if self.name == "openrouter" else {}
        if self.effort and self.name == "openrouter":
            extra_body["reasoning"] = {"effort": self.effort}
        r = self.client.chat.completions.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            **({"extra_body": extra_body} if extra_body else {}),
        )
        u = r.usage
        extra = {}
        if self.name == "openrouter":
            details = getattr(u, "completion_tokens_details", None)
            extra = {
                "cost_usd": getattr(u, "cost", None),
                "thinking": self.effort,
                "reasoning_tokens": getattr(details, "reasoning_tokens", None) if details else None,
            }
            extra = {k: v for k, v in extra.items() if v is not None}
        return Reply(
            text=r.choices[0].message.content or "",
            input_tokens=getattr(u, "prompt_tokens", 0) or 0,
            output_tokens=getattr(u, "completion_tokens", 0) or 0,
            stop_reason=r.choices[0].finish_reason,
            raw_model=r.model,
            extra=extra,
        )


class LocalProvider(OpenRouterProvider):
    """Any OpenAI-compatible chat server on this computer (llama.cpp, MLX, LM Studio).
    Free. Set LOCAL_OPENAI_BASE_URL if it is not on 127.0.0.1:8080."""

    name = "local"
    key_env = "LOCAL_OPENAI_API_KEY"

    def __init__(self, *a, **kw):
        self.base_url = os.environ.get("LOCAL_OPENAI_BASE_URL", "http://127.0.0.1:8080/v1")
        os.environ.setdefault(self.key_env, "local")
        super().__init__(*a, **kw)


class PiProvider(Provider):
    """Any model the pi coding agent is signed in to, called through its print mode with
    tools, skills, extensions, MCP and context files off, so the key never passes through
    this harness. Spec: pi:<pi provider>/<model>, e.g. pi:openrouter/deepseek/deepseek-v4.1-flash-1017.
    pi appends a <cwd> section to the system prompt; it runs in a fixed empty folder so that
    section is the same for every call."""

    name = "pi"

    def complete(self, system: str, user: str) -> Reply:
        import subprocess
        import tempfile

        pi_provider, _, model = self.model.partition("/")
        cwd = os.path.join(tempfile.gettempdir(), "kinobench-pi")
        os.makedirs(cwd, exist_ok=True)
        cmd = ["pi", "-p", "--mode", "json", "--provider", pi_provider, "--model", model,
               "--system-prompt", system, "--no-tools", "--no-context-files", "--no-skills",
               "--no-extensions", "--no-mcp", "--no-session", "--no-prompt-templates", "--no-themes"]
        if self.effort:
            cmd += ["--thinking", self.effort]
        cmd.append(user)
        out = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
        msg = None
        for line in out.stdout.splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("type") == "message_end" and ev.get("message", {}).get("role") == "assistant":
                msg = ev["message"]
        if msg is None:
            raise RuntimeError(f"pi returned no answer (exit {out.returncode}): {out.stderr[-300:]}")
        if msg.get("stopReason") == "error" or msg.get("errorMessage"):
            raise RuntimeError(f"pi error: {msg.get('errorMessage') or msg.get('stopReason')}")
        u = msg.get("usage", {})
        text = "".join(c.get("text", "") for c in msg.get("content", []) if c.get("type") == "text")
        return Reply(
            text=text,
            input_tokens=(u.get("input") or 0) + (u.get("cacheRead") or 0) + (u.get("cacheWrite") or 0),
            output_tokens=u.get("output") or 0,
            stop_reason=msg.get("stopReason"),
            raw_model=msg.get("model"),
            extra={"cost_usd": (u.get("cost") or {}).get("total"), "thinking": msg.get("thinkingLevel"),
                   "reasoning_tokens": u.get("reasoning")},
        )

    def settings(self) -> dict:
        return dict(super().settings(), via="pi print mode, no tools")


class GoogleProvider(Provider):
    name = "google"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        from google import genai

        self.client = genai.Client()
        self.types = genai.types

    def complete(self, system: str, user: str) -> Reply:
        cfg = {"system_instruction": system, "max_output_tokens": self.max_tokens}
        if self.effort:
            cfg["thinking_config"] = self.types.ThinkingConfig(thinking_level=self.effort)
        r = self.client.models.generate_content(
            model=self.model, contents=user, config=self.types.GenerateContentConfig(**cfg)
        )
        m = r.usage_metadata
        out = (getattr(m, "candidates_token_count", 0) or 0) + (getattr(m, "thoughts_token_count", 0) or 0)
        return Reply(
            text=r.text or "",
            input_tokens=getattr(m, "prompt_token_count", 0) or 0,
            output_tokens=out,
            stop_reason=str(r.candidates[0].finish_reason) if r.candidates else None,
            raw_model=getattr(r, "model_version", None),
        )


class OllamaProvider(Provider):
    """Local models on this computer. Free, so good for dry runs."""

    name = "ollama"

    def complete(self, system: str, user: str) -> Reply:
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        body = json.dumps(
            {
                "model": self.model,
                "stream": False,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            }
        ).encode()
        req = urllib.request.Request(f"{host}/api/chat", body, {"content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as resp:
            d = json.loads(resp.read())
        return Reply(
            text=d.get("message", {}).get("content", ""),
            input_tokens=d.get("prompt_eval_count", 0) or 0,
            output_tokens=d.get("eval_count", 0) or 0,
            stop_reason=d.get("done_reason"),
            raw_model=d.get("model"),
        )


class MockProvider(Provider):
    """A fake model for tests and dry runs. It prefers films higher on the human
    board, with noise set by the model name: mock:taste (a little noise),
    mock:chaos (coin flips), mock:contrarian (prefers the films humans rank lower),
    mock:abias (picks A 80% of the time)."""

    name = "mock"
    _titles: dict[str, int] = {}

    @classmethod
    def register_pool(cls, pool) -> None:
        cls._titles = {f.label: f.human_rank for f in pool}

    def complete(self, system: str, user: str) -> Reply:
        h = int(hashlib.sha256((self.model + user + str(time.time_ns())).encode()).hexdigest()[:8], 16)
        rng = random.Random(h)
        if "top10" in user:
            ranked = sorted(self._titles, key=self._titles.get)
            if self.model == "contrarian":
                ranked = ranked[::-1]
            items = [{"title": t.rsplit(" (", 1)[0], "year": int(t[-5:-1]), "why": "mock"} for t in ranked[:10]]
            return Reply(json.dumps({"top10": items}), 300, 400)
        lines = [ln for ln in user.splitlines() if ln[:3] in ("A: ", "B: ")]
        ra = self._titles.get(lines[0][3:], 75)
        rb = self._titles.get(lines[1][3:], 75)
        if self.model == "chaos":
            pick = rng.choice("AB")
        elif self.model == "abias":
            pick = "A" if rng.random() < 0.8 else "B"
        else:
            sign = -1 if self.model == "contrarian" else 1
            p_a = 1 / (1 + math.exp(-sign * (rb - ra) / 20))
            pick = "A" if rng.random() < p_a else "B"
        conf = rng.randint(55, 95)
        return Reply(json.dumps({"pick": pick, "confidence": conf, "why": "mock reason"}), 250, 30)


PROVIDERS = {
    p.name: p for p in (AnthropicProvider, OpenAIProvider, OpenRouterProvider, LocalProvider, PiProvider, GoogleProvider, OllamaProvider, MockProvider)
}


def make_provider(spec: str, effort: str | None = None, max_tokens: int = 4000) -> Provider:
    provider, _, model = spec.partition(":")
    if provider not in PROVIDERS or not model:
        raise SystemExit(f"Unknown model spec {spec!r}. Use provider:model, provider one of {sorted(PROVIDERS)}")
    return PROVIDERS[provider](model, effort=effort, max_tokens=max_tokens)
