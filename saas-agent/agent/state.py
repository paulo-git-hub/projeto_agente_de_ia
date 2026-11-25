"""Definição do estado tipado compartilhado no grafo LangGraph do agente."""

from __future__ import annotations

from typing import Annotated, Any, Literal
from typing_extensions import TypedDict

from langchain_core.messages import AnyMessage, HumanMessage
from langgraph.graph.message import add_messages

StatusOperacao = Literal[
    "EM_ANDAMENTO",
    "CONSULTA_REALIZADA",
    "CREDITOS_INCLUIDOS",
    "AMBIGUIDADE_DETECTADA",
    "CADASTRO_INEXISTENTE",
    "NEGADO_REGRA_NEGOCIO",
    "NEGADO_FORA_ESCOPO",
    "LIMITE_ITERACOES_ATINGIDO",
    "ERRO_INTEGRACAO",
]


class AgentState(TypedDict):
    """Estado compartilhado separando histórico conversacional e contexto operacional."""

    messages: Annotated[list[AnyMessage], add_messages]
    instrucao_original: str
    empresa_id: int | None
    empresa_nome: str | None
    empresas_candidatas: list[dict[str, Any]]
    assinatura_id: int | None
    plano_atual: str | None
    status_assinatura: str | None
    saldo_anterior: int | None
    saldo_atual: int | None
    creditos_solicitados: int | None
    creditos_incluidos: bool
    status_operacao: StatusOperacao
    motivo_bloqueio: str | None
    parecer_final: str | None
    iteracoes: int


def criar_estado_inicial(instrucao: str) -> AgentState:
    """Inicializa o estado operacional limpo a partir da instrução do analista de CS."""
    texto = instrucao.strip()
    return {
        "messages": [HumanMessage(content=texto)],
        "instrucao_original": texto,
        "empresa_id": None,
        "empresa_nome": None,
        "empresas_candidatas": [],
        "assinatura_id": None,
        "plano_atual": None,
        "status_assinatura": None,
        "saldo_anterior": None,
        "saldo_atual": None,
        "creditos_solicitados": None,
        "creditos_incluidos": False,
        "status_operacao": "EM_ANDAMENTO",
        "motivo_bloqueio": None,
        "parecer_final": None,
        "iteracoes": 0,
    }
