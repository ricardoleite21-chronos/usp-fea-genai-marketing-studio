"""Streamlit interface for fictional campaign planning, review and analytics."""
import json
import os
from pathlib import Path
import pandas as pd
import streamlit as st

from src.analytics import read_csv, aggregate, totals, metrics, ab_test
from src.creative import render_card
from src.domain import Brief, default_brief, CHANNELS, GOALS, TONES
from src.generation import TemplateProvider, LocalLLMProvider, normalize_for_review, make_prompt
from src.repository import Repository

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Trilha Dados | Marketing Studio", page_icon="✦", layout="wide")
st.markdown("""<style>
.block-container {max-width: 1320px;padding-top: 2rem;}
[data-testid="stMetric"] {background:white;border:1px solid #dce7ea;border-radius:12px;padding:16px;}
[data-testid="stSidebar"] {background:#102B3C;}
[data-testid="stSidebar"] * {color:#eaf9f6;}
[data-testid="stSidebar"] [data-baseweb="radio"] * {color:#eaf9f6;}
.stTabs [data-baseweb="tab-list"] {gap:18px;}
</style>""", unsafe_allow_html=True)

repo = Repository(os.getenv("STUDIO_DB_PATH", str(ROOT/"storage"/"studio.sqlite")))
@st.cache_data
def data():
    return read_csv(ROOT/"data"/"campaign_performance_synthetic.csv")

@st.cache_resource(show_spinner=False)
def local_provider(path):
    return LocalLLMProvider(path)

def pct(x):
    return "—" if x is None else f"{100*x:.2f}%".replace(".",",")
def money(x):
    return "—" if x is None else f"R$ {x:,.2f}".replace(",","@").replace(".",",").replace("@",".")
def number(n):
    return f"{n:,}".replace(",",".")

status_label={"READY_FOR_REVIEW":"Aguardando revisão","BLOCKED":"Bloqueado","APPROVED":"Aprovado","REJECTED":"Rejeitado"}

st.sidebar.title("✦ Trilha Dados")
st.sidebar.caption("Marketing Intelligence Studio")
page=st.sidebar.radio("Navegação",["Visão geral","Criar campanha","Revisão e exportação","Experimento A/B","Evidências"],label_visibility="collapsed")
st.sidebar.divider()
st.sidebar.caption("Caso fictício · Métricas sintéticas\n\nNenhuma campanha é publicada automaticamente.")

if page=="Visão geral":
    st.title("Visão geral de campanhas")
    st.caption("Dados sintéticos • 30 dias • 25/10 a 23/11/2024")
    rows=data(); df=pd.DataFrame(rows)
    f1,f2=st.columns([2,1])
    channels=f1.multiselect("Canal", sorted(df.channel.unique()), default=sorted(df.channel.unique()))
    variants=f2.multiselect("Variante",["A","B"],default=["A","B"])
    selected=df[df.channel.isin(channels)&df.variant.isin(variants)]
    if selected.empty:
        st.info("Selecione pelo menos um canal e uma variante.")
        st.stop()
    records=selected.to_dict("records"); t=totals(records); m=metrics(t)
    k=st.columns(4)
    k[0].metric("Impressões",number(t["impressions"]))
    k[1].metric("Conversões",number(t["conversions"]))
    k[2].metric("CTR",pct(m["ctr"]))
    k[3].metric("CPA",money(m["cpa"]))
    k=st.columns(3)
    k[0].metric("Investimento",money(t["spend_cents"]/100))
    k[1].metric("Receita simulada",money(t["revenue_cents"]/100))
    k[2].metric("ROAS",f"{m['roas']:.2f}x" if m["roas"] is not None else "—")
    c1,c2=st.columns([2,1])
    with c1:
        st.subheader("Conversões por dia")
        st.line_chart(selected.groupby("day")["conversions"].sum(),color="#0D8B80")
    with c2:
        st.subheader("Conversões por canal")
        st.bar_chart(selected.groupby("channel")["conversions"].sum(),color="#0D8B80")
    st.subheader("Desempenho por canal")
    mart=aggregate(records)["channel_summary"]
    table=[]
    for x in mart:
        km=metrics(x)
        table.append({"Canal":x["channel"],"Impressões":x["impressions"],"Cliques":x["clicks"],
                      "Conversões":x["conversions"],"CTR":pct(km["ctr"]),"CPA":money(km["cpa"]),
                      "ROAS":f"{km['roas']:.2f}x" if km["roas"] is not None else "—"})
    st.dataframe(pd.DataFrame(table),hide_index=True,width="stretch")
    st.download_button("Exportar recorte CSV",selected.to_csv(index=False),"marketing_sintetico.csv","text/csv")

elif page=="Criar campanha":
    st.title("Criar campanha")
    st.caption("Briefing estruturado → geração → normalização → política automática → revisão humana")
    b=default_brief()
    with st.form("brief"):
        c1,c2=st.columns(2)
        product=c1.text_input("Produto",b.product,max_chars=300)
        audience=c2.text_input("Público (sem dados pessoais)",b.audience,max_chars=300)
        goal=c1.selectbox("Objetivo",GOALS)
        channel=c2.selectbox("Canal",CHANNELS)
        tone=c1.selectbox("Tom de voz",TONES)
        budget=c2.number_input("Orçamento planejado (R$)",0,1_000_000,1500)
        benefit=st.text_input("Benefício comprovável",b.benefit,max_chars=300)
        offer=c1.text_input("Oferta",b.offer,max_chars=300)
        cta=c2.text_input("CTA",b.cta,max_chars=120)
        provider=st.radio("Motor de geração",["Template editorial (sem IA)","LLM local (GGUF)"],horizontal=True)
        submitted=st.form_submit_button("Gerar rascunho",type="primary")
    if submitted:
        try:
            brief=Brief(product,audience,goal,channel,tone,benefit,offer,cta,budget*100)
            engine=TemplateProvider() if provider.startswith("Template") else local_provider(
                os.getenv("STUDIO_MODEL_PATH",str(ROOT/"models"/"qwen2.5-1.5b-instruct-q4_k_m.gguf")))
            with st.spinner("Gerando rascunho..."):
                raw=engine.generate(brief)
                content,changes=normalize_for_review(brief,raw)
                ident=repo.add(brief,content,engine.name,engine.model,raw,changes)
            st.session_state["last_asset"]=ident
            st.success("Rascunho salvo. Revise o conteúdo antes de exportar.")
        except Exception as exc:
            st.error(f"Não foi possível gerar: {exc}")
    if st.session_state.get("last_asset"):
        rec=repo.get(st.session_state["last_asset"])
        st.subheader(rec["content"]["headline"])
        st.write(rec["content"]["body"])
        st.info(f"CTA: {rec['content']['cta']}")
        st.caption(f"Motor: {rec['provider']} · {rec['model']} · {status_label[rec['status']]}")
        with st.expander("Prompt de direção de arte"):
            st.write(rec["content"]["visual_prompt"])
        with st.expander("Rastreabilidade: saída original e normalização"):
            st.json(rec["raw_content"])
            st.write(rec["normalization"])
            st.code(make_prompt(Brief(**rec["brief"])))
            st.json(rec["policy"])

elif page=="Revisão e exportação":
    st.title("Revisão e exportação")
    st.caption("A política é heurística. A aprovação humana deve conferir fatos, linguagem e direção de arte.")
    items=repo.list()
    if not items:
        st.info("Crie uma campanha para começar."); st.stop()
    ids=[i["id"] for i in items]
    by_id={i["id"]:i for i in items}
    key=st.selectbox("Peça",ids,format_func=lambda x: by_id[x]["content"]["headline"]+" · "+status_label[by_id[x]["status"]])
    item=repo.get(key)
    st.subheader(item["content"]["headline"]);st.write(item["content"]["body"])
    st.write("**CTA:** "+item["content"]["cta"])
    st.caption(f"Status: {status_label[item['status']]} · Motor: {item['provider']}")
    with st.expander("Critérios de triagem",expanded=True):
        for name,ok in item["policy"]["rules"].items():
            st.write(("✅ " if ok else "❌ ")+name.replace("_"," "))
    if item["status"] in ("READY_FOR_REVIEW","BLOCKED"):
        with st.form("review"):
            reason=st.text_area("Justificativa de revisão (sem dados pessoais)",max_chars=600)
            confirmed=st.checkbox("Conferi benefícios, oferta, direitos de imagem e adequação da peça.")
            a,b=st.columns(2)
            approve=a.form_submit_button("Aprovar",type="primary",disabled=item["status"]=="BLOCKED")
            reject=b.form_submit_button("Rejeitar")
        if approve or reject:
            try:
                if approve and not confirmed:
                    raise ValueError("Confirme a revisão humana antes de aprovar.")
                repo.review(key,"APPROVED" if approve else "REJECTED",reason)
                st.rerun()
            except ValueError as e:
                st.error(str(e))
    if item["status"]=="APPROVED":
        png=render_card(item)
        st.image(png,caption="Composição editorial demonstrativa • fundo gerado por IA")
        a,b=st.columns(2)
        a.download_button("Baixar peça PNG",png,"criativo-trilha-dados.png","image/png")
        b.download_button("Baixar registro JSON",json.dumps(item,ensure_ascii=False,indent=2),
                          "campanha-aprovada.json","application/json")
    elif item["status"]=="BLOCKED":
        st.warning("Não exportável. Gere outra versão ou rejeite o rascunho.")

elif page=="Experimento A/B":
    st.title("Experimento A/B")
    st.caption("Simulação independente de impressões aleatorizadas, horizonte fixo; métrica primária: conversões por impressão.")
    v={x["variant"]:x for x in aggregate(data())["variant_summary"]}
    result=ab_test(v["A"],v["B"])
    a,b,c=st.columns(3)
    a.metric("Conversão A",pct(result.get("rate_a")))
    b.metric("Conversão B",pct(result.get("rate_b")))
    c.metric("Lift relativo",pct(result.get("relative_lift")))
    st.bar_chart(pd.DataFrame({"Variante":["A","B"],"Conversões":[v["A"]["conversions"],v["B"]["conversions"]]}).set_index("Variante"),color="#0D8B80")
    st.write(f"**p-valor:** {result.get('p_value',float('nan')):.3g}")
    st.write(f"**IC 95% da diferença:** {pct(result.get('ci95_low'))} a {pct(result.get('ci95_high'))} (p.p. de taxa).")
    st.info("Resultado gerado por simulação com efeito definido no gerador. Não comprova desempenho de campanha real ou vantagem causal de um LLM.")

else:
    st.title("Evidências e formação")
    st.write("Curso de Extensão em Inteligência Artificial Generativa em Marketing — FEA-USP, 4 horas, 24/10/2024.")
    st.link_button("Plano oficial USP", "https://uspdigital.usp.br/apolo/apoObterAtividade?cod_oferecimentoatv=128361")
    st.image(str(ROOT/"docs"/"certificates"/"usp-fea-ia-marketing-2024-redacted.png"),width=650)
    st.subheader("Amostras reais de inferência local")
    for p in sorted((ROOT/"examples").glob("llm-*.json")):
        ex=json.loads(p.read_text())
        with st.expander(ex["channel"]+" · "+ex["model"]):
            st.json(ex)
