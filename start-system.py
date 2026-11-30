#!/usr/bin/env python3

"""Inicia todos os serviços do projeto (Docker api-saas, API FastAPI e Frontend Vite).

Compatível com PowerShell (Windows) e Bash (Git Bash, WSL, Linux e macOS),
utilizando apenas a biblioteca padrão do Python 3.
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import platform
import shutil
import signal
import socket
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


@functools.lru_cache(maxsize=1)
def _is_wsl() -> bool:
    if os.name == "nt":
        return False
    if "microsoft" in platform.release().lower():
        return True
    try:
        return "microsoft" in Path("/proc/version").read_text(
            encoding="utf-8", errors="ignore"
        ).lower()
    except OSError:
        return False


@functools.lru_cache(maxsize=None)
def _bin_windows_no_wsl(nome_exe: str) -> str | None:
    if not _is_wsl():
        return None
    for pasta in (Path("/mnt/c/Windows/System32"), Path("/mnt/c/WINDOWS/system32")):
        candidato = pasta / nome_exe
        if candidato.exists():
            return str(candidato)
    return shutil.which(nome_exe)


def _pids_windows_na_porta(porta: int) -> set[int]:
    pids: set[int] = set()
    netstat_cmd: list[str] | None = None
    if os.name == "nt":
        netstat_cmd = ["netstat", "-ano", "-p", "tcp"]
    elif _is_wsl():
        netstat_exe = _bin_windows_no_wsl("netstat.exe")
        if netstat_exe:
            netstat_cmd = [netstat_exe, "-ano", "-p", "tcp"]
        else:
            cmd_exe = _bin_windows_no_wsl("cmd.exe")
            if cmd_exe:
                netstat_cmd = [cmd_exe, "/c", "netstat", "-ano", "-p", "tcp"]

    if not netstat_cmd:
        return pids

    res = subprocess.run(
        netstat_cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    meu_pid = os.getpid()
    sufixo_porta = f":{porta}"
    for linha in res.stdout.splitlines():
        partes = linha.split()
        if len(partes) < 5 or partes[0].upper() != "TCP":
            continue
        endereco_local = partes[1]
        estado = partes[3].upper()
        if estado not in {"LISTENING", "ESCUTANDO", "LISTEN"}:
            continue
        if endereco_local.endswith(sufixo_porta):
            try:
                pid = int(partes[4])
            except ValueError:
                continue
            if pid > 0 and (os.name != "nt" or pid != meu_pid):
                pids.add(pid)
    return pids


def _porta_aberta(porta: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.4)
        if sock.connect_ex((host, porta)) == 0:
            return True
    if _is_wsl():
        return bool(_pids_windows_na_porta(porta))
    return False


def _liberar_porta(porta: int) -> None:
    """Encerra processos escutando na porta no Windows, WSL ou Linux/macOS."""
    pids_encerrados: set[int] = set()
    meu_pid = os.getpid()

    # 1. Ambiente nativo Linux / macOS / WSL (apenas sockets em LISTEN)
    if os.name != "nt":
        lsof_bin = shutil.which("lsof")
        if lsof_bin:
            res = subprocess.run(
                [lsof_bin, "-ti", f"tcp:{porta}", "-sTCP:LISTEN"],
                capture_output=True,
                text=True,
                check=False,
            )
            for linha in res.stdout.splitlines():
                if linha.strip().isdigit():
                    pid = int(linha.strip())
                    if pid > 0 and pid != meu_pid:
                        try:
                            os.kill(pid, signal.SIGKILL)
                            pids_encerrados.add(pid)
                        except OSError:
                            pass
        elif shutil.which("fuser"):
            fuser_bin = shutil.which("fuser")
            assert fuser_bin is not None
            res = subprocess.run(
                [fuser_bin, f"{porta}/tcp"],
                capture_output=True,
                text=True,
                check=False,
            )
            for token in (res.stdout + " " + res.stderr).split():
                if token.isdigit():
                    pid = int(token)
                    if pid > 0 and pid != meu_pid:
                        try:
                            os.kill(pid, signal.SIGKILL)
                            pids_encerrados.add(pid)
                        except OSError:
                            pass

    # 2. Ambiente Windows nativo ou processos Windows chamados a partir do WSL
    taskkill_prefix: list[str] | None = None
    if os.name == "nt":
        taskkill_prefix = ["taskkill"]
    elif _is_wsl():
        taskkill_exe = _bin_windows_no_wsl("taskkill.exe")
        if taskkill_exe:
            taskkill_prefix = [taskkill_exe]
        else:
            cmd_exe = _bin_windows_no_wsl("cmd.exe")
            if cmd_exe:
                taskkill_prefix = [cmd_exe, "/c", "taskkill"]

    if taskkill_prefix:
        for pid in sorted(_pids_windows_na_porta(porta)):
            if pid not in pids_encerrados:
                kill_res = subprocess.run(
                    taskkill_prefix + ["/PID", str(pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
                if kill_res.returncode == 0:
                    pids_encerrados.add(pid)

    if pids_encerrados:
        _log(
            f"Porta {porta} liberada (processos encerrados: "
            f"{', '.join(map(str, sorted(pids_encerrados)))})."
        )
        prazo = time.monotonic() + 3.0
        while time.monotonic() < prazo and _porta_aberta(porta):
            time.sleep(0.2)


def _exigir_binario(nome: str, dica: str) -> str:
    caminho = shutil.which(nome)
    if not caminho:
        raise RuntimeError(f"Executável '{nome}' não encontrado no PATH. {dica}")
    return caminho


def _http_ok(url: str, timeout: float = 4.0) -> bool:
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if 200 <= resp.status < 400:
                return True
    except (urllib.error.URLError, TimeoutError, OSError):
        pass

    if _is_wsl():
        curl_exe = _bin_windows_no_wsl("curl.exe")
        if curl_exe:
            max_time = str(max(1, int(round(timeout))))
            res = subprocess.run(
                [
                    curl_exe,
                    "-s",
                    "-o",
                    "NUL",
                    "-w",
                    "%{http_code}",
                    "--max-time",
                    max_time,
                    url,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            codigo = res.stdout.strip()
            if codigo.isdigit() and 200 <= int(codigo) < 400:
                return True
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
        if _http_ok(url, timeout=4.0):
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
            "close_fds": True,
        }
        if os.name == "nt":
            kwargs["creationflags"] = (
                subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
            )
        else:
            kwargs["start_new_session"] = True

        return subprocess.Popen(cmd, **kwargs)
    finally:
        log_fh.close()


def _localizar_python_venv() -> Path | None:
    if os.name == "nt":
        candidatos = [SAAS_AGENT_DIR / ".venv" / "Scripts" / "python.exe"]
    else:
        candidatos = [SAAS_AGENT_DIR / ".venv" / "bin" / "python"]
        if _is_wsl():
            candidatos.append(SAAS_AGENT_DIR / ".venv" / "Scripts" / "python.exe")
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
    _liberar_porta(8001)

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
        uv_bin = shutil.which("uv") or _bin_windows_no_wsl("uv.exe")
        if not uv_bin:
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
    pid_efetivo = proc.pid
    if _is_wsl() and venv_python.suffix.lower() == ".exe":
        pids_win = _pids_windows_na_porta(8001)
        if pids_win:
            pid_efetivo = next(iter(sorted(pids_win)))
    _log(f"API do Agente ativa (PID {pid_efetivo}) em http://localhost:8001")
    return pid_efetivo


def _subir_web(skip_install: bool) -> int | None:
    _liberar_porta(5173)

    node_modules = SAAS_WEB_DIR / "node_modules"
    if not node_modules.exists():
        if skip_install:
            raise RuntimeError(
                "Dependências 'saas-web/node_modules' não encontradas (--skip-install ativo). "
                "Execute 'cd saas-web && npm install' antes de iniciar."
            )
        cmd_exe = _bin_windows_no_wsl("cmd.exe") if _is_wsl() else None
        if _is_wsl() and shutil.which("node") is None and cmd_exe:
            install_cmd = [cmd_exe, "/c", "npm", "install"]
        else:
            npm_bin = _exigir_binario("npm", "Instale o Node.js 20+ e npm.")
            install_cmd = [npm_bin, "install"]
        _executar_sync(install_cmd, SAAS_WEB_DIR, "Instalando dependências do saas-web via npm")

    node_bin = shutil.which("node") or _bin_windows_no_wsl("node.exe")
    vite_js = SAAS_WEB_DIR / "node_modules" / "vite" / "bin" / "vite.js"
    if node_bin and vite_js.exists():
        cmd = [node_bin, "node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--port", "5173"]
    else:
        cmd_exe = _bin_windows_no_wsl("cmd.exe") if _is_wsl() else None
        if _is_wsl() and cmd_exe:
            cmd = [cmd_exe, "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"]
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
    pid_efetivo = proc.pid
    if _is_wsl() and cmd[0].lower().endswith(".exe"):
        pids_win = _pids_windows_na_porta(5173)
        if pids_win:
            pid_efetivo = next(iter(sorted(pids_win)))
    _log(f"Interface Web ativa (PID {pid_efetivo}) em http://localhost:5173")
    return pid_efetivo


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
