# Avaliação de qualidade

**Data:** 17/12/2026 · **Escopo:** laboratório local, não ambiente de produção.

## Execuções verificadas

| Componente | Estado | Evidência |
|---|---|---|
| Dados sintéticos e reprodução dos CSV/JSON | Validado | 180 registros, semente 42; hashes dos arquivos analíticos iguais após nova geração |
| Métricas de marketing e SQL | Validado | Reconciliação de agregados, restrições, denominador zero |
| Teste A/B | Validado | Amostra sintética balanceada; casos idêntico, diferença e amostra insuficiente |
| Regras editoriais, normalização e auditoria | Validado | Casos positivos e negativos em testes |
| Inferência Qwen em CPU | Validado | 3 chamadas reais em português, repetidas em uma segunda execução |
| Revisão humana e PNG/JSON | Validado | Teste de fluxo de interface, persistência e bloqueio de exportação; peça de exemplo |
| Interface Streamlit | Validado | AppTest e navegador Chromium local; capturas na pasta assets/ |
| CI GitHub Actions | Configurado | Workflow disponível; execução remota ocorre após publicação pelo usuário |
| Campanha real e impacto comercial | Fora de escopo | Dados 100% sintéticos; não houve publicação nem anúncios |

## Testes executados

```bash
python -m unittest discover -s tests -v
```

**29 de 29 aprovados.** Consulte [test-results.txt](test-results.txt).

- 10 testes de analytics, SQL, restrições e A/B
- 11 testes de domínio, briefing, prompt e normalização
- 7 testes do repositório, revisão e exportação
- 1 teste de integração da UI

Ambiente: Linux x86_64 / Python 3.12.16, Streamlit 1.68.0, pandas 3.1.2,
Pillow 13.0.0, llama-cpp-python 0.3.38 (validação opcional).
O modelo real utilizado foi Qwen2.5-1.5B-Instruct Q4_K_M.
O ambiente de execução remota no GitHub e sistemas Windows/macOS não foram
testados diretamente.

## Inferência repetida

```bash
python -m src.validate_llm --model models/qwen2.5-1.5b-instruct-q4_k_m.gguf
```

| Canal | Saída bruta | Normalizada | Duração na segunda execução |
|---|---|---|---:|
| LinkedIn | BLOCKED | READY_FOR_REVIEW | 8,22 s |
| Instagram | BLOCKED | READY_FOR_REVIEW | 11,89 s |
| E-mail | BLOCKED | BLOCKED | 10,09 s |

O tempo é específico do ambiente e não representa SLA. A normalização
não é uma aprovação: o conteúdo precisa ser revisado por uma pessoa.
As evidências da primeira execução estão em examples/llm-*.json.
O modelo é pequeno e cometeu erros de marca/CTA e de alegação. O teste
comprova a execução e a capacidade de bloquear conteúdo conforme regras,
não a qualidade universal de textos do modelo.

## Limitações conscientes

- Não existe integração com plataformas de compra de mídia ou envio de e-mail.
- A aplicação não gera imagens dinamicamente com um modelo de difusão:
  usa fundo gerado por IA no desenvolvimento e composição editorial local.
- A triagem textual é heurística e não substitui revisão humana ou compliance.
- SQLite local e interface sem autenticação não são adequados a uso multiusuário.
- As métricas demonstram metodologia, não conversão de uma campanha real.
- O certificado foi tratado de forma irreversível para publicação pública:
  os dados pessoais e o código de controle foram ocultados.
- A licença MIT cobre o código original, sem transferir direitos sobre o
  certificado, as marcas ou os pesos de modelo.
