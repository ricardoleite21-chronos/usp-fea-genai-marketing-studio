"""Run real CPU inference, preserve raw output and record deterministic normalization."""

import argparse
import hashlib
import json
import time
from pathlib import Path

from .domain import CHANNELS, default_brief, evaluate
from .generation import PROMPT_VERSION, LocalLLMProvider, normalize_for_review


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("outputs/llm"))
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with args.model.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    engine = LocalLLMProvider(str(args.model))
    summary = []
    for channel in CHANNELS:
        brief = default_brief(channel)
        start = time.monotonic()
        raw = engine.generate(brief)
        elapsed = time.monotonic() - start
        normalized, changes = normalize_for_review(brief, raw)
        result = {
            "channel": channel,
            "provider": engine.name,
            "model": engine.model,
            "sha256": digest,
            "prompt_version": PROMPT_VERSION,
            "brief": brief.as_dict(),
            "content": raw.as_dict(),
            "raw_evaluation": evaluate(brief, raw),
            "normalized_content": normalized.as_dict(),
            "normalization_changes": changes,
            "normalized_evaluation": evaluate(brief, normalized),
            "elapsed_sec": round(elapsed, 2),
        }
        filename = f"llm-{channel.lower().replace('-', '')}.json"
        (args.out / filename).write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        summary.append(
            {
                "channel": channel,
                "raw": result["raw_evaluation"]["status"],
                "normalized": result["normalized_evaluation"]["status"],
                "elapsed_sec": result["elapsed_sec"],
            }
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
