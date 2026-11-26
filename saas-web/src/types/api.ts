export type StatusOperacao =
  | "EM_ANDAMENTO"
  | "CONSULTA_REALIZADA"
  | "CREDITOS_INCLUIDOS"
  | "AMBIGUIDADE_DETECTADA"
  | "CADASTRO_INEXISTENTE"
  | "NEGADO_REGRA_NEGOCIO"
  | "NEGADO_FORA_ESCOPO"
  | "LIMITE_ITERACOES_ATINGIDO"
  | "ERRO_INTEGRACAO";

export type NoGrafoId =
  | "triagem_entrada"
  | "raciocinio_llm"
  | "validar_regras"
  | "executar_ferramentas"
  | "resposta_final";

export type StatusNoGrafo = "aprovado" | "bloqueado" | "alerta" | "concluido";

export interface PassoGrafoOut {
  ordem: number;
  no: NoGrafoId;
  status_no: StatusNoGrafo;
  resumo: string;
  ferramenta?: string | null;
  argumentos?: Record<string, unknown> | null;
  retorno?: Record<string, unknown> | null;
}

export interface EmpresaCandidataOut {
  id: number;
  nome_fantasia: string;
  cnpj: string;
  dominio_corporativo: string;
}

export interface DadosConsultadosOut {
  empresa_id: number | null;
  empresa_nome: string | null;
  empresas_candidatas: EmpresaCandidataOut[];
  assinatura_id: number | null;
  plano_atual: string | null;
  status_assinatura: string | null;
  saldo_anterior: number | null;
  saldo_atual: number | null;
}

export interface InclusaoCreditosOut {
  creditos_solicitados: number | null;
  creditos_incluidos: boolean;
  limite_maximo_operacao: number;
  motivo_bloqueio: string | null;
}

export interface MetadadosExecucaoOut {
  iteracoes: number;
  modelo_llm: string;
  ferramentas_permitidas: string[];
}

export interface AgentResponse {
  sucesso_operacao: boolean;
  status_operacao: StatusOperacao;
  parecer_agente: string;
  dados_consultados: DadosConsultadosOut;
  inclusao_creditos: InclusaoCreditosOut;
  metadados: MetadadosExecucaoOut;
  rastro_grafo: PassoGrafoOut[];
}

export interface HealthResponse {
  status: "ok" | "degraded";
  servico: string;
  modelo_llm: string;
  saas_api_url: string;
  saas_api_online: boolean;
  ferramentas_habilitadas: string[];
}

export interface AssinaturaPainelOut {
  id: number;
  plano: string;
  status: string;
  saldo_creditos_api: number;
  limite_usuarios: number;
}

export interface EmpresaComAssinaturaOut {
  id: number;
  nome_fantasia: string;
  cnpj: string;
  dominio_corporativo: string;
  assinatura: AssinaturaPainelOut | null;
}

export interface AuditoriaCSOut {
  id: number;
  assinatura_id: number;
  acao: string;
  detalhes: string;
  criado_em: string | null;
}

export interface EstadoSaasResponse {
  saas_online: boolean;
  saas_api_url: string;
  empresas: EmpresaComAssinaturaOut[];
  auditoria: AuditoriaCSOut[];
  erro: string | null;
}

export interface FerramentaSpecOut {
  nome: string;
  descricao: string;
  endpoint_saas: string;
  schema_json: Record<string, unknown>;
}

export interface NoGrafoSpecOut {
  id: string;
  titulo: string;
  responsabilidade: string;
  transicoes: string[];
}

export interface CenarioOficialOut {
  id: string;
  titulo: string;
  descricao: string;
  mensagem: string;
  status_esperado: StatusOperacao;
  criterio_edital: string;
}

export interface EspecificacaoAgenteResponse {
  papel: string;
  modelo_llm: string;
  max_iteracoes: number;
  recursion_limit: number;
  limite_maximo_creditos: number;
  system_prompt: string;
  ferramentas_permitidas: FerramentaSpecOut[];
  acoes_proibidas: string[];
  nos_grafo: NoGrafoSpecOut[];
  cenarios_oficiais: CenarioOficialOut[];
}

export interface EvidenciaCenarioSalvo {
  id: string;
  titulo: string;
  metodo: string;
  endpoint: string;
  http_status: number;
  request: { mensagem: string };
  response: AgentResponse;
  auditoria_saas?: {
    metodo: string;
    endpoint: string;
    http_status: number;
    response: AuditoriaCSOut[];
  };
}

export interface EvidenciasResponse {
  disponivel?: boolean;
  gerado_em_utc?: string;
  agent_api_url?: string;
  saas_api_url?: string;
  total_cenarios: number;
  cenarios: EvidenciaCenarioSalvo[];
  mensagem?: string;
}

export interface RegistroExecucaoSessao {
  id: string;
  timestamp: string;
  mensagem: string;
  duracaoMs: number;
  resposta: AgentResponse;
}
