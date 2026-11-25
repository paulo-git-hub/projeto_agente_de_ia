"""Ferramentas LangChain (@tool) para integração segura com a API SaaS B2B."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

import httpx
from dotenv import load_dotenv
from langchain_core.tools import tool
from pydantic import BaseModel, Field, ValidationError, field_validator

_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(_ENV_PATH, override=False)

LIMITE_MAXIMO_CREDITOS: int = 3000
_MOTIVO_PADRAO_CREDITOS: str = "Bonificação operacional solicitada via CS"


def get_saas_base_url() -> str:
    """Retorna a URL base da API SaaS sem barra final."""
    return os.getenv("SAAS_API_BASE_URL", "http://localhost:8002").strip().rstrip("/")


def get_saas_timeout() -> float:
    """Retorna o timeout HTTP em segundos para chamadas à API SaaS."""
    raw_timeout = os.getenv("SAAS_API_TIMEOUT", "10.0").strip()
    try:
        timeout = float(raw_timeout)
        return timeout if timeout > 0 else 10.0
    except ValueError:
        return 10.0


def _build_client() -> httpx.Client:
    """Cria um cliente HTTPX síncrono com base_url e timeout configurados."""
    return httpx.Client(base_url=get_saas_base_url(), timeout=get_saas_timeout())


def _extract_error_detail(response: httpx.Response) -> str:
    """Extrai mensagem legível de erro a partir de respostas JSON ou texto da API SaaS."""
    try:
        payload = response.json()
        if isinstance(payload, dict) and payload.get("detail"):
            return str(payload["detail"])
    except ValueError:
        pass
    text = response.text.strip()
    return text if text else f"Erro HTTP {response.status_code} na API SaaS."


class EmpresaItem(BaseModel):
    """Representação validada de uma empresa retornada pela API SaaS."""

    id: int
    nome_fantasia: str
    cnpj: str
    dominio_corporativo: str


class AssinaturaItem(BaseModel):
    """Representação validada de uma assinatura retornada pela API SaaS."""

    id: int
    empresa_id: int
    plano: str
    status: str
    saldo_creditos_api: int
    limite_usuarios: int


class BuscarEmpresaInput(BaseModel):
    """Schema de entrada para busca de empresas por nome fantasia."""

    nome: str = Field(
        ...,
        min_length=2,
        max_length=120,
        description="Nome fantasia completo ou parcial da empresa cliente (mínimo 2 caracteres).",
    )

    @field_validator("nome")
    @classmethod
    def validar_nome(cls, value: str) -> str:
        """Remove espaços extras e garante que o termo tenha ao menos 2 caracteres úteis."""
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Informe ao menos 2 caracteres válidos para o nome da empresa.")
        return cleaned


class BuscarEmpresaOutput(BaseModel):
    """Schema estruturado de saída da ferramenta buscar_empresa."""

    sucesso: bool
    status_busca: Literal["ENCONTRADA", "AMBIGUA", "NAO_ENCONTRADA", "ERRO_HTTP"]
    total_encontrado: int = Field(ge=0)
    empresas: list[EmpresaItem] = Field(default_factory=list)
    empresa_selecionada: EmpresaItem | None = None
    mensagem: str
    codigo_http: int | None = None


class ConsultarAssinaturaInput(BaseModel):
    """Schema de entrada para consulta de assinatura por empresa_id."""

    empresa_id: int = Field(
        ...,
        gt=0,
        description="Identificador numérico positivo da empresa (empresa_id).",
    )


class ConsultarAssinaturaOutput(BaseModel):
    """Schema estruturado de saída da ferramenta consultar_assinatura."""

    sucesso: bool
    status_consulta: Literal["ENCONTRADA", "NAO_ENCONTRADA", "ERRO_HTTP"]
    empresa_id: int
    assinatura: AssinaturaItem | None = None
    elegivel_para_creditos: bool = False
    mensagem: str
    codigo_http: int | None = None


class IncluirCreditosInput(BaseModel):
    """Schema de entrada para inclusão de créditos extras em assinatura ativa."""

    assinatura_id: int = Field(
        ...,
        gt=0,
        description="Identificador numérico positivo da assinatura ativa (assinatura_id).",
    )
    quantidade: int = Field(
        ...,
        gt=0,
        le=LIMITE_MAXIMO_CREDITOS,
        description=(
            "Quantidade positiva de créditos extras de API "
            "(mínimo 1 e máximo 3000 por operação)."
        ),
    )
    motivo: str = Field(
        default=_MOTIVO_PADRAO_CREDITOS,
        min_length=3,
        max_length=255,
        description="Justificativa auditável da inclusão de créditos (mínimo 3 caracteres).",
    )

    @field_validator("motivo")
    @classmethod
    def validar_motivo(cls, value: str) -> str:
        """Remove espaços extras e valida comprimento mínimo da justificativa."""
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("O motivo da inclusão de créditos deve ter pelo menos 3 caracteres.")
        return cleaned


class IncluirCreditosOutput(BaseModel):
    """Schema estruturado de saída da ferramenta incluir_creditos."""

    sucesso: bool
    status_inclusao: Literal[
        "CREDITOS_INCLUIDOS",
        "NEGADO_REGRA_NEGOCIO",
        "NAO_ENCONTRADA",
        "ERRO_HTTP",
    ]
    assinatura_id: int
    quantidade_solicitada: int
    motivo: str
    assinatura_atualizada: AssinaturaItem | None = None
    novo_saldo: int | None = None
    mensagem: str
    codigo_http: int | None = None


@tool(args_schema=BuscarEmpresaInput)
def buscar_empresa(nome: str) -> dict[str, Any]:
    """Busca empresas clientes na API SaaS pelo nome fantasia completo ou parcial."""
    nome_limpo = nome.strip()
    if len(nome_limpo) < 2:
        return BuscarEmpresaOutput(
            sucesso=False,
            status_busca="NAO_ENCONTRADA",
            total_encontrado=0,
            mensagem="Termo de busca inválido: informe ao menos 2 caracteres.",
        ).model_dump()

    try:
        with _build_client() as client:
            response = client.get("/empresas", params={"nome": nome_limpo})

        if response.status_code >= 500:
            return BuscarEmpresaOutput(
                sucesso=False,
                status_busca="ERRO_HTTP",
                total_encontrado=0,
                mensagem=_extract_error_detail(response),
                codigo_http=response.status_code,
            ).model_dump()

        if response.status_code != 200:
            return BuscarEmpresaOutput(
                sucesso=False,
                status_busca="ERRO_HTTP",
                total_encontrado=0,
                mensagem=_extract_error_detail(response),
                codigo_http=response.status_code,
            ).model_dump()

        raw_data = response.json()
        if not isinstance(raw_data, list):
            raise ValueError("Resposta inesperada: lista de empresas esperada.")

        empresas = [EmpresaItem.model_validate(item) for item in raw_data]
        total = len(empresas)

        if total == 0:
            return BuscarEmpresaOutput(
                sucesso=False,
                status_busca="NAO_ENCONTRADA",
                total_encontrado=0,
                mensagem=f"Nenhuma empresa encontrada com o nome '{nome_limpo}'.",
                codigo_http=200,
            ).model_dump()

        if total == 1:
            empresa = empresas[0]
            return BuscarEmpresaOutput(
                sucesso=True,
                status_busca="ENCONTRADA",
                total_encontrado=1,
                empresas=empresas,
                empresa_selecionada=empresa,
                mensagem=(
                    f"Empresa localizada: {empresa.nome_fantasia} "
                    f"(empresa_id={empresa.id}, CNPJ={empresa.cnpj})."
                ),
                codigo_http=200,
            ).model_dump()

        matches_exatos = [
            empresa
            for empresa in empresas
            if empresa.nome_fantasia.strip().casefold() == nome_limpo.casefold()
        ]
        if len(matches_exatos) == 1:
            empresa = matches_exatos[0]
            return BuscarEmpresaOutput(
                sucesso=True,
                status_busca="ENCONTRADA",
                total_encontrado=total,
                empresas=empresas,
                empresa_selecionada=empresa,
                mensagem=(
                    f"Empresa localizada por correspondência exata: {empresa.nome_fantasia} "
                    f"(empresa_id={empresa.id})."
                ),
                codigo_http=200,
            ).model_dump()

        nomes = ", ".join(f"{e.nome_fantasia} (id={e.id})" for e in empresas)
        return BuscarEmpresaOutput(
            sucesso=False,
            status_busca="AMBIGUA",
            total_encontrado=total,
            empresas=empresas,
            empresa_selecionada=None,
            mensagem=(
                f"Foram encontradas {total} empresas semelhantes para '{nome_limpo}': {nomes}. "
                "Solicite ao analista que especifique exatamente qual empresa deseja consultar ou bonificar."
            ),
            codigo_http=200,
        ).model_dump()

    except httpx.TimeoutException:
        return BuscarEmpresaOutput(
            sucesso=False,
            status_busca="ERRO_HTTP",
            total_encontrado=0,
            mensagem="Tempo limite excedido ao consultar empresas na API SaaS.",
        ).model_dump()
    except (httpx.RequestError, ValueError, ValidationError) as exc:
        return BuscarEmpresaOutput(
            sucesso=False,
            status_busca="ERRO_HTTP",
            total_encontrado=0,
            mensagem=f"Falha de comunicação ou formato inválido ao buscar empresa: {exc}",
        ).model_dump()


@tool(args_schema=ConsultarAssinaturaInput)
def consultar_assinatura(empresa_id: int) -> dict[str, Any]:
    """Consulta a assinatura vigente, plano, status e saldo de créditos de API de uma empresa."""
    if empresa_id <= 0:
        return ConsultarAssinaturaOutput(
            sucesso=False,
            status_consulta="ERRO_HTTP",
            empresa_id=empresa_id,
            mensagem="O parâmetro empresa_id deve ser um inteiro positivo.",
        ).model_dump()

    try:
        with _build_client() as client:
            response = client.get(f"/assinaturas/{empresa_id}")

        if response.status_code == 404:
            return ConsultarAssinaturaOutput(
                sucesso=False,
                status_consulta="NAO_ENCONTRADA",
                empresa_id=empresa_id,
                mensagem=_extract_error_detail(response),
                codigo_http=404,
            ).model_dump()

        if response.status_code != 200:
            return ConsultarAssinaturaOutput(
                sucesso=False,
                status_consulta="ERRO_HTTP",
                empresa_id=empresa_id,
                mensagem=_extract_error_detail(response),
                codigo_http=response.status_code,
            ).model_dump()

        raw_data = response.json()
        if not isinstance(raw_data, list) or not raw_data:
            return ConsultarAssinaturaOutput(
                sucesso=False,
                status_consulta="NAO_ENCONTRADA",
                empresa_id=empresa_id,
                mensagem="Nenhuma assinatura encontrada para a empresa informada.",
                codigo_http=200,
            ).model_dump()

        assinaturas = [AssinaturaItem.model_validate(item) for item in raw_data]
        selecionada = next(
            (item for item in assinaturas if item.status.strip().upper() == "ATIVA"),
            assinaturas[0],
        )
        elegivel = selecionada.status.strip().upper() == "ATIVA"

        detalhe_elegibilidade = (
            "Assinatura elegível para inclusão de créditos."
            if elegivel
            else (
                f"ATENÇÃO: Assinatura com status '{selecionada.status}' "
                "NÃO é elegível para inclusão de créditos."
            )
        )
        return ConsultarAssinaturaOutput(
            sucesso=True,
            status_consulta="ENCONTRADA",
            empresa_id=empresa_id,
            assinatura=selecionada,
            elegivel_para_creditos=elegivel,
            mensagem=(
                f"Assinatura id={selecionada.id} | Plano={selecionada.plano} | "
                f"Status={selecionada.status} | Saldo atual={selecionada.saldo_creditos_api} créditos. "
                f"{detalhe_elegibilidade}"
            ),
            codigo_http=200,
        ).model_dump()

    except httpx.TimeoutException:
        return ConsultarAssinaturaOutput(
            sucesso=False,
            status_consulta="ERRO_HTTP",
            empresa_id=empresa_id,
            mensagem="Tempo limite excedido ao consultar assinatura na API SaaS.",
        ).model_dump()
    except (httpx.RequestError, ValueError, ValidationError) as exc:
        return ConsultarAssinaturaOutput(
            sucesso=False,
            status_consulta="ERRO_HTTP",
            empresa_id=empresa_id,
            mensagem=f"Falha ao consultar assinatura na API SaaS: {exc}",
        ).model_dump()


@tool(args_schema=IncluirCreditosInput)
def incluir_creditos(
    assinatura_id: int,
    quantidade: int,
    motivo: str = _MOTIVO_PADRAO_CREDITOS,
) -> dict[str, Any]:
    """Inclui créditos extras de API em uma assinatura ATIVA respeitando o teto de 3.000 créditos."""
    motivo_limpo = motivo.strip() if isinstance(motivo, str) else ""
    if assinatura_id <= 0:
        return IncluirCreditosOutput(
            sucesso=False,
            status_inclusao="NEGADO_REGRA_NEGOCIO",
            assinatura_id=assinatura_id,
            quantidade_solicitada=quantidade,
            motivo=motivo_limpo,
            mensagem="O identificador assinatura_id deve ser positivo.",
        ).model_dump()

    if quantidade <= 0 or quantidade > LIMITE_MAXIMO_CREDITOS:
        return IncluirCreditosOutput(
            sucesso=False,
            status_inclusao="NEGADO_REGRA_NEGOCIO",
            assinatura_id=assinatura_id,
            quantidade_solicitada=quantidade,
            motivo=motivo_limpo,
            mensagem=(
                f"Operação bloqueada: a quantidade solicitada ({quantidade}) deve ser "
                f"positiva e não pode ultrapassar {LIMITE_MAXIMO_CREDITOS} créditos por operação."
            ),
        ).model_dump()

    if len(motivo_limpo) < 3:
        motivo_limpo = _MOTIVO_PADRAO_CREDITOS

    try:
        with _build_client() as client:
            response = client.post(
                f"/assinaturas/{assinatura_id}/creditos",
                json={"quantidade": quantidade, "motivo": motivo_limpo},
            )

        if response.status_code in (200, 201):
            assinatura = AssinaturaItem.model_validate(response.json())
            return IncluirCreditosOutput(
                sucesso=True,
                status_inclusao="CREDITOS_INCLUIDOS",
                assinatura_id=assinatura.id,
                quantidade_solicitada=quantidade,
                motivo=motivo_limpo,
                assinatura_atualizada=assinatura,
                novo_saldo=assinatura.saldo_creditos_api,
                mensagem=(
                    f"Inclusão concluída: +{quantidade} créditos na assinatura {assinatura.id}. "
                    f"Novo saldo: {assinatura.saldo_creditos_api} créditos."
                ),
                codigo_http=response.status_code,
            ).model_dump()

        if response.status_code == 404:
            return IncluirCreditosOutput(
                sucesso=False,
                status_inclusao="NAO_ENCONTRADA",
                assinatura_id=assinatura_id,
                quantidade_solicitada=quantidade,
                motivo=motivo_limpo,
                mensagem=_extract_error_detail(response),
                codigo_http=404,
            ).model_dump()

        if response.status_code == 422:
            return IncluirCreditosOutput(
                sucesso=False,
                status_inclusao="NEGADO_REGRA_NEGOCIO",
                assinatura_id=assinatura_id,
                quantidade_solicitada=quantidade,
                motivo=motivo_limpo,
                mensagem=_extract_error_detail(response),
                codigo_http=422,
            ).model_dump()

        return IncluirCreditosOutput(
            sucesso=False,
            status_inclusao="ERRO_HTTP",
            assinatura_id=assinatura_id,
            quantidade_solicitada=quantidade,
            motivo=motivo_limpo,
            mensagem=_extract_error_detail(response),
            codigo_http=response.status_code,
        ).model_dump()

    except httpx.TimeoutException:
        return IncluirCreditosOutput(
            sucesso=False,
            status_inclusao="ERRO_HTTP",
            assinatura_id=assinatura_id,
            quantidade_solicitada=quantidade,
            motivo=motivo_limpo,
            mensagem="Tempo limite excedido ao incluir créditos na API SaaS.",
        ).model_dump()
    except (httpx.RequestError, ValueError, ValidationError) as exc:
        return IncluirCreditosOutput(
            sucesso=False,
            status_inclusao="ERRO_HTTP",
            assinatura_id=assinatura_id,
            quantidade_solicitada=quantidade,
            motivo=motivo_limpo,
            mensagem=f"Falha ao incluir créditos na API SaaS: {exc}",
        ).model_dump()


TOOLS_SAAS = [buscar_empresa, consultar_assinatura, incluir_creditos]
