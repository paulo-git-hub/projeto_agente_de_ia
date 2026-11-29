#!/usr/bin/env python3

"""Inicia todos os serviços do projeto (Docker api-saas, API FastAPI e Frontend Vite).

Compatível com PowerShell (Windows) e Bash (Git Bash, WSL, Linux e macOS),
utilizando apenas a biblioteca padrão do Python 3.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import IO, Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT_DIR = Path(__file__).resolve().parent
API_SAAS_DIR = ROOT_DIR / "api-saas"
SAAS_AGENT_DIR = ROOT_DIR / "saas-agent"
SAAS_WEB_DIR = ROOT_DIR / "saas-web"
RUNTIME_DIR = ROOT_DIR / ".runtime"
PIDS_FILE = RUNTIME_DIR / "pids.json"

SAAS_HEALTH_URL = "http://127.0.0.1:8002/health"
AGENT_HEALTH_URL = "http://127.0.0.1:8001/health"
WEB_URL = "http://127.0.0.1:5173"


def _log(msg: str) -> None:
    print(f"[start-system] {msg}", flush=True)


def _erro(msg: str) -> None:
    print(f"[start-system] ERRO: {msg}", file=sys.stderr, flush=True)


def _exigir_binario(nome: str, dica: str) -> str:
    caminho = shutil.which(nome)
    if not caminho:
        raise RuntimeError(f"Executável '{nome}' não encontrado no PATH. {dica}")
    return caminho


def _http_ok(url: str, timeout: float = 2.0) -> bool:
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 400
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def _ler_final_log(log_file: Path, linhas: int = 25) -> str:
    if not log_file.exists():
        return "(sem arquivo de log gerado)"
    try:
        conteudo = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(conteudo[-linhas:]) if conteudo else "(log vazio)"
    except OSError as exc:
        return f"(falha ao ler log: {exc})"


def _aguardar_http(
    url: str,
    nome_servico: str,
    timeout_s: int,
    proc: subprocess.Popen[bytes] | None = None,
    log_file: Path | None = None,
) -> None:
    inicio = time.monotonic()
    while time.monotonic() - inicio < timeout_s:
        if proc is not None and proc.poll() is not None:
            detalhe = _ler_final_log(log_file) if log_file else ""
            raise RuntimeError(
                f"{nome_servico} encerrou inesperadamente (código {proc.returncode}).\n{detalhe}"
            )
        if _http_ok(url, timeout=2.0):
            return
        time.sleep(1.0)

    detalhe = _ler_final_log(log_file) if log_file else ""
    raise RuntimeError(
        f"Timeout ({timeout_s}s) aguardando {nome_servico} responder em {url}.\n{detalhe}"
    )


def _iniciar_background(
    cmd: list[str], cwd: Path, log_file: Path
) -> subprocess.Popen[bytes]:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    log_fh: IO[bytes] = open(log_file, "ab")
    try:
        kwargs: dict[str, Any] = {
            "cwd": str(cwd),
            "stdin": subprocess.DEVNULL,
            "stdout": log_fh,
            "stderr": subprocess.STDOUT,
        }
        if os.name == "nt":
            kwargs["creationflags"] = (
                subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
            )
        else:
            kwargs["start_new_session"] = True
            kwargs["close_fds"] = True

        return subprocess.Popen(cmd, **kwargs)
    finally:
        log_fh.close()


def _localizar_python_venv() -> Path | None:
    candidatos = [
        SAAS_AGENT_DIR / ".venv" / "Scripts" / "python.exe",
        SAAS_AGENT_DIR / ".venv" / "bin" / "python",
    ]
    for candidato in candidatos:
        if candidato.exists():
            return candidato
    return None


def _executar_sync(cmd: list[str], cwd: Path, descricao: str) -> None:
    _log(f"{descricao}...")
    res = subprocess.run(cmd, cwd=str(cwd), check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Falha ao executar '{' '.join(cmd)}' (código {res.returncode}).")


def _subir_docker(reset_db: bool) -> None:
    docker_bin = _exigir_binario(
        "docker", "Instale ou inicie o Docker / Docker Desktop antes de prosseguir."
    )
    if reset_db:
        _executar_sync(
            [docker_bin, "compose", "down", "-v"],
            API_SAAS_DIR,
            "Resetando banco PostgreSQL do api-saas (docker compose down -v)",
        )

    _executar_sync(
        [docker_bin, "compose", "up", "-d"],
        API_SAAS_DIR,
        "Subindo containers Docker do sistema SaaS base (api-saas :8002)",
    )
    _log("Aguardando healthcheck da API SaaS (:8002)...")
    _aguardar_http(SAAS_HEALTH_URL, "API SaaS (Docker :8002)", timeout_s=45)
    _log("API SaaS + PostgreSQL ativos em http://localhost:8002")


def _subir_agente(skip_install: bool) -> int | None:
    if _http_ok(AGENT_HEALTH_URL, timeout=1.5):
        _log("API do Agente (:8001) já está em execução.")
        return None

    env_file = SAAS_AGENT_DIR / ".env"
    if not env_file.exists():
        raise RuntimeError(
            f"Arquivo '{env_file}' não encontrado. "
            "Copie 'saas-agent/.env.example' para 'saas-agent/.env' e configure sua GROQ_API_KEY."
        )

    venv_python = _localizar_python_venv()
    if venv_python is None:
        if skip_install:
            raise RuntimeError(
                "Ambiente virtual 'saas-agent/.venv' não encontrado (--skip-install ativo). "
                "Execute 'cd saas-agent && uv sync' antes de iniciar."
            )
        uv_bin = _exigir_binario(
            "uv", "Instale o 'uv' ou crie a .venv em saas-agent antes de prosseguir."
        )
        _executar_sync([uv_bin, "sync"], SAAS_AGENT_DIR, "Instalando dependências do saas-agent via uv")
        venv_python = _localizar_python_venv()
        if venv_python is None:
            raise RuntimeError("Não foi possível localizar o Python em 'saas-agent/.venv'.")

    log_agent = RUNTIME_DIR / "saas-agent.log"
    _log("Iniciando API FastAPI do Agente em segundo plano (http://127.0.0.1:8001)...")
    proc = _iniciar_background(
        [
            str(venv_python),
            "-m",
            "uvicorn",
            "api.server:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8001",
        ],
        cwd=SAAS_AGENT_DIR,
        log_file=log_agent,
    )
    _aguardar_http(
        AGENT_HEALTH_URL,
        "API do Agente (:8001)",
        timeout_s=30,
        proc=proc,
        log_file=log_agent,
    )
    _log(f"API do Agente ativa (PID {proc.pid}) em http://localhost:8001")
    return proc.pid


def _subir_web(skip_install: bool) -> int | None:
    if _http_ok(WEB_URL, timeout=1.5):
        _log("Interface Web React + Vite (:5173) já está em execução.")
        return None

    node_modules = SAAS_WEB_DIR / "node_modules"
    if not node_modules.exists():
        if skip_install:
            raise RuntimeError(
                "Dependências 'saas-web/node_modules' não encontradas (--skip-install ativo). "
                "Execute 'cd saas-web && npm install' antes de iniciar."
            )
        npm_bin = _exigir_binario("npm", "Instale o Node.js 20+ e npm.")
        _executar_sync([npm_bin, "install"], SAAS_WEB_DIR, "Instalando dependências do saas-web via npm")

    node_bin = shutil.which("node")
    vite_js = SAAS_WEB_DIR / "node_modules" / "vite" / "bin" / "vite.js"
    if node_bin and vite_js.exists():
        cmd = [node_bin, str(vite_js), "--host", "127.0.0.1", "--port", "5173"]
    else:
        npm_bin = _exigir_binario("npm", "Instale o Node.js 20+ e npm.")
        cmd = [npm_bin, "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"]

    log_web = RUNTIME_DIR / "saas-web.log"
    _log("Iniciando Interface Web React + Vite em segundo plano (http://127.0.0.1:5173)...")
    proc = _iniciar_background(cmd, cwd=SAAS_WEB_DIR, log_file=log_web)
    _aguardar_http(
        WEB_URL,
        "Interface Web (:5173)",
        timeout_s=30,
        proc=proc,
        log_file=log_web,
    )
    _log(f"Interface Web ativa (PID {proc.pid}) em http://localhost:5173")
    return proc.pid


def _registrar_pids(agent_pid: int | None, web_pid: int | None) -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    atual: dict[str, Any] = {}
    if PIDS_FILE.exists():
        try:
            lido = json.loads(PIDS_FILE.read_text(encoding="utf-8"))
            if isinstance(lido, dict):
                atual = lido
        except (OSError, json.JSONDecodeError):
            atual = {}

    if agent_pid is not None:
        atual["saas_agent_pid"] = agent_pid
    if web_pid is not None:
        atual["saas_web_pid"] = web_pid
    atual["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
    PIDS_FILE.write_text(json.dumps(atual, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Inicia os containers Docker (api-saas, resetando o banco ao seed inicial por padrão), "
            "API FastAPI (saas-agent) e Interface Web (saas-web)."
        )
    )
    db_group = parser.add_mutually_exclusive_group()
    db_group.add_argument(
        "--keep-db",
        action="store_true",
        help="Preserva os dados atuais do PostgreSQL sem executar 'docker compose down -v'.",
    )
    db_group.add_argument(
        "--reset-db",
        action="store_true",
        help="Comportamento padrão: reseta o banco PostgreSQL (docker compose down -v) antes de iniciar.",
    )
    parser.add_argument(
        "--skip-install",
        action="store_true",
        help="Não executa instalação automática de dependências (.venv / node_modules).",
    )
    args = parser.parse_args()

    try:
        _subir_docker(reset_db=not args.keep_db)
        agent_pid = _subir_agente(skip_install=args.skip_install)
        web_pid = _subir_web(skip_install=args.skip_install)
        _registrar_pids(agent_pid, web_pid)
    except Exception as exc:
        _erro(str(exc))
        return 1

    print(
        "\n============================================================================\n"
        " Sistema CS B2B iniciado com sucesso!\n"
        " - Interface Web (Console CS): http://localhost:5173\n"
        " - Swagger API do Agente     : http://localhost:8001/docs\n"
        " - Swagger API SaaS Base     : http://localhost:8002/docs\n"
        f" - Logs em                   : {RUNTIME_DIR}\n"
        " - Para encerrar tudo        : python stop-system.py (ou ./stop-system.py)\n"
        "==============================================================================",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
