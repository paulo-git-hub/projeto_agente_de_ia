import { useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  Database,
  FlaskConical,
  MessageSquareCode,
} from "lucide-react";
import { ArchitectureTab } from "./components/ArchitectureTab";
import { ConsoleTab } from "./components/ConsoleTab";
import { HeaderStatus } from "./components/HeaderStatus";
import { SaasPanelTab } from "./components/SaasPanelTab";
import { TestSuiteTab } from "./components/TestSuiteTab";
import {
  executarAgente,
  fetchEspecificacao,
  fetchEstadoSaas,
  fetchEvidencias,
  fetchHealth,
} from "./services/api";
import type {
  AgentResponse,
  EspecificacaoAgenteResponse,
  EstadoSaasResponse,
  EvidenciasResponse,
  HealthResponse,
  RegistroExecucaoSessao,
} from "./types/api";

type AbaAtiva = "console" | "saas" | "cenarios" | "arquitetura";

export function App() {
  const [abaAtiva, setAbaAtiva] = useState<AbaAtiva>("console");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [spec, setSpec] = useState<EspecificacaoAgenteResponse | null>(null);
  const [estadoSaas, setEstadoSaas] = useState<EstadoSaasResponse | null>(null);
  const [evidencias, setEvidencias] = useState<EvidenciasResponse | null>(null);
  const [carregandoTelemetria, setCarregandoTelemetria] = useState(false);

  const [mensagem, setMensagem] = useState(
    "Consulte a assinatura da empresa Logística Sul e adicione 1.500 créditos extras de API por bonificação comercial.",
  );
  const [executando, setExecutando] = useState(false);
  const [erroExecucao, setErroExecucao] = useState<string | null>(null);
  const [ultimaRequisicao, setUltimaRequisicao] = useState("");
  const [respostaAtual, setRespostaAtual] = useState<AgentResponse | null>(null);
  const [historicoSessao, setHistoricoSessao] = useState<RegistroExecucaoSessao[]>([]);

  const carregarTelemetria = useCallback(async () => {
    setCarregandoTelemetria(true);
    try {
      const [hRes, saasRes, specRes, evidRes] = await Promise.allSettled([
        fetchHealth(),
        fetchEstadoSaas(),
        fetchEspecificacao(),
        fetchEvidencias(),
      ]);

      setHealth(hRes.status === "fulfilled" ? hRes.value : null);
      if (saasRes.status === "fulfilled") setEstadoSaas(saasRes.value);
      if (specRes.status === "fulfilled") setSpec(specRes.value);
      if (evidRes.status === "fulfilled") setEvidencias(evidRes.value);
    } finally {
      setCarregandoTelemetria(false);
    }
  }, []);

  const atualizarSaas = useCallback(async () => {
    setCarregandoTelemetria(true);
    try {
      const [h, s] = await Promise.all([fetchHealth(), fetchEstadoSaas()]);
      setHealth(h);
      setEstadoSaas(s);
    } catch {
      // erro exibido na barra de status
    } finally {
      setCarregandoTelemetria(false);
    }
  }, []);

  useEffect(() => {
    void carregarTelemetria();
  }, [carregarTelemetria]);

  const handleExecutarAgente = useCallback(
    async (textoOverride?: string) => {
      const texto = (textoOverride ?? mensagem).trim();
      if (texto.length < 3) {
        setErroExecucao("Informe pelo menos 3 caracteres na instrução.");
        return;
      }

      setExecutando(true);
      setErroExecucao(null);
      setUltimaRequisicao(texto);
      const inicio = performance.now();

      try {
        const resp = await executarAgente(texto);
        const duracaoMs = Math.round(performance.now() - inicio);
        setRespostaAtual(resp);
        setHistoricoSessao((prev) => [
          {
            id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
            timestamp: new Date().toLocaleTimeString("pt-BR"),
            mensagem: texto,
            duracaoMs,
            resposta: resp,
          },
          ...prev.slice(0, 14),
        ]);
        void atualizarSaas();
      } catch (err) {
        const msg =
          err instanceof Error
            ? err.message
            : "Erro desconhecido ao chamar a API do agente.";
        setErroExecucao(msg);
      } finally {
        setExecutando(false);
      }
    },
    [mensagem, atualizarSaas],
  );

  const handleEnviarParaConsole = (novaMensagem: string, executarAgora: boolean) => {
    setMensagem(novaMensagem);
    setAbaAtiva("console");
    if (executarAgora) {
      void handleExecutarAgente(novaMensagem);
    }
  };

  return (
    <div className="app-shell">
      <HeaderStatus
        health={health}
        spec={spec}
        carregandoStatus={carregandoTelemetria}
        onAtualizar={() => void carregarTelemetria()}
      />

      <nav className="main-tabs" aria-label="Navegação principal">
        <button
          type="button"
          className={`main-tab-btn ${abaAtiva === "console" ? "active" : ""}`}
          onClick={() => setAbaAtiva("console")}
        >
          <MessageSquareCode size={16} />
          <span>Console CS & Grafo ao Vivo</span>
        </button>

        <button
          type="button"
          className={`main-tab-btn ${abaAtiva === "saas" ? "active" : ""}`}
          onClick={() => setAbaAtiva("saas")}
        >
          <Database size={16} />
          <span>Sistema SaaS & Auditoria (:8002)</span>
        </button>

        <button
          type="button"
          className={`main-tab-btn ${abaAtiva === "cenarios" ? "active" : ""}`}
          onClick={() => setAbaAtiva("cenarios")}
        >
          <FlaskConical size={16} />
          <span>Cenários & Evidências (6)</span>
        </button>

        <button
          type="button"
          className={`main-tab-btn ${abaAtiva === "arquitetura" ? "active" : ""}`}
          onClick={() => setAbaAtiva("arquitetura")}
        >
          <BookOpen size={16} />
          <span>Arquitetura, Prompt & Rubrica</span>
        </button>
      </nav>

      <main className="main-content">
        {abaAtiva === "console" && (
          <ConsoleTab
            mensagem={mensagem}
            onMensagemChange={setMensagem}
            onExecutar={handleExecutarAgente}
            executando={executando}
            erroExecucao={erroExecucao}
            ultimaRequisicao={ultimaRequisicao}
            respostaAtual={respostaAtual}
            cenariosOficiais={spec?.cenarios_oficiais ?? []}
            historicoSessao={historicoSessao}
            onSelecionarHistorico={(item) => {
              setMensagem(item.mensagem);
              setUltimaRequisicao(item.mensagem);
              setRespostaAtual(item.resposta);
            }}
            maxIteracoes={spec?.max_iteracoes ?? 6}
            recursionLimit={spec?.recursion_limit ?? 25}
          />
        )}

        {abaAtiva === "saas" && (
          <SaasPanelTab
            estadoSaas={estadoSaas}
            carregando={carregandoTelemetria}
            onAtualizar={() => void atualizarSaas()}
            onEnviarParaConsole={handleEnviarParaConsole}
          />
        )}

        {abaAtiva === "cenarios" && (
          <TestSuiteTab
            cenariosOficiais={spec?.cenarios_oficiais ?? []}
            evidenciasSalvas={evidencias}
            onAposSuite={() => void atualizarSaas()}
          />
        )}

        {abaAtiva === "arquitetura" && <ArchitectureTab spec={spec} />}
      </main>
    </div>
  );
}

export default App;
