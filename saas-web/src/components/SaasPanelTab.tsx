import { useState } from "react";
import {
  Building2,
  Check,
  Copy,
  Database,
  FileSpreadsheet,
  RefreshCw,
  Terminal,
} from "lucide-react";
import type { EstadoSaasResponse } from "../types/api";

interface SaasPanelTabProps {
  estadoSaas: EstadoSaasResponse | null;
  carregando: boolean;
  onAtualizar: () => void;
  onEnviarParaConsole: (mensagem: string, executarAgora: boolean) => void;
}

const COMANDO_RESET_DOCKER = "cd api-saas && docker compose down -v && docker compose up -d";

export function SaasPanelTab({
  estadoSaas,
  carregando,
  onAtualizar,
  onEnviarParaConsole,
}: SaasPanelTabProps) {
  const [copiadoCmd, setCopiadoCmd] = useState(false);

  const copiarReset = async () => {
    try {
      await navigator.clipboard.writeText(COMANDO_RESET_DOCKER);
      setCopiadoCmd(true);
      setTimeout(() => setCopiadoCmd(false), 1800);
    } catch {
      setCopiadoCmd(false);
    }
  };

  return (
    <div className="stack-layout">
      <section className="panel-card">
        <div className="panel-card-header">
          <div className="panel-title-group">
            <Building2 size={18} />
            <h3>Empresas & Assinaturas no PostgreSQL (`api-saas :8002`)</h3>
          </div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onAtualizar}
            disabled={carregando}
          >
            <RefreshCw size={14} className={carregando ? "spin" : ""} />
            Atualizar Dados Reais
          </button>
        </div>

        {estadoSaas?.erro && (
          <div className="alert-box alert-danger">{estadoSaas.erro}</div>
        )}

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Empresa</th>
                <th>CNPJ / Domínio</th>
                <th>Assinatura</th>
                <th>Plano</th>
                <th>Status</th>
                <th>Saldo Créditos API</th>
                <th>Ações Rápidas no Agente</th>
              </tr>
            </thead>
            <tbody>
              {(estadoSaas?.empresas ?? []).map((emp) => {
                const ass = emp.assinatura;
                const ativa = ass?.status.toUpperCase() === "ATIVA";
                return (
                  <tr key={emp.id}>
                    <td className="mono">#{emp.id}</td>
                    <td>
                      <strong>{emp.nome_fantasia}</strong>
                    </td>
                    <td>
                      <div className="mono">{emp.cnpj}</div>
                      <div className="hint-text">{emp.dominio_corporativo}</div>
                    </td>
                    <td className="mono">{ass ? `#${ass.id}` : "—"}</td>
                    <td>{ass ? <span className="chip">{ass.plano}</span> : "—"}</td>
                    <td>
                      {ass ? (
                        <span
                          className={`pill-status-tag ${ativa ? "tag-ativa" : "tag-inativa"}`}
                        >
                          {ass.status}
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="mono">
                      <strong>
                        {ass ? ass.saldo_creditos_api.toLocaleString("pt-BR") : "—"}
                      </strong>
                    </td>
                    <td>
                      <div className="table-actions">
                        <button
                          type="button"
                          className="btn btn-ghost btn-xs"
                          onClick={() =>
                            onEnviarParaConsole(
                              `Consulte a assinatura e o saldo atual da empresa ${emp.nome_fantasia}.`,
                              true,
                            )
                          }
                        >
                          Consultar
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-xs"
                          onClick={() =>
                            onEnviarParaConsole(
                              `Consulte a assinatura da empresa ${emp.nome_fantasia} e adicione 500 créditos extras de API por bonificação comercial.`,
                              false,
                            )
                          }
                        >
                          Preparar +500
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
              {(estadoSaas?.empresas ?? []).length === 0 && (
                <tr>
                  <td colSpan={8} className="empty-cell">
                    Nenhuma empresa carregada do sistema SaaS.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <div className="two-col-grid">
        <section className="panel-card">
          <div className="panel-card-header">
            <div className="panel-title-group">
              <FileSpreadsheet size={18} />
              <h3>Trilha de Auditoria (`GET /auditoria-cs`)</h3>
            </div>
            <span className="chip chip-mono">
              {estadoSaas?.auditoria.length ?? 0} registros
            </span>
          </div>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Assinatura</th>
                  <th>Ação</th>
                  <th>Detalhes</th>
                  <th>Data/Hora</th>
                </tr>
              </thead>
              <tbody>
                {(estadoSaas?.auditoria ?? []).map((log) => (
                  <tr key={log.id}>
                    <td className="mono">#{log.id}</td>
                    <td className="mono">#{log.assinatura_id}</td>
                    <td>
                      <span className="chip chip-mono">{log.acao}</span>
                    </td>
                    <td>{log.detalhes}</td>
                    <td className="mono hint-text">
                      {log.criado_em ? log.criado_em.replace("T", " ").slice(0, 19) : "—"}
                    </td>
                  </tr>
                ))}
                {(estadoSaas?.auditoria ?? []).length === 0 && (
                  <tr>
                    <td colSpan={5} className="empty-cell">
                      Nenhum registro de auditoria disponível.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section className="panel-card">
          <div className="panel-card-header">
            <div className="panel-title-group">
              <Database size={18} />
              <h3>Massa Inicial & Reset do Banco Docker</h3>
            </div>
          </div>

          <p className="body-muted">
            Os testes reais de inclusão de créditos alteram o saldo no PostgreSQL em
            execução. Antes de gravar o vídeo de demonstração ou repetir o Cenário 1 com o
            saldo original (1.200 créditos na <strong>Logística Sul</strong>), execute o
            comando abaixo para restaurar o seed do Alembic:
          </p>

          <div className="command-copy-box">
            <Terminal size={15} />
            <code className="mono">{COMANDO_RESET_DOCKER}</code>
            <button
              type="button"
              className="btn btn-ghost btn-xs"
              onClick={() => void copiarReset()}
            >
              {copiadoCmd ? <Check size={12} /> : <Copy size={12} />}
              {copiadoCmd ? "Copiado" : "Copiar"}
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}
