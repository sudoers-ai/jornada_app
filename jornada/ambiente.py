"""O que a maquina do aluno tem (e o que falta) para rodar as disciplinas."""
from __future__ import annotations

import platform
import re
import shutil
import subprocess
import time
from typing import Any, Dict, List, Optional

_cache: Optional[Dict[str, Any]] = None
_cache_em = 0.0


def _rodar(argv: List[str], limite: float = 6.0) -> Optional[str]:
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=limite)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    saida = (r.stdout or r.stderr).strip()
    return saida.splitlines()[0] if saida else ""


def eh_wsl() -> bool:
    try:
        with open("/proc/version", encoding="utf-8") as f:
            return "microsoft" in f.read().lower()
    except OSError:
        return False


def memoria_livre_gb() -> Optional[float]:
    try:
        with open("/proc/meminfo", encoding="utf-8") as f:
            for linha in f:
                if linha.startswith("MemAvailable:"):
                    return round(int(linha.split()[1]) / 1024 / 1024, 1)
    except (OSError, ValueError, IndexError):
        pass
    if platform.system() == "Darwin":
        return _memoria_livre_mac()
    return None


def _memoria_livre_mac() -> Optional[float]:
    try:
        saida = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    pagina = re.search(r"page size of (\d+) bytes", saida)
    paginas = [int(n) for n in re.findall(r"Pages (?:free|inactive|speculative|purgeable):\s+(\d+)", saida)]
    if not pagina or not paginas:
        return None
    return round(sum(paginas) * int(pagina.group(1)) / 1024 ** 3, 1)


def verificar(forcar: bool = False) -> Dict[str, Any]:
    """Lista de checagens, cada uma com ok/detalhe/como resolver. Guarda por 20 s."""
    global _cache, _cache_em
    if _cache is not None and not forcar and time.time() - _cache_em < 20:
        return _cache
    sistema = "wsl" if eh_wsl() else {"Darwin": "mac", "Linux": "linux"}.get(platform.system(), "outro")
    itens: List[Dict[str, Any]] = []

    def item(id_: str, nome: str, detalhe: Optional[str], como: str, necessario: bool = True) -> None:
        itens.append({"id": id_, "nome": nome, "ok": detalhe is not None, "detalhe": detalhe or "",
                      "como": "" if detalhe is not None else como, "necessario": necessario})

    item("git", "git", _rodar(["git", "--version"]) if shutil.which("git") else None,
         "sudo apt install git" if sistema != "mac" else "xcode-select --install")
    item("make", "make", _rodar(["make", "--version"]) if shutil.which("make") else None,
         "sudo apt update && sudo apt install make" if sistema != "mac" else "xcode-select --install")
    tem_docker = bool(shutil.which("docker"))
    item("docker", "Docker", _rodar(["docker", "--version"]) if tem_docker else None,
         "Instale o Docker Desktop e, no Windows, ligue a integracao com o WSL (Settings > Resources > WSL integration)."
         if sistema in ("wsl", "mac") else "Instale o Docker Engine: https://docs.docker.com/engine/install/")
    item("compose", "Docker Compose v2", _rodar(["docker", "compose", "version"]) if tem_docker else None,
         "O comando e `docker compose` (com espaco). Ele vem com o Docker Desktop; no Linux, instale o plugin docker-compose-plugin.")
    no_ar = _rodar(["docker", "info", "--format", "{{.ServerVersion}}"], limite=8) if tem_docker else None
    item("daemon", "Docker ligado", ("servidor " + no_ar) if no_ar else None,
         "Abra o Docker Desktop e espere ele terminar de iniciar." if sistema in ("wsl", "mac")
         else "sudo systemctl start docker (e confira se o seu usuario esta no grupo docker)")
    resultado = {"sistema": sistema, "itens": itens, "memoria_livre_gb": memoria_livre_gb(),
                 "ok": all(i["ok"] for i in itens if i["necessario"])}
    _cache, _cache_em = resultado, time.time()
    return resultado
