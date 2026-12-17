"""Single-request local client with bounded context and resource checks."""

import ctypes
import subprocess
from time import perf_counter

import ollama

HOST = "http://127.0.0.1:11434"
SETTINGS = {
    "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 512, "seed": 42},
    "stream": False,
    "keep_alive": "5m",
}


def ram() -> int:
    state = (ctypes.c_ulonglong * 8)(64)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(state):
        raise OSError("RAM unavailable")
    return state[2] // 2**20


def resources(client: ollama.Client) -> dict:
    free = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], timeout=8
    )
    return {
        "ram_mib": ram(),
        "vram_mib": int(free),
        "loaded": client.ps().model_dump(mode="json")["models"],
    }


def check(response: dict) -> dict:
    if not response.get("done") or response.get("done_reason") != "stop":
        raise ValueError("Truncated or incomplete generation")
    if (
        response["prompt_eval_count"] + response["eval_count"] >= 4096
        or response["eval_count"] >= 512
    ):
        raise ValueError("Context or generation budget reached")
    msg = response["message"]
    if msg["role"] != "assistant":
        raise ValueError("Malformed response")
    return msg


class Local:
    def __init__(self, model: str) -> None:
        self.model = model
        self.thinking = None
        self.client = ollama.Client(host=HOST, trust_env=False, follow_redirects=False, timeout=90)

    def chat(self, passes: list, messages: list, **kwargs) -> dict:
        if ram() < 1024:
            raise MemoryError("Less than 1 GiB RAM available")
        started = perf_counter()
        if self.thinking is not None:
            kwargs["think"] = self.thinking
        response = self.client.chat(model=self.model, messages=messages, **SETTINGS, **kwargs)
        raw = response.model_dump(mode="json", exclude_none=True)
        passes.append(
            {
                "response": raw,
                "seconds": perf_counter() - started,
                "ram_mib": ram(),
                "tokens_s": response.eval_count * 1e9 / response.eval_duration
                if response.eval_duration
                else None,
            }
        )
        return check(raw)
