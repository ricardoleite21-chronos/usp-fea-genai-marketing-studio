"""Local marketing studio V2: HTML UI and validated API, without Streamlit."""

import csv
import io
import json
import os
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel, Field, StrictBool, StrictInt, StrictStr

from src.analytics import CHANNELS as DATA_CHANNELS
from src.analytics import ab_test, aggregate, metrics, read_csv, totals
from src.creative import render_card, render_svg
from src.domain import CHANNELS, GOALS, TONES, Brief, default_brief
from src.generation import (
    LocalLLMProvider,
    TemplateProvider,
    make_prompt,
    normalize_for_review,
)
from src.repository import Repository

ROOT = Path(__file__).resolve().parent
STATUS = {
    "READY_FOR_REVIEW": "Aguardando revisão",
    "BLOCKED": "Bloqueado",
    "APPROVED": "Aprovado",
    "REJECTED": "Rejeitado",
}
NAV = [
    ("/", "Visão geral"),
    ("/create", "Criar campanha"),
    ("/review", "Revisão e exportação"),
    ("/ab", "Experimento A/B"),
    ("/evidence", "Evidências"),
]
STYLE = """*{box-sizing:border-box}body{margin:0;font:16px system-ui;color:#153342;background:#f2f7f7;display:grid;grid-template-columns:230px 1fr;min-height:100vh}
aside{background:#102b3c;color:#f0fffb;padding:25px}aside a{display:block;color:#d7f4ef;padding:12px;margin:5px 0;text-decoration:none;border-radius:8px}aside a:hover,aside a.active{background:#0d8b80;color:white}
main{max-width:1200px;width:100%;padding:24px 32px}h1{font-size:32px}h2{font-size:21px}section,details,figure,article{background:white;border:1px solid #d8e5e5;border-radius:12px;padding:18px;margin:12px 0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}.cards article{margin:0}.cards b{display:block;font-size:24px;margin-top:6px;color:#0b766e}.two{display:grid;grid-template-columns:1fr 1fr;gap:20px}
label{display:block;margin:10px 0} input:not([type=checkbox]),select,textarea{display:block;width:100%;padding:10px;border:1px solid #92b0b4;border-radius:6px;font:inherit}fieldset{border:1px solid #dce7ea;border-radius:8px;margin-bottom:12px}fieldset label{display:inline-block;margin:6px 12px}
button,.button{display:inline-block;color:white;background:#0b766e;border:0;border-radius:7px;padding:12px;text-decoration:none;cursor:pointer;margin:4px}button:disabled{opacity:.45;cursor:not-allowed}
table{width:100%;border-collapse:collapse}td,th{text-align:left;border-bottom:1px solid #dce7ea;padding:10px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}svg,img{max-width:100%;height:auto} .notice{color:#345c68}.error{color:#a22}footer{margin-top:24px;color:#48646d}@media(max-width:720px){body,.two{display:block}main{padding:14px}}"""


def esc(value):
    return escape(str(value), quote=True)


def pct(x):
    return "—" if x is None else f"{100 * x:.2f}%".replace(".", ",")


def money(x):
    return (
        "—"
        if x is None
        else f"R$ {x:,.2f}".replace(",", "@").replace(".", ",").replace("@", ".")
    )


def number(n):
    return f"{n:,}".replace(",", ".")


def roas(n):
    return "—" if n is None else f"{n:.2f}x"


def layout(title, body, current):
    nav = "".join(
        f'<a class="{"active" if path == current else ""}" href="{path}">{esc(name)}</a>'
        for path, name in NAV
    )
    return f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} | Trilha Dados</title><style>{STYLE}</style><aside><h2>✦ Trilha Dados</h2>
<p>Marketing Intelligence Studio · V2</p>{nav}<p>Caso fictício · nenhuma campanha é publicada.</p></aside>
<main><h1>{esc(title)}</h1>{body}<footer>Portfólio educacional independente · dados sintéticos · FEA-USP</footer></main></html>"""


def cards(items):
    return (
        '<div class="cards">'
        + "".join(f"<article>{esc(k)}<b>{esc(v)}</b></article>" for k, v in items)
        + "</div>"
    )


def table(rows):
    keys = list(rows[0])
    header = "".join(f"<th>{esc(k)}</th>" for k in keys)
    body = "".join(
        "<tr>" + "".join(f"<td>{esc(row[k])}</td>" for k in keys) + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>"


def chart(rows, key, line=False):
    width, height = 620, 220
    points = [r["conversions"] for r in rows]
    scale = max(1, max(points))
    coords = [
        (35 + 550 * i / max(1, len(rows) - 1), 180 - 150 * v / scale)
        for i, v in enumerate(points)
    ]
    if line:
        plots = (
            '<polyline fill="none" stroke="#0d8b80" stroke-width="3" points="'
            + " ".join(f"{x},{y}" for x, y in coords)
            + '"/>'
        )
        labels = [0, len(rows) - 1] if len(rows) > 1 else [0]
    else:
        plots = ""
        for i, v in enumerate(points):
            x = 35 + i * 550 / len(rows)
            h = 150 * v / scale
            plots += f'<rect fill="#0d8b80" x="{x}" y="{180 - h}" width="{400 / len(rows)}" height="{h}" rx="3"/><text x="{x}" y="{175 - h}" font-size="12">{v}</text>'
        coords = [(35 + i * 550 / len(rows), 0) for i in range(len(rows))]
        labels = range(len(rows))
    texts = "".join(
        f'<text x="{coords[i][0]}" y="204" font-size="12">{esc(rows[i][key])}</text>'
        for i in labels
    )
    return f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Conversões"><path d="M30 180 H605" stroke="#a9c5c7"/>{plots}{texts}</svg>'


def dump(value):
    return f"<pre>{esc(json.dumps(value, ensure_ascii=False, indent=2))}</pre>"


@lru_cache(maxsize=1)
def local_provider(path):
    return LocalLLMProvider(path)


class BriefInput(BaseModel):
    product: StrictStr = Field(max_length=300)
    audience: StrictStr = Field(max_length=300)
    goal: StrictStr
    channel: StrictStr
    tone: StrictStr
    benefit: StrictStr = Field(max_length=300)
    offer: StrictStr = Field(max_length=300)
    cta: StrictStr = Field(max_length=120)
    budget_cents: StrictInt


class GenerationInput(BaseModel):
    brief: BriefInput
    provider: Literal["template", "local_llm"] = "template"


class ReviewInput(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    rationale: str = Field(max_length=600)
    confirmed: StrictBool = False


def create_app(db_path=None, model_path=None):
    studio = FastAPI(title="Trilha Dados Marketing Studio V2", version="2.0")
    repo = Repository(
        db_path or os.getenv("STUDIO_DB_PATH", str(ROOT / "storage" / "studio.sqlite"))
    )
    path = str(
        model_path
        or os.getenv(
            "STUDIO_MODEL_PATH",
            str(ROOT / "models" / "qwen2.5-1.5b-instruct-q4_k_m.gguf"),
        )
    )
    rows = read_csv(ROOT / "data" / "campaign_performance_synthetic.csv")

    def get(ident):
        try:
            return repo.get(ident)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Peça não localizada.") from exc

    def approved(ident):
        rec = get(ident)
        if rec["status"] != "APPROVED":
            raise HTTPException(
                status_code=409, detail="Exportação exige aprovação humana."
            )
        return rec

    def selected(channel, variant, filtered):
        channels = (channel or []) if filtered else DATA_CHANNELS
        variants = (variant or []) if filtered else ("A", "B")
        return [
            r for r in rows if r["channel"] in channels and r["variant"] in variants
        ]

    @studio.get("/", response_class=HTMLResponse)
    def home(
        channel: Annotated[list[str] | None, Query()] = None,
        variant: Annotated[list[str] | None, Query()] = None,
        filtered: bool = False,
    ):
        current = selected(channel, variant, filtered)
        chosen_channels = (channel or []) if filtered else DATA_CHANNELS
        chosen_variants = (variant or []) if filtered else ("A", "B")
        options = "".join(
            f'<label><input name="channel" type="checkbox" value="{esc(c)}" {"checked" if c in chosen_channels else ""}> {esc(c)}</label>'
            for c in DATA_CHANNELS
        )
        options += "".join(
            f'<label><input name="variant" type="checkbox" value="{v}" {"checked" if v in chosen_variants else ""}> Variante {v}</label>'
            for v in ("A", "B")
        )
        body = f'<p class="notice">30 dias de dados sintéticos.</p><form method="get"><input type="hidden" name="filtered" value="true"><fieldset><legend>Filtrar</legend>{options}<button>Aplicar</button></fieldset></form>'
        if not current:
            return layout(
                "Visão geral de campanhas",
                body + "<p>Selecione pelo menos um canal e uma variante.</p>",
                "/",
            )
        t, m = totals(current), metrics(totals(current))
        body += cards(
            [
                ("Impressões", number(t["impressions"])),
                ("Conversões", number(t["conversions"])),
                ("CTR", pct(m["ctr"])),
                ("CPA", money(m["cpa"])),
                ("Investimento", money(t["spend_cents"] / 100)),
                ("Receita simulada", money(t["revenue_cents"] / 100)),
                ("ROAS", roas(m["roas"])),
            ]
        )
        marts = aggregate(current)
        body += f'<div class="two"><section><h2>Conversões por dia</h2>{chart(marts["daily_summary"], "day", True)}</section><section><h2>Conversões por canal</h2>{chart(marts["channel_summary"], "channel")}</section></div>'
        from urllib.parse import urlencode

        qs = urlencode(
            {
                "filtered": "true",
                "channel": list(chosen_channels),
                "variant": list(chosen_variants),
            },
            doseq=True,
        )
        body += (
            "<section><h2>Desempenho por canal</h2>"
            + table(
                [
                    {
                        "Canal": x["channel"],
                        "Impressões": x["impressions"],
                        "Cliques": x["clicks"],
                        "Conversões": x["conversions"],
                        "CTR": pct(metrics(x)["ctr"]),
                        "CPA": money(metrics(x)["cpa"]),
                        "ROAS": roas(metrics(x)["roas"]),
                    }
                    for x in marts["channel_summary"]
                ]
            )
            + f'<a class="button" href="/api/analytics.csv?{esc(qs)}">Exportar recorte CSV</a></section>'
        )
        return layout("Visão geral de campanhas", body, "/")

    @studio.get("/api/analytics.csv")
    def csv_export(
        channel: Annotated[list[str] | None, Query()] = None,
        variant: Annotated[list[str] | None, Query()] = None,
        filtered: bool = False,
    ):
        current = selected(channel, variant, filtered)
        if not current:
            raise HTTPException(status_code=400, detail="Recorte vazio.")
        stream = io.StringIO()
        writer = csv.DictWriter(stream, fieldnames=list(current[0]))
        writer.writeheader()
        writer.writerows(current)
        return Response(
            stream.getvalue(),
            media_type="text/csv",
            headers={
                "Content-Disposition": "attachment; filename=marketing_sintetico.csv"
            },
        )

    @studio.get("/create", response_class=HTMLResponse)
    def create_page():
        b = default_brief()
        fields = [
            ("product", "Produto", b.product),
            ("audience", "Público", b.audience),
            ("benefit", "Benefício comprovável", b.benefit),
            ("offer", "Oferta", b.offer),
            ("cta", "CTA", b.cta),
        ]
        body = '<section><p>Briefing → geração → triagem → aprovação humana</p><form id="brief"><div class="two">'
        for name, label, value in fields:
            body += f'<label>{esc(label)}<input name="{name}" value="{esc(value)}" required maxlength="{120 if name == "cta" else 300}"></label>'
        for name, label, values in [
            ("goal", "Objetivo", GOALS),
            ("channel", "Canal", CHANNELS),
            ("tone", "Tom de voz", TONES),
        ]:
            body += (
                f'<label>{label}<select name="{name}">'
                + "".join(f"<option>{esc(v)}</option>" for v in values)
                + "</select></label>"
            )
        body += """<label>Orçamento planejado (R$)<input type="number" name="budget" value="1500" min="0" max="1000000" step=".01" required></label>
<label>Motor de geração<select name="provider"><option value="template">Template editorial (sem IA)</option><option value="local_llm">LLM local (GGUF)</option></select></label></div><button>Gerar rascunho</button><p id="message" role="status"></p></form></section>
<script>document.querySelector("#brief").addEventListener("submit",async e=>{e.preventDefault();const f=Object.fromEntries(new FormData(e.target));const provider=f.provider;delete f.provider;f.budget_cents=Math.round(Number(f.budget)*100);delete f.budget;const msg=document.querySelector("#message");msg.textContent="Gerando rascunho…";try{const r=await fetch("/api/assets",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({brief:f,provider})});const d=await r.json();if(r.ok){location.href="/review/"+encodeURIComponent(d.id)}else{msg.textContent=typeof d.detail==="string"?d.detail:JSON.stringify(d.detail)}}catch{msg.textContent="Falha de comunicação."}});</script>"""
        return layout("Criar campanha", body, "/create")

    @studio.post("/api/assets", status_code=201)
    def generate(payload: GenerationInput):
        try:
            brief = Brief(**payload.brief.model_dump())
            provider = (
                TemplateProvider()
                if payload.provider == "template"
                else local_provider(path)
            )
            raw = provider.generate(brief)
            normalized, changes = normalize_for_review(brief, raw)
            ident = repo.add(
                brief, normalized, provider.name, provider.model, raw, changes
            )
        except (ImportError, FileNotFoundError, RuntimeError) as exc:
            raise HTTPException(
                status_code=503,
                detail="LLM local indisponível; confira modelo e dependências. Nenhum template foi usado.",
            ) from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(
                status_code=422,
                detail="Resposta ou briefing inválido; nada foi publicado.",
            ) from exc
        return get(ident)

    @studio.get("/api/assets")
    def list_assets():
        return repo.list()

    @studio.get("/review", response_class=HTMLResponse)
    def review_list():
        items = repo.list()
        links = "".join(
            f'<li><a href="/review/{esc(x["id"])}">{esc(x["content"]["headline"])}</a> · {esc(STATUS[x["status"]])}</li>'
            for x in items
        )
        return layout(
            "Revisão e exportação",
            f"<section><ul>{links}</ul></section>"
            if items
            else "<p>Crie uma campanha para começar.</p>",
            "/review",
        )

    @studio.get("/review/{ident}", response_class=HTMLResponse)
    def review_page(ident: str):
        x = get(ident)
        c = x["content"]
        state = x["status"]
        body = f"<section><p>Rascunho salvo · {esc(STATUS[state])} · {esc(x['provider'])}</p><h2>{esc(c['headline'])}</h2><p>{esc(c['body'])}</p><b>CTA: {esc(c['cta'])}</b><p>{esc(c['visual_prompt'])}</p></section>"
        body += (
            "<details open><summary>Critérios de triagem</summary>"
            + dump(x["policy"])
            + "</details>"
        )
        body += (
            "<details><summary>Saída original, normalização e briefing</summary>"
            + dump(x["raw_content"])
            + dump(x["normalization"])
            + f"<pre>{esc(make_prompt(Brief(**x['brief'])))}</pre></details>"
        )
        if state in ("READY_FOR_REVIEW", "BLOCKED"):
            body += f"""<section><p>Confira fatos, oferta, direitos de imagem e adequação.</p><form id="review"><label>Justificativa (sem dados pessoais)<textarea name="rationale" required maxlength="600"></textarea></label><label><input type="checkbox" name="confirmed"> Conferi os critérios humanos</label><button name="decision" value="APPROVED" {"disabled" if state == "BLOCKED" else ""}>Aprovar</button><button name="decision" value="REJECTED">Rejeitar</button><p id="message" role="status"></p></form></section>
<script>document.querySelector("#review").addEventListener("submit",async e=>{{e.preventDefault();const f=new FormData(e.target);const body={{decision:e.submitter.value,rationale:f.get("rationale"),confirmed:f.has("confirmed")}};const r=await fetch("/api/assets/{esc(ident)}/review",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:JSON.stringify(body)}});if(r.ok)location.reload();else{{const d=await r.json();document.querySelector("#message").textContent=typeof d.detail==="string"?d.detail:JSON.stringify(d.detail)}}}});</script>"""
        if state == "BLOCKED":
            body += "<p>Não exportável. Gere outra versão ou rejeite.</p>"
        if state == "APPROVED":
            body += f'<section><img src="/api/assets/{esc(ident)}/png" alt="Peça aprovada"><a class="button" href="/api/assets/{esc(ident)}/png" download>Baixar PNG</a><a class="button" href="/api/assets/{esc(ident)}/svg" download>Baixar SVG</a><a class="button" href="/api/assets/{esc(ident)}/json" download>Baixar JSON</a></section>'
        body += '<a href="/review">Todas as peças</a>'
        return layout("Revisão e exportação", body, "/review")

    @studio.post("/api/assets/{ident}/review")
    def review(ident: str, payload: ReviewInput):
        if payload.decision == "APPROVED" and not payload.confirmed:
            raise HTTPException(
                status_code=422, detail="Confirme a revisão humana antes de aprovar."
            )
        get(ident)
        try:
            repo.review(ident, payload.decision, payload.rationale)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return get(ident)

    @studio.get("/api/assets/{ident}/png")
    def png(ident: str):
        return Response(
            render_card(approved(ident)),
            media_type="image/png",
            headers={
                "Content-Disposition": "inline; filename=criativo-trilha-dados.png"
            },
        )

    @studio.get("/api/assets/{ident}/svg")
    def svg(ident: str):
        return Response(
            render_svg(approved(ident)),
            media_type="image/svg+xml",
            headers={
                "Content-Disposition": "attachment; filename=criativo-trilha-dados.svg"
            },
        )

    @studio.get("/api/assets/{ident}/json")
    def export_json(ident: str):
        return Response(
            json.dumps(approved(ident), ensure_ascii=False, indent=2),
            media_type="application/json",
            headers={
                "Content-Disposition": "attachment; filename=campanha-aprovada.json"
            },
        )

    @studio.get("/ab", response_class=HTMLResponse)
    def experiment():
        v = {x["variant"]: x for x in aggregate(rows)["variant_summary"]}
        result = ab_test(v["A"], v["B"])
        body = (
            '<p class="notice">Simulação aleatorizada; não mede desempenho real.</p>'
            + cards(
                [
                    ("Conversão A", pct(result.get("rate_a"))),
                    ("Conversão B", pct(result.get("rate_b"))),
                    ("Lift relativo", pct(result.get("relative_lift"))),
                ]
            )
        )
        body += f"<section>{chart(list(v.values()), 'variant')}<p>p-valor: {result['p_value']:.3g}</p><p>IC 95% da diferença: {pct(result['ci95_low'])} a {pct(result['ci95_high'])} (p.p. de taxa)</p></section>"
        return layout("Experimento A/B", body, "/ab")

    @studio.get("/evidence", response_class=HTMLResponse)
    def evidence():
        body = '<section><p>Extensão FEA-USP, IA Generativa em Marketing, 4 horas, 24/10/2024.</p><a href="https://uspdigital.usp.br/apolo/apoObterAtividade?cod_oferecimentoatv=128361">Plano oficial</a><img src="/certificate" alt="Certificado com dados suprimidos"></section>'
        for p in sorted((ROOT / "examples").glob("llm-*.json")):
            ex = json.loads(p.read_text(encoding="utf-8"))
            body += f"<details><summary>{esc(ex['channel'])} · {esc(ex['model'])} (inferência histórica)</summary>{dump(ex)}</details>"
        return layout("Evidências e formação", body, "/evidence")

    @studio.get("/certificate")
    def certificate():
        return FileResponse(
            ROOT / "docs/certificates/usp-fea-ia-marketing-2024-redacted.png",
            media_type="image/png",
        )

    return studio


app = create_app()
