"""Minimal Ollama HTTP client; no third-party host dependencies."""
from dataclasses import dataclass
import json
import time
from urllib.request import Request, urlopen


@dataclass
class Generation:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    seconds: float
    metadata: dict


def generate(prompt, model, host, temperature, seed, timeout, *, schema=None):
    body = json.dumps({"model": model, "prompt": prompt, "stream": False,
                       "options": {"temperature": temperature, "seed": seed}}).encode()
    if schema is not None:
        payload = json.loads(body)
        payload["format"] = schema
        body = json.dumps(payload).encode()
    request = Request(host.rstrip("/") + "/api/generate", data=body,
                      headers={"Content-Type": "application/json"})
    start = time.monotonic()
    with urlopen(request, timeout=timeout) as response:
        data = json.load(response)
    return Generation(data["response"], data.get("prompt_eval_count"),
                      data.get("eval_count"), time.monotonic() - start,
                      {k: data.get(k) for k in ("model", "total_duration", "eval_duration", "load_duration")})
