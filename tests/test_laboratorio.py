"""Laboratório assistido: o CERT- da máquina (versão 3), a ficha do exercício nº 1 (versão 4) e o selo DUPLA-.

Os e-mails são inventados. Cada código do app é refeito e relido pelo Cogno de teste, que não usa o código do app.
"""
import contextlib
import datetime as dt
import io
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cogno_teste  # noqa: E402
import disciplina_teste  # noqa: E402
from jornada import caminhos, cli, disciplinas, trabalho  # noqa: E402
from test_trabalho import DIA, Ambiente  # noqa: E402

ALUNO = "aluno.teste@jornada.invalid"
MAQUINA = "maquina.teste@jornada.invalid"
OUTRO = "outro.aluno@jornada.invalid"
QUANDO = "2027-05-03"
GRATUITOS = ("jornada_primeiros_passos", "jornada_sql_do_zero", "jornada_python_do_zero", "jornada_linux_do_zero")
PP = GRATUITOS[0]


def trocas(codigo):
    """O código com cada letra do corpo trocada, uma de cada vez."""
    inicio = codigo.index("-") + 1
    for i in range(inicio, len(codigo)):
        if codigo[i] != "-":
            yield codigo[:i] + ("A" if codigo[i] != "A" else "B") + codigo[i + 1:]


class MaquinaEFicha(unittest.TestCase):
    def test_ida_e_volta(self):
        for tipo, fazer, cogno in (("maquina", trabalho.token_maquina, cogno_teste.certificado_maquina),
                                   ("ficha", trabalho.token_ficha, cogno_teste.certificado_ficha)):
            for d in GRATUITOS:
                with self.subTest((tipo, d)):
                    tok = fazer(ALUNO, d, QUANDO)
                    self.assertEqual(tok, cogno(ALUNO, d, QUANDO))
                    self.assertRegex(tok, r"^CERT-[0-9A-Z]{6}-[0-9A-Z]{4}-[0-9A-Z]{4}-[0-9A-Z]{3}$")
                    heroi = trabalho.codigo_heroi(ALUNO)
                    lido = {"tipo": tipo, "heroi": heroi, "disciplina": trabalho.codigo_disciplina(d), "dia": QUANDO}
                    self.assertEqual(trabalho.ler_certificado(tok), lido)
                    self.assertEqual(trabalho.ler_certificado(" " + tok.lower().replace("-", " ")), lido)
                    self.assertEqual(cogno_teste.ler_certificado(tok, GRATUITOS),
                                     {"tipo": tipo, "heroi": heroi, "disciplina": d, "dia": QUANDO})

    def test_cada_versao_e_um_codigo_diferente(self):
        toks = {trabalho.token_certificado(ALUNO, PP, QUANDO), trabalho.token_maquina(ALUNO, PP, QUANDO),
                trabalho.token_ficha(ALUNO, PP, QUANDO)}
        self.assertEqual(len(toks), 3)

    def test_uma_letra_trocada_nao_confere(self):
        for tok in (trabalho.token_maquina(MAQUINA, PP, QUANDO), trabalho.token_ficha(ALUNO, PP, QUANDO)):
            for trocado in trocas(tok):
                with self.subTest(trocado):
                    with self.assertRaises(trabalho.Recusa):
                        trabalho.ler_certificado(trocado)
                    with self.assertRaises(ValueError):
                        cogno_teste.ler_certificado(trocado)

    def test_versoes_5_a_7_sao_de_um_app_mais_novo(self):
        for v in (5, 6, 7):
            tok = trabalho._token_cert(ALUNO, v, trabalho.codigo_disciplina(PP), QUANDO)
            with self.subTest(v):
                with self.assertRaises(trabalho.Recusa) as e:
                    trabalho.ler_certificado(tok)
                self.assertEqual(e.exception.mensagem,
                                 "Este token é de uma versão mais nova do app. Atualize a Jornada (jornada atualizar).")
                with self.assertRaises(ValueError):
                    cogno_teste.ler_certificado(tok)


class Dupla(unittest.TestCase):
    def setUp(self):
        self.maquina = trabalho.token_maquina(MAQUINA, PP, QUANDO)
        self.alunos = {"titulo": trabalho.token_aluno(ALUNO, 0, 0, QUANDO),
                       "ficha": trabalho.token_ficha(ALUNO, PP, QUANDO),
                       "disciplina": trabalho.token_certificado(ALUNO, PP, QUANDO)}

    def test_ida_e_volta(self):
        for tipo, aluno in self.alunos.items():
            with self.subTest(tipo):
                lido = {"aluno": trabalho.codigo_heroi(ALUNO), "maquina": trabalho.codigo_heroi(MAQUINA),
                        "disciplina": trabalho.codigo_disciplina(PP), "tipo_aluno": tipo, "dia": QUANDO}
                selo = trabalho.token_dupla(aluno, self.maquina)
                self.assertRegex(selo, r"^DUPLA-[0-9A-HJKMNP-TV-Z]{24}$")
                self.assertEqual(selo, cogno_teste.selo_dupla(aluno, self.maquina))
                self.assertEqual(trabalho.ler_dupla(selo), lido)
                corpo = selo[6:].lower().replace("0", "o").replace("1", "l")
                self.assertEqual(trabalho.ler_dupla(" dupla - " + corpo), lido)
                self.assertEqual(cogno_teste.ler_dupla(selo, GRATUITOS), dict(lido, disciplina=PP))

    def test_cada_certificado_do_aluno_da_um_selo_diferente(self):
        selos = {trabalho.token_dupla(aluno, self.maquina) for aluno in self.alunos.values()}
        self.assertEqual(len(selos), len(self.alunos))

    def test_uma_letra_trocada_nao_confere(self):
        for trocado in trocas(trabalho.token_dupla(self.alunos["ficha"], self.maquina)):
            with self.subTest(trocado):
                with self.assertRaises(trabalho.Recusa):
                    trabalho.ler_dupla(trocado)
                with self.assertRaises(ValueError):
                    cogno_teste.ler_dupla(trocado)

    def recusa(self, aluno, maquina, pedaco):
        with self.assertRaises(trabalho.Recusa) as e:
            trabalho.token_dupla(aluno, maquina)
        self.assertIn(pedaco, e.exception.mensagem)

    def test_so_sai_de_um_par_coerente(self):
        v2 = self.alunos["titulo"]
        self.recusa(v2, trabalho.token_maquina(ALUNO, PP, QUANDO), "mesmo herói")
        self.recusa(v2, trabalho.token_maquina(MAQUINA, PP, "2027-05-04"), "dias diferentes")
        outra = trabalho.token_maquina(MAQUINA, GRATUITOS[1], QUANDO)
        self.recusa(self.alunos["ficha"], outra, "disciplinas diferentes")
        self.recusa(self.alunos["disciplina"], outra, "disciplinas diferentes")
        self.recusa(trabalho.token_certificado(ALUNO, trabalho.MESTRE_ID, QUANDO), self.maquina, "disciplinas diferentes")
        self.recusa(v2, self.alunos["ficha"], "não é um certificado de máquina")
        self.recusa(self.maquina, v2, "não é um certificado de máquina")
        self.recusa(self.maquina, trabalho.token_maquina(OUTRO, PP, QUANDO), "começa pelo do aluno")
        self.recusa("CERT-nada", self.maquina, "Isso não parece um token de certificado")
        self.recusa(trocas(v2).__next__(), self.maquina, "não confere")

    def test_selo_de_um_app_mais_novo(self):
        campos = [1, trabalho._de_b32(trabalho.codigo_heroi(ALUNO)[5:], 30),
                  trabalho._de_b32(trabalho.codigo_heroi(MAQUINA)[5:], 30), trabalho.codigo_disciplina(PP), 2, 500]
        tamanhos = (4, 30, 30, 20, 3, 14)   # o 5º campo é a versão do certificado do aluno: 1, 2 ou 4
        for i, valor in ((0, 2), (4, 0), (4, 3), (4, 5), (4, 6), (4, 7)):
            trocados = list(campos)
            trocados[i] = valor
            selo = cogno_teste._codigo("DUPLA", list(zip(trocados, tamanhos)))
            with self.subTest((i, valor)):
                with self.assertRaises(trabalho.Recusa) as e:
                    trabalho.ler_dupla(selo)
                self.assertIn("versão mais nova", e.exception.mensagem)
                with self.assertRaises(ValueError):
                    cogno_teste.ler_dupla(selo)

    def test_nao_e_selo(self):
        for texto in ("", "DUPLA-123", self.maquina, "DUPLA-" + "U" * 24):
            with self.subTest(texto):
                with self.assertRaises(trabalho.Recusa) as e:
                    trabalho.ler_dupla(texto)
                self.assertIn("não parece um selo de dupla", e.exception.mensagem)


class FichaDoExercicio(Ambiente):
    def setUp(self):
        super().setUp()
        self.pp = disciplinas.buscar(self.cat, PP)   # um curso do piloto, que é quem dá ficha na sala

    def resumo(self):
        return trabalho.resumo(self.cat, lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada", DIA)

    def conferir(self, e, certo=True, d=None):
        trabalho.registrar_conferencia(d or self.pp, self.raiz, e=e, certo=certo, agora=DIA)

    def test_a_ficha_sai_quando_a_etapa_1_fica_certa(self):
        self.assertEqual(self.resumo()["fichas"], [])
        trabalho.cadastrar("Aluno de Teste", ALUNO)
        self.conferir("1", certo=False)
        self.conferir("2")
        self.assertEqual(self.resumo()["fichas"], [])
        self.conferir("1")   # sem código de abertura: a etapa certa já vale a ficha
        r = self.resumo()
        dia = DIA.date().isoformat()
        self.assertEqual(r["fichas"], [{"disciplina": PP, "titulo": self.pp["titulo"], "etapa": "1", "dia": dia,
                                        "token": trabalho.token_ficha(ALUNO, PP, dia)}])
        self.assertEqual([c["estado"] for c in r["certificados"]], ["andamento"])   # a ficha não é certificado
        # a disciplina tirada da máquina continua com a ficha
        self.assertEqual(trabalho.resumo(self.cat, lambda i: self.raiz / "nada", DIA)["fichas"], r["fichas"])

    def test_so_os_cursos_do_piloto_dao_ficha(self):
        trabalho.cadastrar("Aluno de Teste", ALUNO)
        fora = (self.d, disciplinas.buscar(self.cat, "jornada_dados"))
        for d in fora:
            self.conferir("1", d=d)
        r = self.resumo()
        self.assertEqual(r["fichas"], [])
        self.assertEqual([c["disciplina"] for c in r["certificados"]], [d["id"] for d in fora])   # a sala como estava
        for i in GRATUITOS:
            self.conferir("1", d=disciplinas.buscar(self.cat, i))
        self.assertEqual([f["disciplina"] for f in self.resumo()["fichas"]], list(GRATUITOS))

    def test_vale_a_primeira_etapa_que_conta(self):
        self.pp["avaliacao"]["etapas"][0]["extra"] = True
        trabalho.cadastrar("Aluno de Teste", ALUNO)
        self.conferir("1")
        self.assertEqual(self.resumo()["fichas"], [])
        self.conferir("2")
        self.assertEqual([f["etapa"] for f in self.resumo()["fichas"]], ["2"])

    def test_o_site_nao_publica_a_ficha(self):
        from jornada import site
        trabalho.cadastrar("Aluno de Teste", ALUNO)
        self.conferir("1")
        self.assertEqual(len(self.resumo()["fichas"]), 1)
        saida = Path(self._tmp.name) / "site"
        site.gerar(saida, Path(os.environ["JORNADA_HOME"]))
        r = json.loads((saida / "dados" / "trabalho.json").read_text(encoding="utf-8"))
        self.assertEqual(r["fichas"], [])
        self.assertNotIn("fichas", site.exportar_mestre())


class LinhaDeComando(Ambiente):
    def rodar(self, *args):
        saida, erro = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erro):
            codigo = cli.main(["certificado"] + list(args))
        return codigo, saida.getvalue().strip(), erro.getvalue().strip()

    def test_a_maquina_emite_o_certificado_e_o_selo(self):
        maquina = trabalho.token_maquina(MAQUINA, disciplina_teste.ID, QUANDO)
        self.assertEqual(self.rodar("maquina", disciplina_teste.ID, "--email", MAQUINA, "--dia", QUANDO), (0, maquina, ""))
        antes = dt.date.today().isoformat()
        codigo, tok, _ = self.rodar("maquina", disciplina_teste.ID, "--email", MAQUINA)
        self.assertEqual(codigo, 0)
        self.assertIn(trabalho.ler_certificado(tok)["dia"], (antes, dt.date.today().isoformat()))
        aluno = trabalho.token_ficha(ALUNO, disciplina_teste.ID, QUANDO)
        self.assertEqual(self.rodar("dupla", aluno, maquina), (0, trabalho.token_dupla(aluno, maquina), ""))

    def test_sem_email_o_certificado_nao_sai_no_nome_do_cadastro(self):
        trabalho.cadastrar("Aluno de Teste", ALUNO)   # na máquina do aluno, o cadastro é o dele
        for extra in ((), ("--email", ""), ("--email", "  ")):
            with self.subTest(extra):
                codigo, saida, erro = self.rodar("maquina", disciplina_teste.ID, "--dia", QUANDO, *extra)
                self.assertEqual((codigo, saida), (1, ""))
                self.assertEqual(erro, "jornada: Falta o e-mail da máquina: use --email. O e-mail do cadastro desta "
                                       "Jornada é o do aluno, e o certificado sairia no nome dele.")

    def test_com_o_email_na_linha_nao_precisa_de_cadastro(self):
        self.assertEqual(self.rodar("maquina", disciplina_teste.ID, "--dia", QUANDO, "--email", " " + MAQUINA.upper()),
                         (0, trabalho.token_maquina(MAQUINA, disciplina_teste.ID, QUANDO), ""))
        self.assertFalse((caminhos.config() / "trabalho.json").exists())

    def test_recusas_vao_para_o_erro_e_saem_com_1(self):
        for args, pedaco in ((("maquina", disciplina_teste.ID), "--email"),
                             (("maquina", "nao_existe", "--email", MAQUINA), "disciplina desconhecida"),
                             (("maquina", disciplina_teste.ID, "--email", "sem-arroba"), "e-mail"),
                             (("maquina", disciplina_teste.ID, "--email", MAQUINA, "--dia", "03/05/2027"), "AAAA-MM-DD"),
                             (("maquina", disciplina_teste.ID, "--email", MAQUINA, "--dia", "2025-12-31"), "2026-01-01"),
                             (("maquina", disciplina_teste.ID, "--email", MAQUINA, "--dia", "2099-01-01"), "2026-01-01"),
                             (("dupla", "CERT-x", "CERT-y"), "não parece um token"),
                             (("ler", "DUPLA-x"), "não parece um selo"),
                             (("ler", "OS-x"), "não parece um token")):
            with self.subTest(args):
                codigo, saida, erro = self.rodar(*args)
                self.assertEqual((codigo, saida), (1, ""))
                self.assertTrue(erro.startswith("jornada: "), erro)
                self.assertIn(pedaco, erro)

    def test_ler_confere_qualquer_codigo_sem_gravar_nada(self):
        d = disciplina_teste.ID
        v2 = trabalho.token_aluno(ALUNO, 0, 0, QUANDO)
        maquina = trabalho.token_maquina(MAQUINA, d, QUANDO)
        for codigo in (v2, maquina, trabalho.token_ficha(ALUNO, d, QUANDO), trabalho.token_certificado(ALUNO, d, QUANDO),
                       trabalho.token_dupla(v2, maquina)):
            with self.subTest(codigo):
                rc, saida, erro = self.rodar("ler", codigo)
                self.assertEqual((rc, erro), (0, ""))
                esperado = trabalho.ler_dupla(codigo) if codigo.startswith("DUPLA") else trabalho.ler_certificado(codigo)
                if "disciplina" in esperado:
                    esperado["disciplina_id"] = d
                self.assertEqual(json.loads(saida), esperado)
        self.assertFalse((caminhos.config() / "trabalho.json").exists())


if __name__ == "__main__":
    unittest.main()
