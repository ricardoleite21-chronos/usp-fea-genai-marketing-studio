import json
import runpy
import struct
import sys
import types
from dataclasses import replace

import pytest

from src import analytics, creative, generation
from src.domain import Brief, Content, default_brief, evaluate
from src.repository import Repository


def test_long_creative_no_image_and_escaped_text(tmp_path, monkeypatch):
    monkeypatch.setattr(creative, "PHOTO", tmp_path / "missing.png")
    rec = {
        "status": "APPROVED",
        "brief": {"channel": "Instagram"},
        "content": {"headline": "<evil> " + "W" * 110, "cta": "C" * 120},
    }
    svg = creative.render_svg(rec)
    assert "&lt;evil&gt;" in svg and "<evil>" not in svg
    assert "data:image" not in svg
    png = creative.render_card(rec)
    assert struct.unpack(">II", png[16:24]) == (1080, 1080)


def test_landscape_long_headline_background():
    rec = {
        "status": "APPROVED",
        "brief": {"channel": "LinkedIn"},
        "content": {"headline": "M" * 120, "cta": "A" * 120},
    }
    assert "data:image/png;base64," in creative.render_svg(rec)
    assert struct.unpack(">II", creative.render_card(rec)[16:24]) == (1200, 675)


def test_invalid_content_and_repositories(tmp_path):
    with pytest.raises(ValueError):
        Content("", "x", "x", "x")
    repo = Repository(tmp_path / "studio.sqlite")
    with pytest.raises(KeyError):
        repo.get("unknown")
    with pytest.raises(KeyError):
        repo.review("unknown", "APPROVED", "valid")
    with pytest.raises(ValueError):
        repo.review("unknown", "INVALID", "valid")
    b = default_brief()
    with pytest.raises(ValueError):
        replace(b, budget_cents=True)
    with pytest.raises(ValueError):
        Brief(
            b.product,
            b.audience,
            b.goal,
            b.channel,
            b.tone,
            b.benefit,
            b.offer,
            b.cta,
            100_000_001,
        )


def test_analytics_insufficient_small_counts_and_a_wins():
    with pytest.raises(ValueError):
        analytics.simulate(0)
    small = analytics.ab_test(
        {"impressions": 500, "conversions": 1}, {"impressions": 500, "conversions": 2}
    )
    assert small["status"] == "INSUFFICIENT_DATA"
    a = analytics.ab_test(
        {"impressions": 1000, "conversions": 200},
        {"impressions": 1000, "conversions": 30},
    )
    assert a["winner"] == "A"


def test_llm_contract_and_cli(tmp_path, monkeypatch, capsys):
    model = tmp_path / "fixture.gguf"
    model.write_bytes(b"contract fixture; NOT a trained model")
    received = []

    class Llama:
        def __init__(self, **kwargs):
            assert kwargs["model_path"] == str(model)
            assert kwargs["n_gpu_layers"] == 0

        def create_chat_completion(self, **kwargs):
            received.append(kwargs)
            assert kwargs["response_format"]["type"] == "json_object"
            b = json.loads(kwargs["messages"][1]["content"].split("\n", 1)[1])
            raw = {
                "headline": "Trilha Dados",
                "body": "Aprenda análise.",
                "cta": b["cta"],
                "visual_prompt": "foto",
            }
            return {"choices": [{"message": {"content": json.dumps(raw)}}]}

    monkeypatch.setitem(sys.modules, "llama_cpp", types.SimpleNamespace(Llama=Llama))
    engine = generation.LocalLLMProvider(str(model))
    raw = engine.generate(default_brief())
    assert raw.cta == default_brief().cta
    repaired, changes = generation.normalize_for_review(default_brief(), raw)
    assert (
        evaluate(default_brief(), repaired)["status"] == "READY_FOR_REVIEW"
        and len(changes) == 1
    )
    out = tmp_path / "out"
    monkeypatch.setattr(
        sys, "argv", ["validate_llm", "--model", str(model), "--out", str(out)]
    )
    runpy.run_module("src.validate_llm", run_name="__main__")
    assert len(list(out.glob("llm-*.json"))) == 3
    assert len(received) == 4
    assert "normalized" in capsys.readouterr().out


def test_generation_exact_normalization():
    b = default_brief()
    content = generation.TemplateProvider().generate(b)
    obj, changes = generation.normalize_for_review(b, content)
    assert obj == content and not changes
