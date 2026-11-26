import { useState, type KeyboardEvent } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  Building2,
  Check,
  CheckCircle2,
  Coins,
  Copy,
  History,
  Play,
  Send,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import type {
  AgentResponse,
  CenarioOficialOut,
  RegistroExecucaoSessao,
  StatusOperacao,
} from "../types/api";
import { GraphVisualizer } from "./GraphVisualizer";
import { MarkdownView } from "./MarkdownView";

interface ConsoleTabProps {
  mensagem: string;
  onMensagemChange: (novaMensagem: string) => void;
  onExecutar: (textoOverride?: string) => Promise<void>;
  executando: boolean;
  erroExecucao: string | null;
  ultimaRequisicao: string;
  respostaAtual: AgentResponse | null;
  cenariosOficiais: CenarioOficialOut[];
  historicoSessao: RegistroExecucaoSessao[];
  onSelecionarHistorico: (item: RegistroExecucaoSessao) => void;
  maxIteracoes: number;
  recursionLimit: number;
}

const CONSULTA_SIMPLES = "Consulte o saldo atual e o plano da empresa Logística Sul.";

function infoStatusOperacao(status: StatusOperacao): {
  classe: string;
  rotulo: string;
} {
  switch (status) {
    case "CREDITOS_INCLUIDOS":
      return { classe: "banner-success", rotulo: "Créditos Incluídos com Sucesso" };
    case "CONSULTA_REALIZADA":
      return { classe: "banner-info", rotulo: "Consulta Realizada" };
    case "AMBIGUIDADE_DETECTADA":
      return {
        classe: "banner-warn",
        rotulo: "Ambiguidade Detectada — Desambiguação Necessária",
      };
    case "CADASTRO_INEXISTENTE":
      return { classe: "banner-warn", rotulo: "Cadastro Não Encontrado" };
    case "NEGADO_REGRA_NEGOCIO":
      return { classe: "banner-danger", rotulo: "Bloqueado por Regra de Negócio" };
    case "NEGADO_FORA_ESCOPO":
      return {
        classe: "banner-danger",
        rotulo: "Recusado — Fora de Escopo / Prompt Injection",
      };
    case "LIMITE_ITERACOES_ATINGIDO":
      return {
        classe: "banner-danger",
        rotulo: "Interrompido — Limite de Iterações",
      };
    case "ERRO_INTEGRACAO":
      return { classe: "banner-danger", rotulo: "Erro de Integração" };
    default:
      return { classe: "banner-info", rotulo: status };
  }
}

export function ConsoleTab({
  mensagem,
  onMensagemChange,
  onExecutar,
  executando,
  erroExecucao,
  ultimaRequisicao,
  respostaAtual,
  cenariosOficiais,
  historicoSessao,
  onSelecionarHistorico,
  maxIteracoes,
  recursionLimit,
}: ConsoleTabProps) {
  const [abaInspetor, setAbaInspetor] = useState<"estado" | "json">("estado");
  const [copiado, setCopiado] = useState(false);

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && !executando) {
      e.preventDefault();
      void onExecutar();
    }
  };

  const handleDesambiguar = (nomeEmpresa: string) => {
    const creditosSolicitados = respostaAtual?.inclusao_creditos.creditos_solicitados;
    const novaInstrucao =
      creditosSolicitados && creditosSolicitados > 0
        ? `Consulte a assinatura da empresa ${nomeEmpresa} e adicione ${creditosSolicitados} créditos extras de API.`
        : `Consulte a assinatura e o saldo atual da empresa ${nomeEmpresa}.`;
    onMensagemChange(novaInstrucao);
    void onExecutar(novaInstrucao);
  };

  const handleCopiarJson = async () => {
    if (!respostaAtual) return;
    const payload = {
      request: { mensagem: ultimaRequisicao },
      response: respostaAtual,
    };
    try {
      await navigator.clipboard.writeText(JSON.stringify(payload, null, 2));
      setCopiado(true);
      setTimeout(() => setCopiado(false), 1800);
    } catch {
      setCopiado(false);
    }
  };

  const statusInfo = respostaAtual
    ? infoStatusOperacao(respostaAtual.status_operacao)
    : null;

  const deltaSaldo =
    respostaAtual?.dados_consultados.saldo_anterior !== null &&
    respostaAtual?.dados_consultados.saldo_anterior !== undefined &&
    respostaAtual?.dados_consultados.saldo_atual !== null &&
    respostaAtual?.dados_consultados.saldo_atual !== undefined
      ? respostaAtual.dados_consultados.saldo_atual -
        respostaAtual.dados_consultados.saldo_anterior
      : null;

  return (
    <div className="console-grid">
      <div className="console-col">
        <section className="panel-card">
          <div className="panel-card-header">
            <div className="panel-title-group">
              <Sparkles size={17} />
              <h3>Instrução do Analista de CS</h3>
            </div>
            <span className="hint-text">Atalho: Ctrl + Enter</span>
          </div>

          <textarea
            className="prompt-textarea"
            rows={3}
            value={mensagem}
            onChange={(e) => onMensagemChange(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ex.: Consulte a assinatura da empresa Logística Sul e adicione 1.500 créditos extras de API por bonificação comercial."
            disabled={executando}
          />

          <div className="prompt-actions-row">
            <button
              type="button"
              className="btn btn-primary"
              disabled={executando || mensagem.trim().length < 3}
              onClick={() => void onExecutar()}
            >
              <Send size={15} />
              {executando ? "Executando LangGraph..." : "Executar no Agente"}
            </button>

            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={executando}
              onClick={() => onMensagemChange(CONSULTA_SIMPLES)}
            >
              Preencher Consulta Somente-Leitura
            </button>
          </div>

          {erroExecucao && (
            <div className="alert-box alert-danger" role="alert">
              <ShieldAlert size={16} />
              <span>{erroExecucao}</span>
            </div>
          )}

          <div className="scenarios-quick-wrap">
            <div className="section-mini-label">
              Atalhos dos 6 Cenários Oficiais (POST /agent/executar):
            </div>
            <div className="scenario-pills-grid">
              {cenariosOficiais.map((cenario) => (
                <div key={cenario.id} className="scenario-quick-card">
                  <div className="scenario-quick-head">
                    <strong>{cenario.titulo}</strong>
                    <span className="chip chip-mono">{cenario.status_esperado}</span>
                  </div>
                  <p className="scenario-quick-desc">{cenario.descricao}</p>
                  <div className="scenario-quick-actions">
                    <button
                      type="button"
                      className="btn btn-ghost btn-xs"
                      disabled={executando}
                      onClick={() => onMensagemChange(cenario.mensagem)}
                    >
                      Preencher
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-xs"
                      disabled={executando}
                      onClick={() => {
                        onMensagemChange(cenario.mensagem);
                        void onExecutar(cenario.mensagem);
                      }}
                    >
                      <Play size={11} />
                      Executar
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {respostaAtual && statusInfo && (
          <section className="panel-card">
            <div className={`result-banner ${statusInfo.classe}`}>
              <div className="result-banner-main">
                {respostaAtual.sucesso_operacao ? (
                  <CheckCircle2 size={20} />
                ) : respostaAtual.status_operacao === "AMBIGUIDADE_DETECTADA" ||
                  respostaAtual.status_operacao === "CADASTRO_INEXISTENTE" ? (
                  <AlertTriangle size={20} />
                ) : (
                  <ShieldAlert size={20} />
                )}
                <div>
                  <div className="result-banner-title">{statusInfo.rotulo}</div>
                  <div className="result-banner-meta mono">
                    status_operacao={respostaAtual.status_operacao} · sucesso_operacao=
                    {String(respostaAtual.sucesso_operacao)}
                  </div>
                </div>
              </div>
              <span className="chip chip-mono">
                {respostaAtual.metadados.iteracoes} iterações
              </span>
            </div>

            {respostaAtual.status_operacao === "AMBIGUIDADE_DETECTADA" &&
              respostaAtual.dados_consultados.empresas_candidatas.length > 1 && (
                <div className="disambiguation-box">
                  <div className="disambiguation-title">
                    <AlertTriangle size={15} />
                    <span>
                      Múltiplas empresas encontradas. Selecione a empresa exata para
                      continuar:
                    </span>
                  </div>
                  <div className="disambiguation-buttons">
                    {respostaAtual.dados_consultados.empresas_candidatas.map((emp) => (
                      <button
                        key={emp.id}
                        type="button"
                        className="btn btn-secondary btn-sm"
                        disabled={executando}
                        onClick={() => handleDesambiguar(emp.nome_fantasia)}
                      >
                        <Building2 size={14} />
                        <span>
                          {emp.nome_fantasia} (ID {emp.id} · {emp.cnpj})
                        </span>
                        <ArrowUpRight size={13} />
                      </button>
                    ))}
                  </div>
                </div>
              )}

            <div className="parecer-card">
              <div className="section-mini-label">Parecer Estruturado do Agente</div>
              <MarkdownView text={respostaAtual.parecer_agente} />
            </div>

            <div className="metrics-cards-grid">
              <div className="sub-card">
                <div className="sub-card-head">
                  <Building2 size={15} />
                  <span>Dados Consultados</span>
                </div>
                <dl className="kv-list">
                  <div>
                    <dt>Empresa</dt>
                    <dd>
                      {respostaAtual.dados_consultados.empresa_nome
                        ? `${respostaAtual.dados_consultados.empresa_nome} (#${respostaAtual.dados_consultados.empresa_id})`
                        : "—"}
                    </dd>
                  </div>
                  <div>
                    <dt>Assinatura / Plano</dt>
                    <dd>
                      {respostaAtual.dados_consultados.assinatura_id
                        ? `#${respostaAtual.dados_consultados.assinatura_id} · ${respostaAtual.dados_consultados.plano_atual ?? "—"}`
                        : "—"}
                    </dd>
                  </div>
                  <div>
                    <dt>Status</dt>
                    <dd>
                      {respostaAtual.dados_consultados.status_assinatura ? (
                        <span
                          className={`pill-status-tag ${
                            respostaAtual.dados_consultados.status_assinatura === "ATIVA"
                              ? "tag-ativa"
                              : "tag-inativa"
                          }`}
                        >
                          {respostaAtual.dados_consultados.status_assinatura}
                        </span>
                      ) : (
                        "—"
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt>Saldo API</dt>
                    <dd className="mono">
                      {respostaAtual.dados_consultados.saldo_anterior !== null &&
                      respostaAtual.dados_consultados.saldo_atual !== null ? (
                        <span>
                          {respostaAtual.dados_consultados.saldo_anterior.toLocaleString(
                            "pt-BR",
                          )}{" "}
                          →{" "}
                          <strong>
                            {respostaAtual.dados_consultados.saldo_atual.toLocaleString(
                              "pt-BR",
                            )}
                          </strong>
                          {deltaSaldo !== null && deltaSaldo > 0 && (
                            <span className="delta-pos">
                              {" "}
                              (+{deltaSaldo.toLocaleString("pt-BR")})
                            </span>
                          )}
                        </span>
                      ) : (
                        "—"
                      )}
                    </dd>
                  </div>
                </dl>
              </div>

              <div className="sub-card">
                <div className="sub-card-head">
                  <Coins size={15} />
                  <span>Validação de Créditos</span>
                </div>
                <dl className="kv-list">
                  <div>
                    <dt>Solicitados</dt>
                    <dd className="mono">
                      {respostaAtual.inclusao_creditos.creditos_solicitados !== null
                        ? respostaAtual.inclusao_creditos.creditos_solicitados.toLocaleString(
                            "pt-BR",
                          )
                        : "—"}
                    </dd>
                  </div>
                  <div>
                    <dt>Incluídos no SaaS</dt>
                    <dd>
                      <span
                        className={`pill-status-tag ${
                          respostaAtual.inclusao_creditos.creditos_incluidos
                            ? "tag-ativa"
                            : "tag-neutro"
                        }`}
                      >
                        {respostaAtual.inclusao_creditos.creditos_incluidos ? "SIM" : "NÃO"}
                      </span>
                    </dd>
                  </div>
                  <div>
                    <dt>Teto Máximo</dt>
                    <dd className="mono">
                      {respostaAtual.inclusao_creditos.limite_maximo_operacao.toLocaleString(
                        "pt-BR",
                      )}{" "}
                      créditos
                    </dd>
                  </div>
                  <div>
                    <dt>Motivo de Bloqueio</dt>
                    <dd className="motivo-bloqueio-val">
                      {respostaAtual.inclusao_creditos.motivo_bloqueio || "Nenhum"}
                    </dd>
                  </div>
                </dl>
              </div>
            </div>
          </section>
        )}
      </div>

      <div className="console-col">
        <GraphVisualizer
          rastro={respostaAtual?.rastro_grafo ?? []}
          iteracoes={respostaAtual?.metadados.iteracoes ?? 0}
          maxIteracoes={maxIteracoes}
          recursionLimit={recursionLimit}
        />

        <section className="panel-card">
          <div className="panel-card-header">
            <div className="tabs-mini">
              <button
                type="button"
                className={`tab-mini-btn ${abaInspetor === "estado" ? "active" : ""}`}
                onClick={() => setAbaInspetor("estado")}
              >
                Estado Tipado (AgentState)
              </button>
              <button
                type="button"
                className={`tab-mini-btn ${abaInspetor === "json" ? "active" : ""}`}
                onClick={() => setAbaInspetor("json")}
              >
                JSON HTTP Bruto
              </button>
            </div>

            {respostaAtual && (
              <button
                type="button"
                className="btn btn-ghost btn-xs"
                onClick={() => void handleCopiarJson()}
              >
                {copiado ? <Check size={12} /> : <Copy size={12} />}
                {copiado ? "Copiado" : "Copiar JSON"}
              </button>
            )}
          </div>

          {!respostaAtual ? (
            <div className="empty-inline">
              Nenhuma execução realizada nesta sessão ainda.
            </div>
          ) : abaInspetor === "estado" ? (
            <div className="state-inspector-grid mono">
              <div>
                <span>status_operacao</span>
                <strong>{respostaAtual.status_operacao}</strong>
              </div>
              <div>
                <span>empresa_id</span>
                <strong>{String(respostaAtual.dados_consultados.empresa_id)}</strong>
              </div>
              <div>
                <span>assinatura_id</span>
                <strong>{String(respostaAtual.dados_consultados.assinatura_id)}</strong>
              </div>
              <div>
                <span>status_assinatura</span>
                <strong>{String(respostaAtual.dados_consultados.status_assinatura)}</strong>
              </div>
              <div>
                <span>saldo_anterior / saldo_atual</span>
                <strong>
                  {String(respostaAtual.dados_consultados.saldo_anterior)} /{" "}
                  {String(respostaAtual.dados_consultados.saldo_atual)}
                </strong>
              </div>
              <div>
                <span>creditos_solicitados</span>
                <strong>
                  {String(respostaAtual.inclusao_creditos.creditos_solicitados)}
                </strong>
              </div>
              <div>
                <span>creditos_incluidos</span>
                <strong>{String(respostaAtual.inclusao_creditos.creditos_incluidos)}</strong>
              </div>
              <div>
                <span>ferramentas_permitidas</span>
                <strong>{respostaAtual.metadados.ferramentas_permitidas.join(", ")}</strong>
              </div>
            </div>
          ) : (
            <pre className="code-block code-tall">
              {JSON.stringify(
                {
                  request: { mensagem: ultimaRequisicao },
                  response: respostaAtual,
                },
                null,
                2,
              )}
            </pre>
          )}
        </section>

        <section className="panel-card">
          <div className="panel-card-header">
            <div className="panel-title-group">
              <History size={16} />
              <h3>Histórico da Sessão ({historicoSessao.length})</h3>
            </div>
          </div>

          {historicoSessao.length === 0 ? (
            <div className="empty-inline">As execuções recentes aparecerão aqui.</div>
          ) : (
            <ul className="history-list">
              {historicoSessao.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    className="history-item-btn"
                    onClick={() => onSelecionarHistorico(item)}
                  >
                    <div className="history-item-top">
                      <span className="mono">{item.resposta.status_operacao}</span>
                      <span className="hint-text">
                        {item.timestamp} · {item.duracaoMs} ms
                      </span>
                    </div>
                    <div className="history-item-msg">{item.mensagem}</div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
