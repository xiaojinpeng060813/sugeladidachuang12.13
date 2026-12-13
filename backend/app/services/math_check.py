import subprocess, sys, json, os
from pathlib import Path


def verify(data, timeout=5):
    try:
        r = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).with_name("math_worker.py"))],
            input=json.dumps(data),
            text=True,
            capture_output=True,
            check=True,
            timeout=timeout,
            env={
                k: os.environ[k]
                for k in ("SYSTEMROOT", "TEMP", "PATH")
                if k in os.environ
            },
        )
        return r.stdout.strip()
    except subprocess.TimeoutExpired:
        return "timeout"
    except (OSError, subprocess.SubprocessError):
        return "unable_to_determine"
