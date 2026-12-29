"""Os textos do app não podem prometer o que o Cogno, o Oráculo, não faz (auditoria de 29/12/2026)."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent / "jornada"
ARQUIVOS = ("web/app.js", "trabalho.py", "llms.py", "web/como_funciona.md")

# as frases antigas, como o aluno as lia
ANTIGAS = (
    "No chat, o Cogno faz uma pergunta sobre o capítulo.",
    "Mande no chat do Cogno o print do canal",
    "Mande no chat do Cogno o print do vídeo com a curtida.",
    "O Cogno acha o seu comentário pelo código.",
    "É com ele que o Cogno reconhece o seu comentário e as suas indicações.",
    "É com ele que o Cogno confere o comentário e as indicações.",
    "Ele digita o seu código no cadastro. Conta quando ele entregar o primeiro trabalho.",
    "Cada missão diz como é conferida.",
    "Confere certificados e missões",
    "as missões das redes pelo seu # de herói",
    "'Receber de novo o código de um nível já liberado'",
    "'Conferir um certificado',",
    "Cumprir uma missão das redes",
    "Não guarda as suas entregas",
    "Insígnia, pontos de resiliência ou borda",
    "As missões do Pergaminho começam em janeiro.",
    "confira com o Cogno",
    "depois que você entrega a chave.",
    "O código do próximo nível chega no seu privado.",
    "Peça ao Cogno o seu código de Herói",
    "peça o código de novo ao Cogno",
    "cole o código no chat do Cogno",
    "só para os 10 primeiros",
    "Refaça o cadastro em Entrar na Liga",
    "refaça o cadastro em Entrar na Liga",
    "fale com o professor",
)


def _textos():
    for nome in ARQUIVOS:
        texto = (RAIZ / nome).read_text(encoding="utf-8")
        # junta as frases que o código parte em pedaços ("..." "..." em linhas seguidas)
        yield nome, re.sub(r'"\s*\n\s*"', "", texto)


class OQueSePedeAoCogno(unittest.TestCase):
    def test_nenhuma_frase_antiga(self):
        achadas = [(nome, frase) for nome, texto in _textos() for frase in ANTIGAS if frase in texto]
        self.assertEqual(achadas, [])

    def test_ninguem_pede_print_ao_cogno(self):
        achadas = [(nome, linha.strip()) for nome, texto in _textos() for linha in texto.splitlines()
                   if "Cogno" in linha and re.search(r"\bprint\b", linha)]
        self.assertEqual(achadas, [])

    def test_o_canal_antigo_saiu(self):
        for nome, texto in _textos():
            self.assertNotRegex(texto, r"youtube\.com/@aquinovale", nome)


if __name__ == "__main__":
    unittest.main()
