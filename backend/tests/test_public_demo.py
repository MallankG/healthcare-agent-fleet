"""PUBLIC_DEMO is one switch for a public demo, and it refuses anything real."""
import os
import subprocess
import sys

SECRET = "x" * 32


def config(**env) -> subprocess.CompletedProcess:
    keep = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "SYSTEMROOT")}
    code = "from app import config as c; print(c.AUTH_MODE, c.DB_BACKEND, c.EVENT_BUS, c.DEMO_DATA)"
    return subprocess.run([sys.executable, "-c", code], env={**keep, "AUTH_JWT_SECRET": SECRET, **env},
                          capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(__file__)))


def test_switch_sets_the_demo_settings():
    out = config(PUBLIC_DEMO="true")
    assert out.returncode == 0, out.stderr
    assert out.stdout.split() == ["dev", "memory", "inline", "True"]


def test_switch_refuses_real_data_or_sign_in():
    for env in ({"DB_BACKEND": "firestore"}, {"AUTH_MODE": "oidc"}, {"FHIR_BASE_URL": "https://fhir.example"},
                {"WORKERS_ENABLED": "true"}):
        out = config(PUBLIC_DEMO="true", **env)
        assert out.returncode != 0 and "PUBLIC_DEMO=true" in out.stderr, env


def test_off_by_default():
    out = config(AUTH_MODE="dev")
    assert out.returncode == 0, out.stderr
    assert out.stdout.split()[1:] == ["firestore", "pubsub", "False"]
