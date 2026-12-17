# Relatório executivo — Trilha Dados (caso fictício)

**Objetivo:** demonstrar planejamento, geração e controle de qualidade de
conteúdo educacional, conectando a tecnologia a indicadores de marketing.

## Resultados de análise (simulação, não campanha real)

| KPI | Resultado sintético |
|---|---:|
| Impressões | 184.316 |
| Cliques | 7.855 |
| Leads | 2.542 |
| Conversões | 693 |
| CTR | 4,26% |
| CPA | R$ 12,39 |
| Gasto em mídia | R$ 8.588,32 |
| Receita bruta fictícia | R$ 137.907,00 |
| ROAS | 16,06x |

A/B: A obteve 251 conversões em 92.158 impressões (0,2724%), B obteve 442
em 92.158 (0,4796%). Diferença = 0,2073 p.p. (IC 95%: 0,1514 a 0,2631 p.p.);
p-valor = 3,62 × 10⁻¹³, lift relativo = 76,10%. O efeito foi definido no
gerador sintético. Não é uma conclusão sobre marketing real ou superioridade
de LLM. Não se tomam decisões de orçamento com esses valores.

## Geração e governança — execução real local

Três peças foram geradas com Qwen2.5-1.5B-Instruct GGUF Q4_K_M.
As três saídas brutas foram bloqueadas pela política de marca ou CTA;
após normalização transparente, duas passaram à revisão humana e uma
continuou bloqueada por promessa inadequada. Este é um exemplo pequeno,
não um benchmark generalizável.

## Recomendação para uso futuro

Após validação humana do conteúdo, planejar experimento real com métrica
primária pré-definida, amostra independente, período fixo e consentimento/
governança adequados. Monitorar qualidade, custo, conversão e falsos positivos
da triagem. Nunca atribuir o efeito fictício ao modelo.

[Evidências analíticas](../examples/analytics_summary.json) ·
[Exemplos de inferência](../examples/llm-linkedin.json) ·
[Governança](governance.md)
