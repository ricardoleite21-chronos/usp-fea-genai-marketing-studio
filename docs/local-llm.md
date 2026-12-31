# Inferência local em CPU

Motor efetivamente validado: **Qwen2.5-1.5B-Instruct GGUF Q4_K_M**, executado
com llama-cpp-python 0.3.38, sem chave de API e sem GPU. Fonte:
https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF

O modelo não é distribuído junto ao projeto (~1,1 GB). Consulte sua licença
no repositório original antes do download. Reserve aproximadamente 4 GB de
memória livre para a execução (o consumo varia com contexto e plataforma).

## Instalação

```bash
python -m pip install -c constraints-ci.txt -r requirements.txt
python -m pip install --only-binary=:all: -c constraints-ci.txt -r requirements-local-llm.txt --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

Para sistemas sem wheel compatível pode ser necessário compilar o pacote;
consulte https://github.com/abetlen/llama-cpp-python. O ambiente validado foi
Linux x86_64 + Python 3.12.

Baixe o arquivo GGUF original na pasta models/:
https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf

Confirme o SHA-256 da revisão usada na validação:

```text
6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e
```

Se o arquivo estiver em outro local, configure STUDIO_MODEL_PATH. No PowerShell:
`$env:STUDIO_MODEL_PATH="C:\\caminho\\modelo.gguf"`.

```bash
python -m src.validate_llm --model models/qwen2.5-1.5b-instruct-q4_k_m.gguf
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Em Criar campanha, escolha LLM local (GGUF). Saída bruta, normalização
determinística e triagem são salvas no SQLite. Uma falha não aciona
automaticamente o template, para preservar rastreabilidade.

## Limites e evidências

As três respostas dos arquivos examples/llm-*.json foram produzidas em
inferência local real. Todas foram bloqueadas antes da normalização por
inconsistências exatas de CTA ou marca. Após canonicalização transparente,
duas ficaram aptas para revisão e uma permaneceu bloqueada por alegação
não sustentada. Nenhuma foi publicada. O modelo pequeno não é um especialista
em marketing e a triagem não mede veracidade ou segurança integral.

Os resultados podem variar com versão do motor, ambiente e amostragem;
não se exige reprodução bit a bit de uma resposta gerativa.

**V2 (31/12/2026):** mesma revisão de pesos e três inferências CPU novamente executadas. Consulte [a revalidação](llm-v2-recheck.json). O workflow executa testes de contrato sem o peso; nenhum conteúdo é enviado a API externa.
