"""O install.ps1 e a lista de distribuicoes do WSL: o que da para conferir sem um Windows."""
import re
import unittest
from pathlib import Path

PS1 = (Path(__file__).resolve().parent.parent / "install.ps1").read_text(encoding="utf-8")

# o que o wsl.exe responde, no lugar da lista, sem o WSL ou sem nenhuma distribuicao
AJUDA = [
    "Windows Subsystem for Linux is not installed. You can install by running 'wsl.exe --install'.",
    "For more information please visit https://aka.ms/wslinstall",
    "O Subsistema do Windows para Linux não tem distribuições instaladas.",
    "Use 'wsl.exe --list --online' para listar as distribuições disponíveis",
    "Usage: wsl.exe [Argument] [Options...] [CommandLine]",
    "Options:",
    "    --install <Options>",
    "    --shutdown",
]


def distros(linhas):
    """O filtro de $distros do install.ps1, aplicado as linhas como ele as recebe."""
    bloco = re.search(r"^\$distros = @\(.*?Where-Object \{(.*?)\}\)\s*$", PS1, re.M | re.S).group(1)
    padrao = re.search(r"\$_ -match '([^']+)'", bloco)
    limpas = (linha.replace("\0", "").strip() for linha in linhas)
    return [t for t in limpas
            if t and not t.startswith("docker-desktop") and (not padrao or re.search(padrao.group(1), t))]


def em_utf16(linhas):
    """A saida em UTF-16 lida byte a byte, como o PowerShell a recebe de um wsl.exe que ignora WSL_UTF8."""
    bruto = "\r\n".join(linhas).encode("utf-16-le")
    return bruto.decode("latin-1").split("\n")


class ListaDeDistribuicoes(unittest.TestCase):
    def test_texto_de_ajuda_nao_vira_distribuicao(self):
        self.assertEqual(distros(AJUDA), [])
        self.assertEqual(distros(em_utf16(AJUDA)), [])

    def test_as_distribuicoes_continuam_na_lista(self):
        nomes = ["Ubuntu", "Ubuntu-24.04", "Debian", "kali-linux", "openSUSE-Leap-15.6", "OracleLinux_9_1"]
        saida = nomes + ["docker-desktop", "docker-desktop-data", ""]
        self.assertEqual(distros(saida), nomes)
        self.assertEqual(distros(em_utf16(saida)), nomes)

    def test_saida_com_erro_conta_como_nenhuma_distribuicao(self):
        self.assertIn("if ($LASTEXITCODE -ne 0) { $lista = @() }", PS1)


if __name__ == "__main__":
    unittest.main()
