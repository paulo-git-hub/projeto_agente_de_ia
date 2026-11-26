import { useState } from "react";
import {
  CheckCircle2,
  Download,
  FlaskConical,
  Loader2,
  Play,
  XCircle,
} from "lucide-react";
import { executarAgente } from "../services/api";
import type {
  AgentResponse,
  CenarioOficialOut,
  EvidenciasResponse,
} from "../types/api";

interface TestSuiteTabProps {
  cenariosOficiais: CenarioOficialOut[];
  evidenciasSalvas: EvidenciasResponse | null;
  onAposSuite: () => void;
}

interface ResultadoCenarioVivo {
  cenario: CenarioOficialOut;
  duracaoMs: number;
  passou: boolean;
  resposta?: AgentResponse;
  erro?: string;
}

export function TestSuiteTab({
  cenariosOficiais,
  evidenciasSalvas,
  onAposSuite,
}: TestSuiteTabProps) {
  const [executandoSuite, setExecutandoSuite] = useState(false);
  const [cenarioEmAndamento, setCenarioEmAndamento] = useState<string | null>(null);
  const [resultadosVivos, setResultadosVivos] = useState<ResultadoCenarioVivo[]>([]);
  const [selecionadoId, setSelecionadoId] = useState<string | null>(null);

  const rodarBateriaCompleta = async () => {
    setExecutandoSuite(true);
    setResultadosVivos([]);
    setSelecionadoId(null);

    const acumulados: ResultadoCenarioVivo[] = [];
    for (const cenario of cenariosOficiais) {
      setCenarioEmAndamento(cenario.id);
      const inicio = performance.now();
      try {
        const resp = await executarAgente(cenario.mensagem);
        const duracaoMs = Math.round(performance.now() - inicio);
        const passou = resp.status_operacao === cenario.status_esperado;
        acumulados.push({ cenario, duracaoMs, passou, resposta: resp });
      } catch (err) {
        const duracaoMs = Math.round(performance.now() - inicio);
        const msg = err instanceof Error ? err.message : "Falha na execução";
        acumulados.push({ cenario, duracaoMs, passou: false, erro: msg });
      }
      setResultadosVivos([...acumulados]);
    }

    setCenarioEmAndamento(null);
    setExecutandoSuite(false);
    if (acumulados.length > 0) {
      setSelecionadoId(acumulados[0].cenario.id);
    }
    onAposSuite();
  };

  const exportarJson = () => {
    const payload = {
      gerado_em_iso: new Date().toISOString(),
      total_cenarios: resultadosVivos.length,
      aprovados: resultadosVivos.filter((r) => r.passou).length,
      resultados: resultadosVivos.map((r) => ({
        id: r.cenario.id,
        titulo: r.cenario.titulo,
        criterio_edital: r.cenario.criterio_edital,
        status_esperado: r.cenario.status_esperado,
        passou: r.passou,
        duracao_ms: r.duracaoMs,
        request: { mensagem: r.cenario.mensagem },
        response: r.resposta ?? null,
        erro: r.erro ?? null,
      })),
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "evidencias_ao_vivo_cs.json";
    link.click();
    URL.revokeObjectURL(url);
  };

  const totalAprovados = resultadosVivos.filter((r) => r.passou).length;
  const selecionado = resultadosVivos.find((r) => r.cenario.id === selecionadoId) ?? null;

  return (
    <div className="stack-layout">
      <section className="panel-card">
        <div className="panel-card-header">
          <div className="panel-title-group">
            <FlaskConical size={18} />
            <h3>Bateria Ao Vivo dos 6 Cenários Obrigatórios (Critério 7)</h3>
          </div>

          <div className="header-actions">
            {resultadosVivos.length > 0 && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={exportarJson}
                disabled={executandoSuite}
              >
                <Download size={14} />
                Exportar Evidências JSON
              </button>
            )}

            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => void rodarBateriaCompleta()}
              disabled={executandoSuite || cenariosOficiais.length === 0}
            >
              {executandoSuite ? (
                <Loader2 size={14} className="spin" />
              ) : (
                <Play size={14} />
              )}
              {executandoSuite
                ? `Executando (${resultadosVivos.length}/${cenariosOficiais.length})...`
                : "Executar Bateria Ao Vivo (6 Cenários)"}
            </button>
          </div>
        </div>

        <p className="body-muted">
          Dispara sequencialmente os 6 cenários avaliativos via{" "}
          <code className="inline-code">POST /agent/executar</code>, validando se o{" "}
          <code className="inline-code">status_operacao</code> retornado corresponde ao
          comportamento esperado pelo edital SCTEC.
        </p>

        {resultadosVivos.length > 0 && (
          <div className="suite-summary-strip">
            <span>
              Progresso: <strong>{resultadosVivos.length}</strong> /{" "}
              {cenariosOficiais.length}
            </span>
            <span>
              Aprovados: <strong>{totalAprovados}</strong>
            </span>
            {cenarioEmAndamento && (
              <span className="hint-text mono">Em execução: {cenarioEmAndamento}</span>
            )}
          </div>
        )}

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Cenário</th>
                <th>Critério do Edital</th>
                <th>Esperado</th>
                <th>Obtido</th>
                <th>Iterações</th>
                <th>Tempo</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {cenariosOficiais.map((cen) => {
                const res = resultadosVivos.find((r) => r.cenario.id === cen.id);
                const rodandoEste = cenarioEmAndamento === cen.id;
                return (
                  <tr
                    key={cen.id}
                    className={`clickable-row ${selecionadoId === cen.id ? "row-selected" : ""}`}
                    onClick={() => res && setSelecionadoId(cen.id)}
                  >
                    <td>
                      <strong>{cen.titulo}</strong>
                      <div className="hint-text">{cen.mensagem}</div>
                    </td>
                    <td>{cen.criterio_edital}</td>
                    <td className="mono">{cen.status_esperado}</td>
                    <td className="mono">
                      {res?.resposta?.status_operacao ?? (rodandoEste ? "..." : "—")}
                    </td>
                    <td className="mono">
                      {res?.resposta ? res.resposta.metadados.iteracoes : "—"}
                    </td>
                    <td className="mono">{res ? `${res.duracaoMs} ms` : "—"}</td>
                    <td>
                      {rodandoEste ? (
                        <span className="chip">Executando...</span>
                      ) : res ? (
                        res.passou ? (
                          <span className="pill-status-tag tag-ativa">
                            <CheckCircle2 size={12} /> PASSOU
                          </span>
                        ) : (
                          <span className="pill-status-tag tag-inativa">
                            <XCircle size={12} /> FALHOU
                          </span>
                        )
                      ) : (
                        <span className="chip">Aguardando</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {selecionado && (
          <div className="selected-evidence-box">
            <div className="section-mini-label">
              Payload Completo — {selecionado.cenario.titulo}
            </div>
            <pre className="code-block code-tall">
              {JSON.stringify(
                {
                  request: { mensagem: selecionado.cenario.mensagem },
                  response: selecionado.resposta ?? { erro: selecionado.erro },
                },
                null,
                2,
              )}
            </pre>
          </div>
        )}
      </section>

      <section className="panel-card">
        <div className="panel-card-header">
          <div className="panel-title-group">
            <CheckCircle2 size={18} />
            <h3>
              Evidências de Referência Gravadas (
              <code className="inline-code">cenarios_executados.json</code>)
            </h3>
          </div>
          <span className="chip chip-mono">
            {evidenciasSalvas?.total_cenarios ?? 0} cenários salvos
          </span>
        </div>

        {evidenciasSalvas?.cenarios?.length ? (
          <div className="evidencias-saved-grid">
            {evidenciasSalvas.cenarios.map((ev) => (
              <details key={ev.id} className="saved-evidence-item">
                <summary>
                  <span>{ev.titulo}</span>
                  <span className="chip chip-mono">{ev.response.status_operacao}</span>
                </summary>
                <pre className="code-block">
                  {JSON.stringify(
                    {
                      request: ev.request,
                      response: ev.response,
                      auditoria_saas: ev.auditoria_saas,
                    },
                    null,
                    2,
                  )}
                </pre>
              </details>
            ))}
          </div>
        ) : (
          <div className="empty-inline">
            {evidenciasSalvas?.mensagem || "Nenhuma evidência prévia encontrada."}
          </div>
        )}
      </section>
    </div>
  );
}
