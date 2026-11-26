# saas-web — Interface Web React + TypeScript + Vite

Aplicação SPA (Single Page Application) para operação e demonstração visual do **Agente Operacional de Customer Success (CS) B2B**, consumindo a API FastAPI do agente (`http://localhost:8001`).

## Pré-requisitos

- **Node.js 20+** e **npm**
- Serviço `api-saas` rodando em `http://localhost:8002`
- Serviço `saas-agent` rodando em `http://localhost:8001`

## Variáveis de Ambiente

Copie `.env.example` para `.env` caso queira customizar as URLs padrão:

```bash
cp .env.example .env
```

| Variável | Padrão | Descrição |
| :--- | :--- | :--- |
| `VITE_AGENT_API_URL` | `http://localhost:8001` | URL base da API FastAPI do agente |
| `VITE_SAAS_DOCS_URL` | `http://localhost:8002/docs` | Link para o Swagger da API SaaS base |

## Instalação e Execução

```bash
cd saas-web
npm install
npm run dev
```

Acesse a interface em: `http://localhost:5173`

Para gerar e validar o build de produção com checagem estrita de tipos TypeScript:

```bash
npm run build
```

## Estrutura das 4 Abas

1. **Console CS & Grafo ao Vivo**: envio de instruções em linguagem natural (`POST /agent/executar`), atalhos para os 6 cenários oficiais, resolução rápida de ambiguidade, renderização do parecer, visualização interativa do `StateGraph` (`rastro_grafo`), inspetor de `AgentState` e JSON HTTP bruto.
2. **Sistema SaaS & Auditoria (`:8002`)**: exibição em tempo real das empresas, assinaturas, saldos e trilha `auditoria_cs` via `GET /painel/estado-saas`, com comando copiável para reset do banco Docker.
3. **Cenários & Evidências (6)**: executor sequencial ao vivo dos 6 cenários avaliativos com validação automática de `status_operacao`, exportação de JSON e consulta às evidências gravadas em `saas-agent/evidencias/cenarios_executados.json`.
4. **Arquitetura, Prompt & Rubrica**: exibição do `SYSTEM_PROMPT_TEXT`, schemas Pydantic das 3 `@tool`s autorizadas (menor privilégio), lista de ações proibidas, topologia do grafo e checklist dos 10 critérios do edital SCTEC.
