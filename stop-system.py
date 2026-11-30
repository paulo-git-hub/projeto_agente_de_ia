#!/usr/bin/env python3
"""Encerra os servidores locais (Vite :5173 e FastAPI :8001) e os containers Docker (api-saas).

Compatível com PowerShell (Windows) e Bash (Git Bash, WSL, Linux e macOS),
utilizando apenas a biblioteca padrão do Python 3.
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT_DIR = Path(__file__).resolve().parent
API_SAAS_DIR = ROOT_DIR / "api-saas"
RUNTIME_DIR = ROOT_DIR / ".runtime"
PIDS_FILE = RUNTIME_DIR / "pids.json"

LOCAL_APP_PORTS: tuple[int, ...] = (5173, 8001)


def _log(msg: str) -> None:
    print(f"[stop-system] {msg}", flush=True)


def _erro(msg: str) -> None:
    print(f"[stop-system] ERRO: {msg}", file=sys.stderr, flush=True)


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


def _porta_aberta(porta: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.4)
        if sock.connect_ex((host, porta)) == 0:
            return True
    if _is_wsl():
        return bool(_pids_por_porta_windows((porta,)))
    return False


def _encerrar_pid(pid: int) -> bool:
    if pid <= 0 or pid == os.getpid():
        return False

    if os.name == "nt":
        res = subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return res.returncode == 0

    encerrado_win = False
    if _is_wsl():
        taskkill_exe = _bin_windows_no_wsl("taskkill.exe")
        taskkill_prefix: list[str] | None = (
            [taskkill_exe] if taskkill_exe else None
        )
        if taskkill_prefix is None:
            cmd_exe = _bin_windows_no_wsl("cmd.exe")
            if cmd_exe:
                taskkill_prefix = [cmd_exe, "/c", "taskkill"]
        if taskkill_prefix:
            res = subprocess.run(
                taskkill_prefix + ["/PID", str(pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            encerrado_win = res.returncode == 0

    try:
        os.killpg(pid, signal.SIGTERM)
    except OSError:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            return encerrado_win

    deadline = time.monotonic() + 4.0
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except OSError:
            return True
        time.sleep(0.2)

    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    return True


def _pids_por_porta_windows(portas: tuple[int, ...]) -> set[int]:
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
    if res.returncode != 0:
        return pids

    padrao_portas = re.compile(rf":(?:{'|'.join(str(p) for p in portas)})$")
    for linha in res.stdout.splitlines():
        partes = linha.split()
        if len(partes) < 5 or partes[0].upper() != "TCP":
            continue
        endereco_local = partes[1]
        estado = partes[3].upper()
        if estado not in {"LISTENING", "ESCUTANDO", "LISTEN"}:
            continue
        if padrao_portas.search(endereco_local):
            try:
                pid = int(partes[4])
                if pid > 0:
                    pids.add(pid)
            except ValueError:
                continue
    return pids


def _pids_por_porta_posix(portas: tuple[int, ...]) -> set[int]:
    pids: set[int] = set()
    lsof_bin = shutil.which("lsof")
    if lsof_bin:
        for porta in portas:
            res = subprocess.run(
                [lsof_bin, "-ti", f"tcp:{porta}", "-sTCP:LISTEN"],
                capture_output=True,
                text=True,
                check=False,
            )
            for linha in res.stdout.splitlines():
                linha = linha.strip()
                if linha.isdigit():
                    pids.add(int(linha))
        return pids

    fuser_bin = shutil.which("fuser")
    if fuser_bin:
        for porta in portas:
            res = subprocess.run(
                [fuser_bin, f"{porta}/tcp"],
                capture_output=True,
                text=True,
                check=False,
            )
            for token in (res.stdout + " " + res.stderr).split():
                if token.isdigit():
                    pids.add(int(token))
    return pids


def _encerrar_servidores_locais() -> None:
    pids_registrados: list[tuple[str, int]] = []
    if PIDS_FILE.exists():
        try:
            dados = json.loads(PIDS_FILE.read_text(encoding="utf-8"))
            if isinstance(dados, dict):
                for chave, label in (
                    ("saas_web_pid", "Interface Web (:5173)"),
                    ("saas_agent_pid", "API do Agente (:8001)"),
                ):
                    val = dados.get(chave)
                    if isinstance(val, int) and val > 0:
                        pids_registrados.append((label, val))
        except (OSError, json.JSONDecodeError):
            pass

    for label, pid in pids_registrados:
        if _encerrar_pid(pid):
            _log(f"Encerrado processo registrado de {label} (PID {pid}).")

    # Garante limpeza também de servidores iniciados manualmente nas portas 5173 e 8001.
    if os.name == "nt":
        pids_portas = _pids_por_porta_windows(LOCAL_APP_PORTS)
    elif _is_wsl():
        pids_portas = _pids_por_porta_posix(LOCAL_APP_PORTS) | _pids_por_porta_windows(
            LOCAL_APP_PORTS
        )
    else:
        pids_portas = _pids_por_porta_posix(LOCAL_APP_PORTS)
    for pid in sorted(pids_portas):
        if _encerrar_pid(pid):
            _log(f"Encerrado processo escutando em porta local (PID {pid}).")

    if PIDS_FILE.exists():
        try:
            PIDS_FILE.unlink()
        except OSError:
            pass


def _derrubar_docker(remover_volumes: bool) -> None:
    docker_bin = shutil.which("docker")
    if not docker_bin:
        raise RuntimeError("Executável 'docker' não encontrado no PATH.")

    cmd = [docker_bin, "compose", "down"]
    if remover_volumes:
        cmd.append("-v")

    _log(
        f"Encerrando containers Docker do api-saas ({' '.join(cmd[1:])})..."
    )
    res = subprocess.run(cmd, cwd=str(API_SAAS_DIR), check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Falha ao executar 'docker compose down' (código {res.returncode}).")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Encerra a Interface Web (:5173), API do Agente (:8001) e containers Docker (api-saas)."
    )
    parser.add_argument(
        "-v",
        "--volumes",
        action="store_true",
        help="Remove também os volumes do PostgreSQL (docker compose down -v).",
    )
    parser.add_argument(
        "--keep-docker",
        action="store_true",
        help="Encerra apenas os servidores locais (:5173 e :8001), mantendo os containers Docker ativos.",
    )
    args = parser.parse_args()

    try:
        _encerrar_servidores_locais()
        if not args.keep_docker:
            _derrubar_docker(remover_volumes=args.volumes)
    except Exception as exc:
        _erro(str(exc))
        return 1

    time.sleep(0.5)
    portas_verificar = list(LOCAL_APP_PORTS) + ([] if args.keep_docker else [8002])
    ainda_abertas = [p for p in portas_verificar if _porta_aberta(p)]

    if ainda_abertas:
        _erro(f"Atenção: as portas {ainda_abertas} ainda respondem localmente.")
        return 1

    print(
        "\n============================================================\n"
        " Sistema CS B2B encerrado com sucesso!\n"
        " - Porta 5173 (saas-web)  : fechada\n"
        " - Porta 8001 (saas-agent): fechada\n"
        f" - Containers Docker      : {'mantidos (--keep-docker)' if args.keep_docker else 'encerrados'}\n"
        "============================================================",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
