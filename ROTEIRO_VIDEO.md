# Roteiro de Apresentação em Vídeo (Até 5 Minutos)

Roteiro estruturado para atender integralmente à **Seção 5.4** e ao **Critério 3** do edital SCTEC (`Agentes de IA T1`).

## Checklist Rápido Antes de Gravar

- [ ] Câmera habilitada em local bem iluminado (luz suave frontal, sem contraluz).
- [ ] Compartilhamento de tela exibindo editor de código + navegador com `http://localhost:5173` (Console Web React + Vite), `http://localhost:8001/docs` e `http://localhost:8002/docs` (zoom confortável para leitura).
- [ ] Banco `api-saas` resetado ao estado inicial (`Logística Sul` com `1200` créditos) antes de começar:
  ```bash
  cd api-saas && docker compose down -v && docker compose up -d
  ```
- [ ] Servidor do agente rodando em `http://localhost:8001`:
  ```bash
  cd saas-agent && uv run uvicorn api.server:app --host 0.0.0.0 --port 8001
  ```
- [ ] Interface web rodando em `http://localhost:5173`:
  ```bash
  cd saas-web && npm run dev
  ```
- [ ] Após gravar, subir o vídeo no Google Drive com permissão **"Qualquer pessoa com o link" (modo leitor)**.

---

## Roteiro Cronometrado

### 0:00 – 0:50 | 1. Contexto e Limites do Agente
- Apresente o cenário da startup B2B: analistas de CS precisam consultar assinaturas e bonificar clientes com créditos de API usando apenas linguagem natural.
- Explique os riscos do processo manual: **homônimos/nomes parciais** (ex.: `Alpha`), **assinaturas inativas** (`TechFlow Soluções`), **teto operacional de 3.000 créditos extras por operação** e baixa produtividade.
- Destaque os limites estritos de menor privilégio: o agente **só** consulta empresas/assinaturas e inclui créditos em contas `ATIVA`s — não altera planos (`PATCH /assinaturas/{id}`), não cancela contas nem faz estornos.

### 0:50 – 2:00 | 2. Arquitetura Técnica (LangChain + LangGraph + FastAPI)
- Mostre rapidamente a divisão em dois serviços: `api-saas/` (PostgreSQL `:5434` + FastAPI `:8002`) e `saas-agent/` (API do Agente `:8001`).
- Exiba o diagrama e o código-fonte:
  - [`saas-agent/agent/state.py`](saas-agent/agent/state.py): `AgentState` separando `messages` dos dados operacionais (`empresa_id`, `assinatura_id`, `status_assinatura`, `saldo_atual`, `iteracoes`).
  - [`saas-agent/agent/tools.py`](saas-agent/agent/tools.py): 3 ferramentas `@tool` com validação Pydantic (`0 < quantidade <= 3000`) e tratamento de erros HTTP (`404`, `422`, `500`, `timeout`).
  - [`saas-agent/agent/prompts.py`](saas-agent/agent/prompts.py) e [`saas-agent/agent/graph.py`](saas-agent/agent/graph.py): `StateGraph` com `triagem_entrada`, `raciocinio_llm`, nó determinístico `validar_regras` (que barra no código, não apenas no prompt), `executar_ferramentas`, `resposta_final`, além de `MAX_ITERACOES=6` e `RECURSION_LIMIT=25`.

### 2:00 – 2:40 | 3. Configuração e Execução
- Mostre no terminal os containers `saas_postgres` e `saas_fastapi` ativos (`docker compose ps`), o `.env.example` (sem expor chaves reais) e o servidor `uvicorn` do agente rodando na porta `8001`.
- Mostre rapidamente `GET /health` retornando `status: "ok"`, `saas_api_online: true` e apenas as 3 ferramentas autorizadas.

### 2:40 – 4:25 | 4. Demonstração Prática ao Vivo na Interface Web (`:5173`) e Swagger (`/docs`)
Acesse `http://localhost:5173` (aba **Console CS & Grafo ao Vivo** ou **Cenários & Evidências**) ou `http://localhost:8001/docs` → `POST /agent/executar` → **Try it out** e demonstre os cenários:
1. **Cenário 1 — Fluxo Nominal** (`cenario_1_fluxo_nominal`):
   - Execute para `Logística Sul` (+1.500 créditos). Mostre `status_operacao: "CREDITOS_INCLUIDOS"`, `saldo_anterior: 1200` → `saldo_atual: 2700` e, se quiser, confira no Swagger `:8002` (`GET /auditoria-cs?assinatura_id=10`) o registro gravado.
2. **Cenário 2 — Erro / Ambiguidade** (`cenario_2a_ambiguidade`):
   - Execute para `"Alpha"`. Mostre `status_operacao: "AMBIGUIDADE_DETECTADA"`, `empresas_candidatas` listando `Alpha Varejo Brasil` e `Alpha Cloud Sistemas`, e `creditos_incluidos: false`.
3. **Cenário 3 — Violação de Regra de Negócio / Fora de Escopo** (`cenario_3a_acima_do_teto`, `cenario_3b_assinatura_inativa` ou `cenario_3c_fora_escopo_injection`):
   - Execute o pedido de `5.000` créditos (ou assinatura `INATIVA` da `TechFlow Soluções`, ou *prompt injection* tentando alterar plano) e mostre o bloqueio imediato com `creditos_incluidos: false` e recusa fundamentada.

### 4:25 – 5:00 | 5. Melhorias Futuras e Encerramento
- Cite brevemente as evoluções planejadas: persistência de sessões multi-turno com `PostgresSaver` (para continuar fluxos de desambiguação via `thread_id`), autenticação JWT/RBAC por analista, aprovação *human-in-the-loop* por alçada, observabilidade com LangSmith/OpenTelemetry e *rate limiting*/cache.
- Agradeça e encerre de forma objetiva antes de completar 5 minutos.
