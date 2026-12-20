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


def turns_of(mod):
    """Each turn of a scenario joined with the application commitment record it
    refers to (what the emitter reads, SPEC v2.2 rule 11), so tests can compare
    exported values with the record."""
    return [{**mod.COMMITMENTS[t["commitment"]], **t} for t in mod.TURNS]


def all_runs(s1, s2, s3, s4, **kw):
    """Every scenario and variant, as (label, output, turns)."""
    return [
        ("s1-ids", s1.run(with_ids=True, **kw), turns_of(s1)),
        ("s1-no-ids", s1.run(with_ids=False, **kw), turns_of(s1)),
        ("s2", s2.run(**kw), turns_of(s2)),
        ("s3", s3.run(**kw), turns_of(s3)),
        ("s4", s4.run(**kw), turns_of(s4)),
    ]


STOPWORDS = {"the", "and", "you", "your", "for", "will", "too", "about", "yes", "i'll", "still", "has", "have", "with"}


def fragments(*texts):
    """Distinctive tokens of message text and descriptions: words of 3+ letters
    (minus a few stopwords), numbers, and order references like 'order A'."""
    import re
    out = set()
    for t in texts:
        out |= {w.lower() for w in re.findall(r"[A-Za-z']{3,}", t)} - STOPWORDS
        out |= set(re.findall(r"\d+", t))
        out |= {m.lower() for m in re.findall(r"order [A-Z]\b", t)}
    return out


# gen_ai.commitment.type is a producer-defined kind from a small set (SPEC v2.2
# rule 5), not content. Its value ("refund") naturally shares a word with the
# message and description, so it is left out of the leak surface here and
# checked against this set instead (test_type_is_a_known_low_cardinality_kind).
KNOWN_TYPES = {"refund"}


def content_surface(out):
    """Every exported attribute value plus span and event names, lower-cased.
    Generated ids and timestamps are left out (they are random hex/time), and so
    is the gen_ai.commitment.type value (see KNOWN_TYPES)."""
    parts = []
    for r in out["records"]:
        parts.append(r["event_name"])
        parts += [str(v) for k, v in (r["attributes"] or {}).items() if k != "gen_ai.commitment.type"]
        parts += [str(v) for v in r["resource"]["attributes"].values()]
    for sp in out["spans"]:
        parts.append(sp["name"])
        parts += [str(v) for v in (sp["attributes"] or {}).values()]
        parts += [str(ev) for ev in sp.get("events", [])]
    return "\n".join(parts).lower()


def leaked(fragment, surface):
    import re
    return re.search(rf"(?<![a-z0-9_]){re.escape(fragment)}(?![a-z0-9_])", surface) is not None
