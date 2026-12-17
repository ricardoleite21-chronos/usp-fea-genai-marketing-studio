"""Generate reproducible synthetic analytics and editorial example."""
import json
from pathlib import Path
from .domain import default_brief,evaluate
from .generation import TemplateProvider
from .analytics import simulate,aggregate,export_csv,totals,metrics,ab_test

ROOT=Path(__file__).resolve().parents[1]


def build():
    rows=simulate()
    export_csv(rows,ROOT/"data"/"campaign_performance_synthetic.csv")
    marts=aggregate(rows)
    for name,records in marts.items():
        export_csv(records,ROOT/"examples"/f"{name}.csv")
    v={x["variant"]:x for x in marts["variant_summary"]}
    outcome={"synthetic":True,"seed":42,"rows":len(rows),"totals":totals(rows),
             "metrics":metrics(totals(rows)),"ab_test":ab_test(v["A"],v["B"])}
    (ROOT/"examples"/"analytics_summary.json").write_text(json.dumps(outcome,indent=2),encoding="utf-8")
    p=TemplateProvider()
    b=default_brief()
    c=p.generate(b)
    example={"provider":p.name,"model":p.model,"brief":b.as_dict(),"content":c.as_dict(),"evaluation":evaluate(b,c)}
    (ROOT/"examples"/"template_example.json").write_text(json.dumps(example,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(outcome,indent=2))


if __name__=="__main__":
    build()
