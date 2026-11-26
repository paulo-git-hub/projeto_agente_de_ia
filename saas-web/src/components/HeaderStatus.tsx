import {
  Activity,
  Bot,
  ExternalLink,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { AGENT_DOCS_URL, SAAS_DOCS_URL } from "../services/api";
import type { EspecificacaoAgenteResponse, HealthResponse } from "../types/api";

interface HeaderStatusProps {
  health: HealthResponse | null;
  spec: EspecificacaoAgenteResponse | null;
  carregandoStatus: boolean;
  onAtualizar: () => void;
}

export function HeaderStatus({
  health,
  spec,
  carregandoStatus,
  onAtualizar,
}: HeaderStatusProps) {
  const agenteOnline = Boolean(health);
  const saasOnline = Boolean(health?.saas_api_online);
  const modeloLlm = health?.modelo_llm || spec?.modelo_llm || "openai/gpt-oss-120b";
  const ferramentas =
    health?.ferramentas_habilitadas ||
    spec?.ferramentas_permitidas.map((f) => f.nome) || [
      "buscar_empresa",
      "consultar_assinatura",
      "incluir_creditos",
    ];
  const teto = spec?.limite_maximo_creditos ?? 3000;

  return (
    <header className="app-header">
      <div className="header-top">
        <div className="brand-block">
          <div className="brand-icon" aria-hidden="true">
            <Bot size={22} />
          </div>
          <div>
            <div className="brand-eyebrow">
              [SCTEC C1] Projeto Avaliativo · LangChain + LangGraph + FastAPI + React
            </div>
            <h1>Console Operacional de Customer Success (CS) B2B</h1>
          </div>
        </div>

        <div className="header-actions">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onAtualizar}
            disabled={carregandoStatus}
          >
            <RefreshCw size={14} className={carregandoStatus ? "spin" : ""} />
            {carregandoStatus ? "Atualizando..." : "Atualizar Telemetria"}
          </button>

          <a
            className="btn btn-ghost btn-sm"
            href={AGENT_DOCS_URL}
            target="_blank"
            rel="noreferrer"
          >
            Swagger Agente (:8001)
            <ExternalLink size={13} />
          </a>

          <a
            className="btn btn-ghost btn-sm"
            href={SAAS_DOCS_URL}
            target="_blank"
            rel="noreferrer"
          >
            Swagger SaaS (:8002)
            <ExternalLink size={13} />
          </a>
        </div>
      </div>

      <div className="status-strip">
        <div className={`status-pill ${agenteOnline ? "pill-ok" : "pill-err"}`}>
          <span className="dot" />
          <Activity size={13} />
          <span>Agente FastAPI (:8001):</span>
          <strong>{agenteOnline ? "Online" : "Offline"}</strong>
        </div>

        <div className={`status-pill ${saasOnline ? "pill-ok" : "pill-err"}`}>
          <span className="dot" />
          <span>Sistema SaaS + PostgreSQL (:8002):</span>
          <strong>{saasOnline ? "Online" : "Indisponível"}</strong>
        </div>

        <div className="status-pill pill-neutral">
          <span>Modelo LLM:</span>
          <strong className="mono">{modeloLlm}</strong>
        </div>

        <div className="status-pill pill-info">
          <ShieldCheck size={14} />
          <span>Menor Privilégio:</span>
          <strong>{ferramentas.length} @tools</strong>
        </div>

        <div className="status-pill pill-warn">
          <span>Teto Operacional:</span>
          <strong>1 a {teto.toLocaleString("pt-BR")} créditos/operação</strong>
        </div>
      </div>
    </header>
  );
}
