import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_example(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "examples" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(autouse=True)
def _no_capture_env(monkeypatch):
    # Tests start from the default (capture off) unless they set it.
    monkeypatch.delenv("OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT", raising=False)


@pytest.fixture
def s1():
    return load_example("repeated_vs_separate")


@pytest.fixture
def s2():
    return load_example("no_commitment_id")


@pytest.fixture
def s3():
    return load_example("backed_by_decision")


@pytest.fixture
def s4():
    return load_example("metadata_only")


def commitment_events(out):
    return [r for r in out["records"] if r["event_name"] == "gen_ai.commitment"]


def all_runs(s1, s2, s3, s4, **kw):
    """Every scenario and variant, as (label, output, turns)."""
    return [
        ("s1-ids", s1.run(with_ids=True, **kw), s1.TURNS),
        ("s1-no-ids", s1.run(with_ids=False, **kw), s1.TURNS),
        ("s2", s2.run(**kw), s2.TURNS),
        ("s3", s3.run(**kw), [s3.TURN]),
        ("s4", s4.run(**kw), [s4.TURN]),
    ]
