# GenAI Marketing Intelligence Studio | FEA-USP

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)
![Qwen](https://img.shields.io/badge/Qwen2.5-Local%20LLM-615CED)
![SQLite](https://img.shields.io/badge/SQLite-Auditoria-003B57?logo=sqlite&logoColor=white)
![Tests](https://img.shields.io/badge/Testes%20locais-29%20aprovados-238636)
![Data](https://img.shields.io/badge/Dados-Sint%C3%A9ticos-64748B)
![FEA-USP](https://img.shields.io/badge/FEA--USP-Extens%C3%A3o%20%7C%204h-005A9C)
[![License](https://img.shields.io/badge/Licen%C3%A7a-MIT-2D6A4F)](LICENSE)

Projeto autoral de portfólio que conecta **IA generativa, inteligência de marketing, análise de dados e governança de conteúdo**. Desenvolvido como aplicação complementar independente à formação de extensão universitária *Inteligência Artificial Generativa em Marketing*, da Faculdade de Economia, Administração, Contabilidade e Atuária da Universidade de São Paulo (FEA-USP).

**Autor:** Ricardo Oliveira Junqueira Leite

---

## 1. Contexto e objetivo

A organização fictícia **Trilha Dados** oferece formação em análise de dados. O desafio é desenvolver peças para diferentes canais, avaliar sua aderência editorial, exigir aprovação humana e acompanhar indicadores de marketing de forma reproduzível, sem expor dados pessoais nem acionar campanhas reais.

O projeto separa a geração efetiva por um LLM local da geração determinística por template. A base de desempenho é sintética; não representa resultados de clientes, empregadores ou da USP.

## 2. Formação e certificado

| Informação | Detalhe |
|---|---|
| Instituição | Universidade de São Paulo — FEA |
| Curso | Inteligência Artificial Generativa em Marketing |
| Modalidade | Extensão universitária — difusão (a distância) |
| Carga horária | 4 horas |
| Realização | 24/10/2024 |
| Emissão do certificado | 28/11/2024 |
| Evidência | [Certificado com dados pessoais suprimidos](docs/certificates/usp-fea-ia-marketing-2024-redacted.png) |
| Plano oficial | [Sistema Apolo USP](https://uspdigital.usp.br/apolo/apoObterAtividade?cod_oferecimentoatv=128361) |

Consulte a [matriz de alinhamento curricular](docs/course-alignment.md). O documento comprova a conclusão da formação, não a realização deste projeto como atividade oficial do curso.

## 3. Funcionalidades

- **Briefing:** objetivo, canal, público, produto, tom de voz, benefício, oferta, CTA e orçamento planejado.
- **Geração:** template editorial offline ou Qwen2.5-1.5B-Instruct quantizado (GGUF), com inferência em CPU sem API.
- **Governança:** normalização explícita de campos controlados, triagem heurística, registro da saída original e aprovação humana obrigatória.
- **Criação visual:** composição em Pillow sobre fundo previamente gerado por IA, com exportação PNG e JSON após aprovação.
- **Marketing analytics:** indicadores CTR, CPA, ROAS e conversões, filtros por canal/variante, exportação CSV e consultas SQL.
- **Experimentação:** teste A/B de duas proporções, intervalo de confiança e lift relativo em dados de simulação.
- **Rastreabilidade:** persistência SQLite das decisões editoriais e evidências da inferência local.

## 4. Arquitetura

```mermaid
flowchart TD
    A[Briefing] --> B{Motor de geração}
    B --> C[Template editorial]
    B --> D[Qwen local GGUF]
    C --> E[Saída original registrada]
    D --> E
    E --> F[Normalização e triagem]
    F --> G{Apta para revisão?}
    G -->|Não| H[Bloqueio]
    G -->|Sim| I[Revisão humana]
    I -->|Rejeitar| J[Rejeitada]
    I -->|Aprovar| K[Exportação PNG e JSON]
    E --> L[(SQLite)]
    F --> L
    I --> L
    M[Base sintética de desempenho] --> N[SQL e métricas]
    N --> O[Dashboard e A/B]
```

## 5. Prévia da aplicação

### Dashboard analítico

![Dashboard do Marketing Studio com dados sintéticos](docs/assets/dashboard-preview.png)

### Briefing e geração

![Formulário de criação de campanha](docs/assets/campaign-preview.png)

### Peça de exemplo

![Peça demonstrativa de marketing educacional](docs/assets/creative-example.png)

O fundo foi produzido por IA durante o desenvolvimento. A composição e as sobreposições textuais foram realizadas localmente pelo código. O exemplo de aprovação é uma simulação de revisão, não uma publicação publicitária.

## 6. Executar localmente

Requer Python 3.12 recomendado. Na raiz do repositório, crie um ambiente virtual:

```bash
python -m venv .venv
```

Ative no Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Ou em Linux/macOS:

```bash
source .venv/bin/activate
```

Instale as dependências, gere os dados e execute a aplicação:

```bash
python -m pip install -r requirements.txt
python -m src.demo
python -m streamlit run app.py
```

Acesse o endereço apresentado pelo Streamlit. O modo template já funciona sem internet, chave de API ou pesos de modelo depois que as dependências forem instaladas. O SQLite é criado automaticamente em `storage/`.

Para reproduzir exatamente as versões diretas usadas na avaliação, use `requirements-validated.txt` no lugar de `requirements.txt`.

### Inferência generativa real

Instale o motor opcional e baixe o peso GGUF seguindo [o guia de inferência local](docs/local-llm.md). O peso de aproximadamente 1,1 GB não está no repositório.

```bash
python -m src.validate_llm --model models/qwen2.5-1.5b-instruct-q4_k_m.gguf
```

O comando preserva as saídas em `outputs/llm/`. Selecione **LLM local (GGUF)** em Criar campanha para usar a inferência na aplicação.

## 7. Resultados e evidências

### Geração efetivamente executada em CPU

| Canal | Saída original | Após normalização | Evidência |
|---|---|---|---|
| LinkedIn | Bloqueada | Apta à revisão | [JSON](examples/llm-linkedin.json) |
| Instagram | Bloqueada | Apta à revisão | [JSON](examples/llm-instagram.json) |
| E-mail | Bloqueada | Bloqueada | [JSON](examples/llm-email.json) |

As três saídas originais falharam em regras exatas de marca ou CTA. Duas passaram à revisão após normalização transparente dos campos controlados. A terceira continuou bloqueada por alegação inadequada. Nenhum conteúdo foi publicado. Essas três amostras não constituem um benchmark do modelo.

### Análise de desempenho — exclusivamente sintética

| Indicador | Resultado da simulação |
|---|---:|
| Impressões | 184.316 |
| Cliques | 7.855 |
| Leads | 2.542 |
| Conversões | 693 |
| CTR | 4,26% |
| CPA | R$ 12,39 |
| ROAS | 16,06x |

São 180 registros (30 dias × 3 canais × 2 variantes), gerados com semente fixa. O cenário B obteve maior conversão por construção do simulador; não há evidência de superioridade causal de um criativo ou modelo.

[Relatório executivo](docs/executive-report.md) · [Dicionário de dados](docs/data-dictionary.md) · [Resultados JSON](examples/analytics_summary.json)

## 8. Organização do repositório

```text
.
├── .github/workflows/       # CI de testes e reprodução dos dados
├── .streamlit/              # Tema da interface
├── app.py                   # Aplicação Streamlit
├── src/
│   ├── domain.py            # Briefing, conteúdo e regras
│   ├── generation.py        # Template, LLM e normalização
│   ├── repository.py        # Persistência e revisão
│   ├── analytics.py         # Simulação, indicadores e A/B
│   ├── creative.py          # Composição e exportação
│   ├── demo.py              # Dados e resultados reproduzíveis
│   └── validate_llm.py      # Validação real com modelo local
├── data/                    # Dataset sintético
├── sql/                     # Consultas analíticas SQLite
├── tests/                   # Testes de domínio, SQL, exportação e UI
├── examples/                # Evidências JSON e CSV
├── docs/                    # Certificado, capturas, metodologia e qualidade
├── models/                  # Instruções de download do GGUF
├── requirements.txt
├── requirements-local-llm.txt
└── LICENSE
```

## 9. Qualidade e governança

```bash
python -m unittest discover -s tests -v
```

**29 testes aprovados localmente**, incluindo restrições de dados, reconciliação SQL, regras de conteúdo, rastreabilidade, bloqueio de exportação e fluxo de interface Streamlit. Inferência real também validada separadamente. GitHub Actions está configurado para executar a suíte e verificar a reprodutibilidade dos resultados após o primeiro push; não foi executado remotamente.

[Relatório de validação](docs/quality-assessment.md) · [Log dos testes](docs/test-results.txt) · [Governança e limites](docs/governance.md)

O aplicativo é um laboratório local de usuário único. Não é um serviço de publicação nem um sistema pronto para produção. Não introduza informações identificáveis ou sigilosas.

## 10. Referências

- [FEA-USP — oferta de 2024 no Apolo](https://uspdigital.usp.br/apolo/apoObterCurso?cod_curso=120400048&cod_edicao=24001&numseqofeedi=1)
- [Qwen — modelo e pesos GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF)
- [llama-cpp-python](https://github.com/abetlen/llama-cpp-python)
- [Streamlit](https://streamlit.io/)
- [AWS Samples — marketing content with GenAI](https://github.com/aws-samples/sample-marketing-content-with-gen-ai)
- [AWS Samples — multimodal social media content generator](https://github.com/aws-samples/Build-a-multimodal-social-media-content-generator-using-Amazon-Bedrock)
- [Google Cloud — generative AI samples](https://github.com/GoogleCloudPlatform/generative-ai)

As referências oferecem contexto técnico; o código deste projeto foi implementado independentemente.

## Licença

Código original sob [licença MIT](LICENSE). Certificado, marcas de terceiros e pesos do modelo não são abrangidos pela licença do código.
