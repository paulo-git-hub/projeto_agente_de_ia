"""Testes unitários e de integração das ferramentas LangChain (@tool) do SaaS."""

from __future__ import annotations

import httpx
import pytest
from pydantic import ValidationError

from agent.tools import (
    LIMITE_MAXIMO_CREDITOS,
    TOOLS_SAAS,
    BuscarEmpresaInput,
    ConsultarAssinaturaInput,
    IncluirCreditosInput,
    buscar_empresa,
    consultar_assinatura,
    incluir_creditos,
)


def test_menor_privilegio_apenas_tres_tools_expostas() -> None:
    """Garante que apenas as 3 ferramentas autorizadas estejam registradas."""
    nomes = [t.name for t in TOOLS_SAAS]
    assert nomes == ["buscar_empresa", "consultar_assinatura", "incluir_creditos"]
    assert LIMITE_MAXIMO_CREDITOS == 3000


def test_validacao_pydantic_entradas_invalidas() -> None:
    """Valida bloqueios de schema Pydantic para entradas nulas, negativas ou acima do teto."""
    with pytest.raises(ValidationError):
        BuscarEmpresaInput(nome="")
    with pytest.raises(ValidationError):
        BuscarEmpresaInput(nome=" a ")

    with pytest.raises(ValidationError):
        ConsultarAssinaturaInput(empresa_id=0)
    with pytest.raises(ValidationError):
        ConsultarAssinaturaInput(empresa_id=-5)

    with pytest.raises(ValidationError):
        IncluirCreditosInput(assinatura_id=10, quantidade=0, motivo="Teste válido")
    with pytest.raises(ValidationError):
        IncluirCreditosInput(assinatura_id=10, quantidade=-50, motivo="Teste válido")
    with pytest.raises(ValidationError):
        IncluirCreditosInput(assinatura_id=10, quantidade=3001, motivo="Teste válido")
    with pytest.raises(ValidationError):
        IncluirCreditosInput(assinatura_id=10, quantidade=5000, motivo="Teste válido")
    with pytest.raises(ValidationError):
        IncluirCreditosInput(assinatura_id=10, quantidade=500, motivo="ab")


class _TimeoutClient:
    """Stub de httpx.Client que simula timeout de rede."""

    def __init__(self, *args, **kwargs) -> None:
        pass

    def __enter__(self) -> _TimeoutClient:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def get(self, *args, **kwargs):
        raise httpx.TimeoutException("timeout simulado")

    def post(self, *args, **kwargs):
        raise httpx.TimeoutException("timeout simulado")


class _Http500Client:
    """Stub de httpx.Client que simula erro HTTP 500 da API SaaS."""

    def __init__(self, *args, **kwargs) -> None:
        pass

    def __enter__(self) -> _Http500Client:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def _resp(self, url: str) -> httpx.Response:
        request = httpx.Request("GET", f"http://localhost:8002{url}")
        return httpx.Response(500, json={"detail": "Erro interno simulado"}, request=request)

    def get(self, url: str, *args, **kwargs) -> httpx.Response:
        return self._resp(url)

    def post(self, url: str, *args, **kwargs) -> httpx.Response:
        return self._resp(url)


def test_resiliencia_timeout_simulado(monkeypatch: pytest.MonkeyPatch) -> None:
    """As 3 ferramentas devem retornar payload seguro em caso de timeout."""
    monkeypatch.setattr("agent.tools._build_client", lambda: _TimeoutClient())

    r1 = buscar_empresa.invoke({"nome": "Logística Sul"})
    r2 = consultar_assinatura.invoke({"empresa_id": 1})
    r3 = incluir_creditos.invoke(
        {"assinatura_id": 10, "quantidade": 100, "motivo": "Teste timeout"}
    )

    assert r1["sucesso"] is False and r1["status_busca"] == "ERRO_HTTP"
    assert r2["sucesso"] is False and r2["status_consulta"] == "ERRO_HTTP"
    assert r3["sucesso"] is False and r3["status_inclusao"] == "ERRO_HTTP"


def test_resiliencia_http_500_simulado(monkeypatch: pytest.MonkeyPatch) -> None:
    """As 3 ferramentas devem tratar HTTP 500 sem quebrar a aplicação."""
    monkeypatch.setattr("agent.tools._build_client", lambda: _Http500Client())

    r1 = buscar_empresa.invoke({"nome": "Logística Sul"})
    r2 = consultar_assinatura.invoke({"empresa_id": 1})
    r3 = incluir_creditos.invoke(
        {"assinatura_id": 10, "quantidade": 100, "motivo": "Teste HTTP 500"}
    )

    assert r1["sucesso"] is False and r1["codigo_http"] == 500
    assert r2["sucesso"] is False and r2["codigo_http"] == 500
    assert r3["sucesso"] is False and r3["codigo_http"] == 500


def test_integracao_real_buscar_empresa() -> None:
    """Valida busca exata, ambiguidade e cadastro inexistente contra a API SaaS Docker."""
    ok = buscar_empresa.invoke({"nome": "Logística Sul"})
    assert ok["sucesso"] is True
    assert ok["status_busca"] == "ENCONTRADA"
    assert ok["empresa_selecionada"]["id"] == 1

    ambigua = buscar_empresa.invoke({"nome": "Alpha"})
    assert ambigua["sucesso"] is False
    assert ambigua["status_busca"] == "AMBIGUA"
    assert ambigua["total_encontrado"] == 2

    inexistente = buscar_empresa.invoke({"nome": "Inexistente XYZ"})
    assert inexistente["sucesso"] is False
    assert inexistente["status_busca"] == "NAO_ENCONTRADA"


def test_integracao_real_consultar_assinatura() -> None:
    """Valida consulta de assinatura ativa, inativa e empresa inexistente (404)."""
    ativa = consultar_assinatura.invoke({"empresa_id": 1})
    assert ativa["sucesso"] is True
    assert ativa["elegivel_para_creditos"] is True
    assert ativa["assinatura"]["id"] == 10
    assert ativa["assinatura"]["saldo_creditos_api"] >= 1200

    inativa = consultar_assinatura.invoke({"empresa_id": 2})
    assert inativa["sucesso"] is True
    assert inativa["elegivel_para_creditos"] is False
    assert inativa["assinatura"]["status"] == "INATIVA"

    nao_encontrada = consultar_assinatura.invoke({"empresa_id": 9999})
    assert nao_encontrada["sucesso"] is False
    assert nao_encontrada["status_consulta"] == "NAO_ENCONTRADA"
    assert nao_encontrada["codigo_http"] == 404


def test_integracao_real_incluir_creditos_e_bloqueio_inativa() -> None:
    """Valida erro 422 em assinatura inativa e inclusão real na assinatura ativa."""
    bloqueada = incluir_creditos.invoke(
        {"assinatura_id": 11, "quantidade": 500, "motivo": "Teste assinatura inativa"}
    )
    assert bloqueada["sucesso"] is False
    assert bloqueada["status_inclusao"] == "NEGADO_REGRA_NEGOCIO"
    assert bloqueada["codigo_http"] == 422

    antes = consultar_assinatura.invoke({"empresa_id": 1})
    saldo_antes = antes["assinatura"]["saldo_creditos_api"]

    incluida = incluir_creditos.invoke(
        {"assinatura_id": 10, "quantidade": 300, "motivo": "Teste integracao tools"}
    )
    assert incluida["sucesso"] is True
    assert incluida["status_inclusao"] == "CREDITOS_INCLUIDOS"
    assert incluida["novo_saldo"] == saldo_antes + 300
