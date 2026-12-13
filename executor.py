"""Run a candidate and benchmark harness in an ephemeral, network-isolated container."""
from dataclasses import dataclass, asdict
import json
import subprocess
import time
import uuid


@dataclass
class Execution:
    ok: bool
    outputs: object = None
    traceback: str = ""
    captured: str = ""
    seconds: float = 0.0
    failure: str = ""


def run(image, source, cases, harness, timeout=30):
    name = "api-migration-" + uuid.uuid4().hex
    command = ["docker", "run", "--rm", "--name", name, "-i", "--network", "none",
               "--read-only", "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m", "--memory", "1g",
               "--cpus", "1", "--pids-limit", "128", "--cap-drop", "ALL",
               "--security-opt", "no-new-privileges", image, harness]
    start = time.monotonic()
    try:
        proc = subprocess.run(command, input=json.dumps({"source": source, "cases": cases}),
                              text=True, capture_output=True, timeout=timeout)
        elapsed = time.monotonic() - start
        if proc.returncode:
            return Execution(False, traceback=proc.stderr, seconds=elapsed, failure="container_error")
        try:
            data = json.loads(proc.stdout)
            return Execution(ok=data["ok"], outputs=data.get("outputs"),
                             traceback=data.get("traceback", ""), captured=data.get("captured", ""),
                             seconds=elapsed, failure="" if data["ok"] else "runtime_error")
        except (ValueError, KeyError):
            return Execution(False, traceback=proc.stdout + proc.stderr, seconds=elapsed, failure="invalid_harness_output")
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=10, check=False)
        return Execution(False, seconds=time.monotonic() - start, failure="timeout")
    except FileNotFoundError:
        return Execution(False, seconds=time.monotonic() - start, failure="docker_unavailable")
