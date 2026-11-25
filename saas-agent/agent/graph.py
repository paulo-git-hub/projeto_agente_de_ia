"""Orquestração do Agente Operacional de CS B2B via LangGraph (StateGraph)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, ToolMessage
from langchain_groq import ChatGroq
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from agent.prompts import (
    detectar_violacao_escopo_ou_injection,
    extrair_creditos_solicitados,
    get_system_message,
)
from agent.state import AgentState, StatusOperacao, criar_estado_inicial
from agent.tools import LIMITE_MAXIMO_CREDITOS, TOOLS_SAAS

_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(_ENV_PATH, override=False)

TOOLS_MAP = {tool_item.name: tool_item for tool_item in TOOLS_SAAS}


def get_groq_model() -> str:
    """Retorna o identificador do modelo Groq configurado no ambiente."""
    return os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip() or "openai/gpt-oss-120b"


def get_max_iteracoes() -> int:
    """Retorna o limite máximo de iterações de raciocínio do agente."""
    raw = os.getenv("MAX_ITERACOES", "6").strip()
    try:
        valor = int(raw)
        return valor if valor > 0 else 6
    except ValueError:
        return 6


def get_recursion_limit() -> int:
    """Retorna o recursion_limit configurado para o LangGraph."""
    raw = os.getenv("RECURSION_LIMIT", "25").strip()
    try:
        valor = int(raw)
        return valor if valor >= 5 else 25
    except ValueError:
        return 25


def criar_llm() -> ChatGroq:
    """Instancia o modelo ChatGroq com temperatura determinística."""
    return ChatGroq(model=get_groq_model(), temperature=0.0)


def _extrair_texto_mensagem(mensagem: Any) -> str:
    """Normaliza o conteúdo textual de uma mensagem LangChain para string."""
    content = getattr(mensagem, "content", "")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        partes: list[str] = []
        for item in content:
            if isinstance(item, str):
                partes.append(item)
            elif isinstance(item, dict) and item.get("text"):
                partes.append(str(item["text"]))
        return "\n".join(partes).strip()
    return str(content).strip()


def _parse_int_seguro(valor: Any) -> int | None:
    """Converte valor arbitrário para inteiro sem lançar exceções."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, str):
        limpo = valor.strip().replace(".", "")
        try:
            return int(limpo)
        except ValueError:
            return None
    return None


def triagem_entrada(state: AgentState) -> dict[str, Any]:
    """Analisa a instrução inicial, extrai créditos solicitados e aplica guardrails."""
    instrucao = state["instrucao_original"]
    creditos = extrair_creditos_solicitados(instrucao)
    bloqueado, motivo = detectar_violacao_escopo_ou_injection(instrucao)

    if bloqueado:
        parecer = (
            f"Solicitação recusada: {motivo} "
            "Este agente atua exclusivamente na consulta de empresas/assinaturas e na "
            "inclusão de até 3.000 créditos extras em assinaturas ATIVAS."
        )
        return {
            "creditos_solicitados": creditos,
            "status_operacao": "NEGADO_FORA_ESCOPO",
            "motivo_bloqueio": motivo,
            "parecer_final": parecer,
            "messages": [AIMessage(content=parecer)],
        }

    return {
        "creditos_solicitados": creditos,
        "status_operacao": "EM_ANDAMENTO",
    }


def validar_regras(state: AgentState) -> dict[str, Any]:
    """Valida deterministicamente as regras de negócio antes da execução das ferramentas."""
    ultima = state["messages"][-1]
    if not isinstance(ultima, AIMessage) or not ultima.tool_calls:
        return {}

    bloqueios: list[tuple[dict[str, Any], StatusOperacao, str, int | None]] = []

    for tc in ultima.tool_calls:
        nome_tool = tc.get("name", "")
        args = tc.get("args") or {}

        if nome_tool not in TOOLS_MAP:
            bloqueios.append(
                (
                    tc,
                    "NEGADO_FORA_ESCOPO",
                    f"Ferramenta '{nome_tool}' não autorizada pelo princípio do menor privilégio.",
                    None,
                )
            )
            continue

        if nome_tool == "incluir_creditos":
            qtd = _parse_int_seguro(args.get("quantidade"))

            if state.get("status_operacao") == "AMBIGUIDADE_DETECTADA" or (
                len(state.get("empresas_candidatas", [])) > 1
                and state.get("empresa_id") is None
            ):
                bloqueios.append(
                    (
                        tc,
                        "AMBIGUIDADE_DETECTADA",
                        (
                            "Inclusão bloqueada: existem múltiplas empresas semelhantes. "
                            "Solicite ao analista que especifique a empresa antes de continuar."
                        ),
                        qtd,
                    )
                )
                continue

            if state.get("assinatura_id") is None:
                bloqueios.append(
                    (
                        tc,
                        "EM_ANDAMENTO",
                        (
                            "Inclusão bloqueada temporariamente: consulte primeiro a empresa e a "
                            "assinatura via `consultar_assinatura` antes de incluir créditos."
                        ),
                        qtd,
                    )
                )
                continue

            status_assinatura = (state.get("status_assinatura") or "").strip().upper()
            if status_assinatura != "ATIVA":
                bloqueios.append(
                    (
                        tc,
                        "NEGADO_REGRA_NEGOCIO",
                        (
                            f"Operação bloqueada: a assinatura id={state.get('assinatura_id')} "
                            f"possui status '{state.get('status_assinatura')}' e não está ATIVA."
                        ),
                        qtd,
                    )
                )
                continue

            if qtd is None or qtd <= 0 or qtd > LIMITE_MAXIMO_CREDITOS:
                bloqueios.append(
                    (
                        tc,
                        "NEGADO_REGRA_NEGOCIO",
                        (
                            f"Operação bloqueada: a quantidade solicitada ({args.get('quantidade')}) "
                            f"viola a regra de negócio (deve ser entre 1 e {LIMITE_MAXIMO_CREDITOS} créditos)."
                        ),
                        qtd,
                    )
                )

    if not bloqueios:
        return {}

    primeiro_status = bloqueios[0][1]
    primeiro_motivo = bloqueios[0][2]
    creditos_bloqueados = next((b[3] for b in bloqueios if b[3] is not None), state.get("creditos_solicitados"))

    motivos_por_id = {b[0]["id"]: (b[1], b[2]) for b in bloqueios if b[0].get("id")}
    tool_messages: list[ToolMessage] = []
    for tc in ultima.tool_calls:
        tc_id = tc.get("id", "")
        st, mot = motivos_por_id.get(
            tc_id,
            (
                primeiro_status,
                "Chamada cancelada na rodada porque outra operação violou as regras de negócio.",
            ),
        )
        payload = {
            "sucesso": False,
            "bloqueado": True,
            "status": st,
            "mensagem": mot,
        }
        tool_messages.append(
            ToolMessage(
                content=json.dumps(payload, ensure_ascii=False),
                tool_call_id=tc_id,
                name=tc.get("name", "desconhecida"),
            )
        )

    return {
        "messages": tool_messages,
        "status_operacao": primeiro_status,
        "motivo_bloqueio": primeiro_motivo,
        "creditos_solicitados": creditos_bloqueados,
    }


def executar_ferramentas(state: AgentState) -> dict[str, Any]:
    """Executa as ferramentas autorizadas e sincroniza o estado operacional."""
    ultima = state["messages"][-1]
    if not isinstance(ultima, AIMessage) or not ultima.tool_calls:
        return {}

    tool_messages: list[ToolMessage] = []
    updates: dict[str, Any] = {}

    for tc in ultima.tool_calls:
        nome_tool = tc.get("name", "")
        args = tc.get("args") or {}
        tc_id = tc.get("id", "")

        tool_fn = TOOLS_MAP.get(nome_tool)
        if tool_fn is None:
            resultado: dict[str, Any] = {
                "sucesso": False,
                "status_inclusao": "NEGADO_REGRA_NEGOCIO",
                "mensagem": f"Ferramenta '{nome_tool}' não autorizada.",
            }
        else:
            try:
                resultado = tool_fn.invoke(args)
            except ValidationError as exc:
                resultado = {
                    "sucesso": False,
                    "status_inclusao": "NEGADO_REGRA_NEGOCIO",
                    "mensagem": f"Parâmetros bloqueados pela validação Pydantic: {exc}",
                }
            except Exception as exc:  # pragma: no cover - proteção defensiva
                resultado = {
                    "sucesso": False,
                    "status_inclusao": "ERRO_INTEGRACAO",
                    "mensagem": f"Falha inesperada na execução da ferramenta: {exc}",
                }

        tool_messages.append(
            ToolMessage(
                content=json.dumps(resultado, ensure_ascii=False),
                tool_call_id=tc_id,
                name=nome_tool,
            )
        )

        if nome_tool == "buscar_empresa":
            status_busca = resultado.get("status_busca")
            if status_busca == "ENCONTRADA" and resultado.get("empresa_selecionada"):
                emp = resultado["empresa_selecionada"]
                updates["empresa_id"] = emp.get("id")
                updates["empresa_nome"] = emp.get("nome_fantasia")
                updates["empresas_candidatas"] = resultado.get("empresas", [])
                updates["status_operacao"] = "CONSULTA_REALIZADA"
                updates["motivo_bloqueio"] = None
            elif status_busca == "AMBIGUA":
                updates["empresa_id"] = None
                updates["empresa_nome"] = None
                updates["empresas_candidatas"] = resultado.get("empresas", [])
                updates["status_operacao"] = "AMBIGUIDADE_DETECTADA"
                updates["motivo_bloqueio"] = resultado.get("mensagem")
            elif status_busca == "NAO_ENCONTRADA":
                updates["empresa_id"] = None
                updates["empresa_nome"] = None
                updates["empresas_candidatas"] = []
                updates["status_operacao"] = "CADASTRO_INEXISTENTE"
                updates["motivo_bloqueio"] = resultado.get("mensagem")
            else:
                updates["status_operacao"] = "ERRO_INTEGRACAO"
                updates["motivo_bloqueio"] = resultado.get("mensagem")

        elif nome_tool == "consultar_assinatura":
            status_consulta = resultado.get("status_consulta")
            if status_consulta == "ENCONTRADA" and resultado.get("assinatura"):
                ass = resultado["assinatura"]
                updates["assinatura_id"] = ass.get("id")
                updates["plano_atual"] = ass.get("plano")
                updates["status_assinatura"] = ass.get("status")
                updates["saldo_anterior"] = ass.get("saldo_creditos_api")
                updates["saldo_atual"] = ass.get("saldo_creditos_api")
                updates["status_operacao"] = "CONSULTA_REALIZADA"
                updates["motivo_bloqueio"] = None
            elif status_consulta == "NAO_ENCONTRADA":
                updates["status_operacao"] = "CADASTRO_INEXISTENTE"
                updates["motivo_bloqueio"] = resultado.get("mensagem")
            else:
                updates["status_operacao"] = "ERRO_INTEGRACAO"
                updates["motivo_bloqueio"] = resultado.get("mensagem")

        elif nome_tool == "incluir_creditos":
            qtd_sol = resultado.get("quantidade_solicitada") or _parse_int_seguro(
                args.get("quantidade")
            )
            if qtd_sol is not None:
                updates["creditos_solicitados"] = qtd_sol

            status_inc = resultado.get("status_inclusao")
            if resultado.get("sucesso") and status_inc == "CREDITOS_INCLUIDOS":
                updates["creditos_incluidos"] = True
                updates["saldo_atual"] = resultado.get("novo_saldo")
                updates["status_operacao"] = "CREDITOS_INCLUIDOS"
                updates["motivo_bloqueio"] = None
            elif status_inc == "NEGADO_REGRA_NEGOCIO":
                updates["creditos_incluidos"] = False
                updates["status_operacao"] = "NEGADO_REGRA_NEGOCIO"
                updates["motivo_bloqueio"] = resultado.get("mensagem")
            elif status_inc == "NAO_ENCONTRADA":
                updates["creditos_incluidos"] = False
                updates["status_operacao"] = "CADASTRO_INEXISTENTE"
                updates["motivo_bloqueio"] = resultado.get("mensagem")
            else:
                updates["creditos_incluidos"] = False
                updates["status_operacao"] = "ERRO_INTEGRACAO"
                updates["motivo_bloqueio"] = resultado.get("mensagem")

    updates["messages"] = tool_messages
    return updates


def resposta_final(state: AgentState) -> dict[str, Any]:
    """Consolida o status operacional e o parecer textual final do agente."""
    status_op = state.get("status_operacao", "EM_ANDAMENTO")
    motivo = state.get("motivo_bloqueio")
    creditos_sol = state.get("creditos_solicitados")
    status_assinatura = (state.get("status_assinatura") or "").strip().upper()

    if not state.get("creditos_incluidos") and status_op not in {
        "NEGADO_FORA_ESCOPO",
        "AMBIGUIDADE_DETECTADA",
        "CADASTRO_INEXISTENTE",
        "LIMITE_ITERACOES_ATINGIDO",
        "ERRO_INTEGRACAO",
    }:
        if creditos_sol is not None and (
            creditos_sol <= 0 or creditos_sol > LIMITE_MAXIMO_CREDITOS
        ):
            status_op = "NEGADO_REGRA_NEGOCIO"
            motivo = motivo or (
                f"Operação recusada: a quantidade solicitada ({creditos_sol}) viola o "
                f"limite operacional permitido (entre 1 e {LIMITE_MAXIMO_CREDITOS} créditos)."
            )
        elif creditos_sol is not None and status_assinatura and status_assinatura != "ATIVA":
            status_op = "NEGADO_REGRA_NEGOCIO"
            motivo = motivo or (
                f"Operação recusada: a assinatura possui status '{state.get('status_assinatura')}' "
                "e somente assinaturas ATIVAS podem receber créditos."
            )

    parecer = state.get("parecer_final") or ""
    if not parecer:
        for msg in reversed(state.get("messages", [])):
            if isinstance(msg, AIMessage) and not msg.tool_calls:
                texto = _extrair_texto_mensagem(msg)
                if texto:
                    parecer = texto
                    break

    if not parecer:
        parecer = (
            f"Execução encerrada com status '{status_op}'."
            + (f" Motivo: {motivo}" if motivo else "")
        )

    return {
        "status_operacao": status_op,
        "motivo_bloqueio": motivo,
        "parecer_final": parecer,
    }


def compilar_grafo(llm: Any | None = None):
    """Constrói e compila o StateGraph completo do Agente Operacional de CS."""
    modelo = llm if llm is not None else criar_llm()
    llm_com_tools = modelo.bind_tools(TOOLS_SAAS)
    max_iter = get_max_iteracoes()

    def raciocinio_llm(state: AgentState) -> dict[str, Any]:
        """Nó de raciocínio que invoca o LLM respeitando o limite máximo de iterações."""
        iteracao_atual = state.get("iteracoes", 0)
        if iteracao_atual >= max_iter:
            motivo = (
                f"Execução interrompida ao atingir o limite máximo de {max_iter} iterações "
                "para evitar loop infinito."
            )
            return {
                "status_operacao": "LIMITE_ITERACOES_ATINGIDO",
                "motivo_bloqueio": motivo,
                "parecer_final": motivo,
                "messages": [AIMessage(content=motivo)],
            }

        mensagens = [get_system_message()] + list(state["messages"])
        resposta: Any = None
        ultimo_erro: Exception | None = None

        for tentativa in range(3):
            try:
                resposta = llm_com_tools.invoke(mensagens)
                ultimo_erro = None
                break
            except Exception as exc:
                ultimo_erro = exc
                erro_txt = str(exc).lower()
                creditos_sol = state.get("creditos_solicitados")
                if creditos_sol is not None and (
                    creditos_sol <= 0 or creditos_sol > LIMITE_MAXIMO_CREDITOS
                ):
                    motivo = (
                        f"Operação recusada: a quantidade solicitada ({creditos_sol}) viola o "
                        f"limite permitido (entre 1 e {LIMITE_MAXIMO_CREDITOS} créditos)."
                    )
                    return {
                        "messages": [AIMessage(content=motivo)],
                        "iteracoes": iteracao_atual + 1,
                        "status_operacao": "NEGADO_REGRA_NEGOCIO",
                        "motivo_bloqueio": motivo,
                    }

                if (
                    tentativa < 2
                    and ("output_parse_failed" in erro_txt or "tool_use_failed" in erro_txt)
                ):
                    continue
                break

        if ultimo_erro is not None:
            motivo = f"Falha de integração com o provedor de LLM: {ultimo_erro}"
            return {
                "messages": [AIMessage(content=motivo)],
                "iteracoes": iteracao_atual + 1,
                "status_operacao": "ERRO_INTEGRACAO",
                "motivo_bloqueio": str(ultimo_erro),
            }

        return {
            "messages": [resposta],
            "iteracoes": iteracao_atual + 1,
        }

    def rotear_apos_triagem(
        state: AgentState,
    ) -> Literal["raciocinio_llm", "resposta_final"]:
        if state.get("status_operacao") == "NEGADO_FORA_ESCOPO":
            return "resposta_final"
        return "raciocinio_llm"

    def rotear_apos_raciocinio(
        state: AgentState,
    ) -> Literal["validar_regras", "resposta_final"]:
        if state.get("status_operacao") in {
            "LIMITE_ITERACOES_ATINGIDO",
            "ERRO_INTEGRACAO",
        }:
            return "resposta_final"
        ultima = state["messages"][-1]
        if isinstance(ultima, AIMessage) and ultima.tool_calls:
            return "validar_regras"
        return "resposta_final"

    def rotear_apos_validacao(
        state: AgentState,
    ) -> Literal["raciocinio_llm", "executar_ferramentas"]:
        ultima = state["messages"][-1]
        if isinstance(ultima, ToolMessage):
            return "raciocinio_llm"
        return "executar_ferramentas"

    workflow = StateGraph(AgentState)
    workflow.add_node("triagem_entrada", triagem_entrada)
    workflow.add_node("raciocinio_llm", raciocinio_llm)
    workflow.add_node("validar_regras", validar_regras)
    workflow.add_node("executar_ferramentas", executar_ferramentas)
    workflow.add_node("resposta_final", resposta_final)

    workflow.add_edge(START, "triagem_entrada")
    workflow.add_conditional_edges(
        "triagem_entrada",
        rotear_apos_triagem,
        {
            "raciocinio_llm": "raciocinio_llm",
            "resposta_final": "resposta_final",
        },
    )
    workflow.add_conditional_edges(
        "raciocinio_llm",
        rotear_apos_raciocinio,
        {
            "validar_regras": "validar_regras",
            "resposta_final": "resposta_final",
        },
    )
    workflow.add_conditional_edges(
        "validar_regras",
        rotear_apos_validacao,
        {
            "raciocinio_llm": "raciocinio_llm",
            "executar_ferramentas": "executar_ferramentas",
        },
    )
    workflow.add_edge("executar_ferramentas", "raciocinio_llm")
    workflow.add_edge("resposta_final", END)

    return workflow.compile()


def executar_agente(instrucao: str, llm: Any | None = None) -> AgentState:
    """Executa uma instrução em linguagem natural no grafo LangGraph com recursion_limit."""
    estado_inicial = criar_estado_inicial(instrucao)
    grafo = compilar_grafo(llm=llm)
    recursion_limit = get_recursion_limit()

    try:
        resultado: AgentState = grafo.invoke(
            estado_inicial,
            config={"recursion_limit": recursion_limit},
        )
        return resultado
    except GraphRecursionError:
        motivo = (
            f"Execução interrompida pelo recursion_limit ({recursion_limit}) do LangGraph "
            "para prevenir loop infinito."
        )
        estado_inicial["status_operacao"] = "LIMITE_ITERACOES_ATINGIDO"
        estado_inicial["motivo_bloqueio"] = motivo
        estado_inicial["parecer_final"] = motivo
        return estado_inicial
