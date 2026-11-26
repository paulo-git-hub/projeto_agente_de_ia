import type {
  AgentResponse,
  EspecificacaoAgenteResponse,
  EstadoSaasResponse,
  EvidenciasResponse,
  HealthResponse,
} from "../types/api";

export const AGENT_API_BASE_URL = (
  import.meta.env.VITE_AGENT_API_URL || "http://localhost:8001"
).replace(/\/+$/, "");

export const SAAS_DOCS_URL =
  import.meta.env.VITE_SAAS_DOCS_URL || "http://localhost:8002/docs";

export const AGENT_DOCS_URL = `${AGENT_API_BASE_URL}/docs`;

export class ApiClientError extends Error {
  status: number;
  detalhe: string;

  constructor(message: string, status = 0, detalhe = "") {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.detalhe = detalhe;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${AGENT_API_BASE_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
  } catch (err) {
    const reason = err instanceof Error ? err.message : "Erro de rede";
    throw new ApiClientError(
      `Falha ao conectar na API do Agente (${AGENT_API_BASE_URL}): ${reason}`,
      0,
      reason,
    );
  }

  const rawText = await response.text();
  let parsed: unknown = null;
  if (rawText) {
    try {
      parsed = JSON.parse(rawText);
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    let detalhe = rawText || `Erro HTTP ${response.status}`;
    if (parsed && typeof parsed === "object" && "detail" in parsed) {
      const detailVal = (parsed as { detail: unknown }).detail;
      if (typeof detailVal === "string") {
        detalhe = detailVal;
      } else if (Array.isArray(detailVal)) {
        detalhe = detailVal
          .map((item) =>
            typeof item === "object" && item && "msg" in item
              ? String((item as { msg: unknown }).msg)
              : JSON.stringify(item),
          )
          .join(" | ");
      } else {
        detalhe = JSON.stringify(detailVal);
      }
    }

    const prefixo =
      response.status === 422
        ? "Payload inválido (HTTP 422)"
        : response.status >= 500
          ? `Erro interno no servidor (${response.status})`
          : `Erro HTTP ${response.status}`;

    throw new ApiClientError(`${prefixo}: ${detalhe}`, response.status, detalhe);
  }

  if (parsed === null) {
    throw new ApiClientError(
      "A API retornou uma resposta sem JSON válido.",
      response.status,
      rawText,
    );
  }

  return parsed as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health", { method: "GET" });
}

export function executarAgente(mensagem: string): Promise<AgentResponse> {
  return requestJson<AgentResponse>("/agent/executar", {
    method: "POST",
    body: JSON.stringify({ mensagem }),
  });
}

export function fetchEstadoSaas(): Promise<EstadoSaasResponse> {
  return requestJson<EstadoSaasResponse>("/painel/estado-saas", {
    method: "GET",
  });
}

export function fetchEspecificacao(): Promise<EspecificacaoAgenteResponse> {
  return requestJson<EspecificacaoAgenteResponse>("/painel/especificacao", {
    method: "GET",
  });
}

export function fetchEvidencias(): Promise<EvidenciasResponse> {
  return requestJson<EvidenciasResponse>("/painel/evidencias", {
    method: "GET",
  });
}
