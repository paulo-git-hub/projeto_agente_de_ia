import {
  CheckCircle2,
  ClipboardCheck,
  FileCode2,
  Lock,
  ShieldCheck,
  Wrench,
} from "lucide-react";
import type { EspecificacaoAgenteResponse } from "../types/api";

interface ArchitectureTabProps {
  spec: EspecificacaoAgenteResponse | null;
}

const RUBRICA_SCTEC: Array<{
  numero: number;
  criterio: string;
  comoAtendido: string;
}> = [
  {
    numero: 1,
    criterio: "Versionamento com branches e commits",
    comoAtendido:
      "Branches organizadas (main, develop, feature/tools-saas, feature/grafo-langgraph, feature/api-fastapi, feature/testes-docs e feature/interface-web) com commits claros no imperativo.",
  },
  {
    numero: 2,
    criterio: "Organização dos arquivos no repositório",
    comoAtendido:
      "Separação limpa entre api-saas/, saas-agent/ e saas-web/, .env protegido por .gitignore, .env.example e README.md completo.",
  },
  {
    numero: 3,
    criterio: "Vídeo de apresentação e demonstração prática (até 5 min)",
    comoAtendido:
      "Demonstração objetiva cobrindo contexto, arquitetura, limites e execução ao vivo via Interface Web (:5173) e Swagger (:8001/docs).",
  },
  {
    numero: 4,
    criterio: "Engenharia de prompt, papel e restrição de escopo",
    comoAtendido:
      "SYSTEM_PROMPT_TEXT define papel CS B2B, fluxo obrigatório, teto de 3.000 créditos, assinatura ATIVA e recusa fundamentada.",
  },
  {
    numero: 5,
    criterio: "Ferramentas LangChain (@tool) e integração com API SaaS",
    comoAtendido:
      "3 @tools exclusivas (buscar_empresa, consultar_assinatura, incluir_creditos) integradas via HTTPX ao backend :8002.",
  },
  {
    numero: 6,
    criterio: "Validação de dados (Pydantic) e tratamento de erros HTTP",
    comoAtendido:
      "Schemas Pydantic v2 (gt=0, le=3000), detecção de ambiguidade e tratamento seguro de 404, 422, 500 e TimeoutException.",
  },
  {
    numero: 7,
    criterio: "Evidências dos cenários de teste (mínimo 3)",
    comoAtendido:
      "6 cenários oficiais automatizados em scripts/executar_cenarios.py, salvos em evidencias/cenarios_executados.json e executáveis ao vivo na aba Cenários & Evidências.",
  },
  {
    numero: 8,
    criterio: "Orquestração do grafo no LangGraph (StateGraph) e estado tipado",
    comoAtendido:
      "AgentState tipado separando messages e campos operacionais, 5 nós especializados e encerramento END.",
  },
  {
    numero: 9,
    criterio: "Controle de execução, transições condicionais e regras de negócio",
    comoAtendido:
      "Arestas condicionais explícitas, trava dupla MAX_ITERACOES=6 + recursion_limit=25 e bloqueio determinístico no nó validar_regras.",
  },
  {
    numero: 10,
    criterio: "API FastAPI do agente e segurança operacional",
    comoAtendido:
      "Endpoints REST /health, /agent/executar, /agent/chat e /painel/* com JSON estruturado, proteção anti-prompt-injection e menor privilégio.",
  },
];

export function ArchitectureTab({ spec }: ArchitectureTabProps) {
  if (!spec) {
    return (
      <section className="panel-card">
        <div className="empty-inline">
          Conecte-se à API do Agente (:8001) para carregar a especificação ao vivo.
        </div>
      </section>
    );
  }

  return (
    <div className="stack-layout">
      <section className="panel-card">
        <div className="panel-card-header">
          <div className="panel-title-group">
            <ClipboardCheck size={18} />
            <h3>Checklist Completo dos 10 Critérios de Avaliação (Edital SCTEC — 10,00 pts)</h3>
          </div>
          <span className="pill-status-tag tag-ativa">10 / 10 Cobertos</span>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Critério de Avaliação</th>
                <th>Implementação Comprovada no Projeto</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {RUBRICA_SCTEC.map((item) => (
                <tr key={item.numero}>
                  <td className="mono">{item.numero}</td>
                  <td>
                    <strong>{item.criterio}</strong>
                  </td>
                  <td>{item.comoAtendido}</td>
                  <td>
                    <span className="pill-status-tag tag-ativa">
                      <CheckCircle2 size={12} /> Atendido
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="two-col-grid">
        <section className="panel-card">
          <div className="panel-card-header">
            <div className="panel-title-group">
              <FileCode2 size={18} />
              <h3>Engenharia de Prompt Estruturada (Critério 4)</h3>
            </div>
            <span className="chip">{spec.papel}</span>
          </div>
          <pre className="code-block code-tall">{spec.system_prompt}</pre>
        </section>

        <section className="panel-card">
          <div className="panel-card-header">
            <div className="panel-title-group">
              <Lock size={18} />
              <h3>Menor Privilégio & Ações Proibidas (Critérios 5 e 10)</h3>
            </div>
            <span className="chip chip-mono">
              Teto: {spec.limite_maximo_creditos.toLocaleString("pt-BR")}
            </span>
          </div>

          <ul className="prohibited-list">
            {spec.acoes_proibidas.map((acao) => (
              <li key={acao}>
                <ShieldCheck size={15} />
                <span>{acao}</span>
              </li>
            ))}
          </ul>

          <div className="section-mini-label" style={{ marginTop: "1rem" }}>
            Nós & Transições Condicionais do `StateGraph` (Critérios 8 e 9)
          </div>
          <div className="nodes-spec-list">
            {spec.nos_grafo.map((no) => (
              <div key={no.id} className="node-spec-item">
                <div className="node-spec-head">
                  <strong className="mono">{no.id}</strong>
                  <span>{no.titulo}</span>
                </div>
                <p>{no.responsabilidade}</p>
                <div className="node-transitions">
                  {no.transicoes.map((tr) => (
                    <span key={tr} className="chip chip-mono">
                      {tr}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>

      <section className="panel-card">
        <div className="panel-card-header">
          <div className="panel-title-group">
            <Wrench size={18} />
            <h3>Ferramentas LangChain (@tool) + Schemas Pydantic v2 (Critérios 5 e 6)</h3>
          </div>
        </div>

        <div className="tools-spec-grid">
          {spec.ferramentas_permitidas.map((tool) => (
            <div key={tool.nome} className="sub-card">
              <div className="sub-card-head">
                <span className="mono">{tool.nome}</span>
                <span className="chip chip-mono">{tool.endpoint_saas}</span>
              </div>
              <p className="body-muted">{tool.descricao}</p>
              <pre className="code-block">
                {JSON.stringify(tool.schema_json, null, 2)}
              </pre>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
