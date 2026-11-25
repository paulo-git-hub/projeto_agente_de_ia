# saas-agent — Camada do Agente Operacional de CS B2B

Módulo responsável pela orquestração do **Agente de IA** em **LangChain + LangGraph** e exposição via **FastAPI** na porta `8001`.

Para visão completa da arquitetura, diagramas Mermaid, regras de negócio e evidências JSON dos 6 cenários executados, consulte o [`README.md` na raiz do repositório](../README.md).

## Execução Rápida

1. Certifique-se de que o serviço `api-saas` esteja ativo em `http://localhost:8002/health`.
2. Copie `.env.example` para `.env` e preencha `GROQ_API_KEY`:
   ```bash
   cp .env.example .env
   ```
3. Instale as dependências e inicie o servidor:
   ```bash
   uv sync
   uv run uvicorn api.server:app --host 0.0.0.0 --port 8001 --reload
   ```
4. Acesse o Swagger UI interativo em `http://localhost:8001/docs` (com exemplos prontos para todos os cenários).

## Testes e Captura de Evidências

```bash
# Suíte completa (tools, grafo LangGraph e API FastAPI)
uv run pytest -v

# Captura HTTP real dos 6 cenários (com servidor ativo na porta 8001)
uv run python scripts/executar_cenarios.py
```
