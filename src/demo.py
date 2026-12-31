"""Generate reproducible synthetic analytics and editorial example."""

import argparse
import json
from pathlib import Path

from .analytics import ab_test, aggregate, export_csv, metrics, simulate, totals
from .domain import default_brief, evaluate
from .generation import TemplateProvider

ROOT = Path(__file__).resolve().parents[1]


def build(root=ROOT):
    root = Path(root)
    (root / "examples").mkdir(parents=True, exist_ok=True)
    rows = simulate()
    export_csv(rows, root / "data" / "campaign_performance_synthetic.csv")
    marts = aggregate(rows)
    for name, records in marts.items():
        export_csv(records, root / "examples" / f"{name}.csv")
    v = {x["variant"]: x for x in marts["variant_summary"]}
    outcome = {
        "synthetic": True,
        "seed": 42,
        "rows": len(rows),
        "totals": totals(rows),
        "metrics": metrics(totals(rows)),
        "ab_test": ab_test(v["A"], v["B"]),
    }
    (root / "examples" / "analytics_summary.json").write_text(
        json.dumps(outcome, indent=2), encoding="utf-8"
    )
    p = TemplateProvider()
    b = default_brief()
    c = p.generate(b)
    example = {
        "provider": p.name,
        "model": p.model,
        "brief": b.as_dict(),
        "content": c.as_dict(),
        "evaluation": evaluate(b, c),
    }
    (root / "examples" / "template_example.json").write_text(
        json.dumps(example, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(outcome, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT)
    build(parser.parse_args().out)
