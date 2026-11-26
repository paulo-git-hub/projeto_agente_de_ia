import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  GitBranch,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import type { NoGrafoId, PassoGrafoOut, StatusNoGrafo } from "../types/api";

interface GraphVisualizerProps {
  rastro: PassoGrafoOut[];
  iteracoes: number;
  maxIteracoes: number;
  recursionLimit: number;
}

const NOS_ORDENADOS: Array<{ id: NoGrafoId; titulo: string; subtitulo: string }> = [
  { id: "triagem_entrada", titulo: "triagem_entrada", subtitulo: "Guardrails & Escopo" },
  { id: "raciocinio_llm", titulo: "raciocinio_llm", subtitulo: "ChatGroq + Tools" },
  { id: "validar_regras", titulo: "validar_regras", subtitulo: "Regras Python" },
  {
    id: "executar_ferramentas",
    titulo: "executar_ferramentas",
    subtitulo: "@tool HTTP SaaS",
  },
  { id: "resposta_final", titulo: "resposta_final", subtitulo: "Parecer & END" },
];

const PRIORIDADE_STATUS: Record<StatusNoGrafo, number> = {
  bloqueado: 4,
  alerta: 3,
  concluido: 2,
  aprovado: 1,
};

function labelStatusNo(status: StatusNoGrafo): string {
  switch (status) {
    case "aprovado":
      return "Aprovado";
    case "concluido":
      return "Concluído";
    case "alerta":
      return "Alerta";
    case "bloqueado":
      return "Bloqueado";
  }
}

export function GraphVisualizer({
  rastro,
  iteracoes,
  maxIteracoes,
  recursionLimit,
}: GraphVisualizerProps) {
  const statusPorNo = new Map<NoGrafoId, { status: StatusNoGrafo; contagem: number }>();

  for (const passo of rastro) {
    const atual = statusPorNo.get(passo.no);
    if (!atual) {
      statusPorNo.set(passo.no, { status: passo.status_no, contagem: 1 });
    } else {
      const melhorStatus =
        PRIORIDADE_STATUS[passo.status_no] > PRIORIDADE_STATUS[atual.status]
          ? passo.status_no
          : atual.status;
      statusPorNo.set(passo.no, {
        status: melhorStatus,
        contagem: atual.contagem + 1,
      });
    }
  }

  const usoIteracoes = Math.min(100, Math.round((iteracoes / Math.max(1, maxIteracoes)) * 100));

  return (
    <div className="panel-card">
      <div className="panel-card-header">
        <div className="panel-title-group">
          <GitBranch size={17} />
          <h3>Orquestração LangGraph (`StateGraph`)</h3>
        </div>
        <div className="iter-badge-group">
          <span className="chip chip-mono">
            Iterações: {iteracoes}/{maxIteracoes}
          </span>
          <span className="chip chip-mono">recursion_limit: {recursionLimit}</span>
        </div>
      </div>

      <div className="iter-progress-wrap" title="Controle explícito contra loop infinito">
        <div
          className={`iter-progress-bar ${iteracoes >= maxIteracoes ? "bar-danger" : ""}`}
          style={{ width: `${usoIteracoes}%` }}
        />
      </div>

      <div className="graph-nodes-flow" role="list" aria-label="Nós do grafo LangGraph">
        {NOS_ORDENADOS.map((no, idx) => {
          const info = statusPorNo.get(no.id);
          const stateClass = info ? `node-${info.status}` : "node-idle";
          return (
            <div key={no.id} className="graph-node-step">
              <div className={`graph-node-box ${stateClass}`} role="listitem">
                <div className="graph-node-title-row">
                  <span className="mono graph-node-id">{no.titulo}</span>
                  {info && <span className="node-count-pill">{info.contagem}x</span>}
                </div>
                <div className="graph-node-sub">{no.subtitulo}</div>
              </div>
              {idx < NOS_ORDENADOS.length - 1 && (
                <ArrowRight size={15} className="graph-arrow" aria-hidden="true" />
              )}
            </div>
          );
        })}
      </div>

      <div className="timeline-section">
        <div className="timeline-header">
          <span>Linha do Tempo Auditável ({rastro.length} etapas)</span>
        </div>

        {rastro.length === 0 ? (
          <div className="empty-inline">
            Execute uma instrução para visualizar o caminho percorrido no StateGraph.
          </div>
        ) : (
          <ol className="timeline-list">
            {rastro.map((passo) => (
              <li key={passo.ordem} className={`timeline-item tl-${passo.status_no}`}>
                <div className="timeline-top">
                  <div className="timeline-node-badge">
                    <span className="mono">#{passo.ordem}</span>
                    <strong className="mono">{passo.no}</strong>
                    {passo.ferramenta && (
                      <span className="tool-tag mono">
                        <Wrench size={11} />
                        {passo.ferramenta}
                      </span>
                    )}
                  </div>
                  <span className={`status-badge-mini badge-${passo.status_no}`}>
                    {passo.status_no === "bloqueado" && <ShieldAlert size={11} />}
                    {passo.status_no === "alerta" && <AlertTriangle size={11} />}
                    {(passo.status_no === "aprovado" || passo.status_no === "concluido") && (
                      <CheckCircle2 size={11} />
                    )}
                    {labelStatusNo(passo.status_no)}
                  </span>
                </div>

                <p className="timeline-resumo">{passo.resumo}</p>

                {(passo.argumentos || passo.retorno) && (
                  <details className="tool-details">
                    <summary>Inspecionar argumentos e retorno JSON</summary>
                    <div className="tool-details-grid">
                      {passo.argumentos && (
                        <div>
                          <div className="code-label">Argumentos (Pydantic):</div>
                          <pre className="code-block">
                            {JSON.stringify(passo.argumentos, null, 2)}
                          </pre>
                        </div>
                      )}
                      {passo.retorno && (
                        <div>
                          <div className="code-label">Retorno estruturado:</div>
                          <pre className="code-block">
                            {JSON.stringify(passo.retorno, null, 2)}
                          </pre>
                        </div>
                      )}
                    </div>
                  </details>
                )}
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}
