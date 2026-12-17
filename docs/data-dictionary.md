# Dicionário de dados — experimento sintético

Os 180 registros agregados foram produzidos pelo gerador independente
src/analytics.py, seed 42, 30 dias (25/10–23/11/2024), três canais e duas
variantes balanceadas por dia/canal. Nenhum registro é de cliente real.
O produto fictício custa R$ 199 por conversão simulada.

| Campo | Tipo | Descrição |
|---|---|---|
| day | ISO date | Dia simulado |
| channel | texto | LinkedIn, Instagram, Search |
| variant | A/B | Braço do experimento simulado |
| impressions | inteiro | Impressões independentes simuladas |
| clicks | inteiro | Subconjunto de impressões |
| leads | inteiro | Subconjunto de cliques |
| conversions | inteiro | Subconjunto de leads |
| spend_cents | inteiro | Investimento simulado em centavos |
| revenue_cents | inteiro | Receita simulada em centavos |

Chave: day × channel × variant. Controle: impressions >= clicks >= leads >= conversions >= 0.
Os valores de orçamento do briefing da interface não alteram o histórico sintético.

## Fórmulas

- CTR = cliques / impressões.
- CPC = gasto em reais / cliques.
- Taxa de conversão (primária) = conversões / impressões.
- CPA = gasto em reais / conversões.
- ROAS = receita bruta simulada / gasto em mídia; **não é lucro ou ROI**.
- Lift relativo B/A = (taxa B − taxa A) / taxa A.
- Denominadores nulos recebem None; nunca são substituídos por zero.

Marts SQL agregam numeradores e denominadores antes do cálculo dos KPIs;
médias simples de taxas não são usadas. Teste A/B: diferença entre duas
proporções, teste z bilateral e IC normal de 95%; exige pelo menos dez
sucessos e fracassos em cada braço, horizonte fixo e independência por impressão.
Os parâmetros do gerador favorecem B por construção. Não interprete como
efeito de uma campanha real, persona, texto ou modelo generativo.
