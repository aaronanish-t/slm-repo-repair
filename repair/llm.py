"""A minimal client for a local model served by Ollama (no extra dependencies)."""

from __future__ import annotations

import json
import time
import urllib.request
from dataclasses import dataclass

DEFAULT_MODEL = "qwen2.5-coder:1.5b"


@dataclass
class Reply:
    text: str
    prompt_tokens: int
    output_tokens: int
    seconds: float


class Ollama:
    def __init__(self, model: str = DEFAULT_MODEL, host: str = "http://localhost:11434",
                 num_ctx: int = 4096, max_tokens: int = 600, timeout: float = 900):
        self.model, self.host = model, host.rstrip("/")
        self.num_ctx, self.max_tokens, self.timeout = num_ctx, max_tokens, timeout

    def __call__(self, system: str, prompt: str, temperature: float = 0.0, seed: int = 0) -> Reply:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "stream": False,
            "options": {"temperature": temperature, "seed": seed, "num_ctx": self.num_ctx,
                        "num_predict": self.max_tokens},
        }
        req = urllib.request.Request(f"{self.host}/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            out = json.loads(resp.read())
        return Reply(out["message"]["content"], out.get("prompt_eval_count", 0), out.get("eval_count", 0),
                     round(time.time() - t0, 2))
