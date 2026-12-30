"""A tela Meu trabalho: códigos do Cogno, relógio, dicas, moedas e a chave de entrega."""
import datetime as dt
import http.client
import itertools
import json
import os
import re
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cogno_teste  # noqa: E402
import disciplina_teste  # noqa: E402
from jornada import caminhos, disciplinas, servidor, trabalho  # noqa: E402

EMAIL = "ana.souza@email.com"
DIA = dt.datetime(2027, 4, 20, 9, 0, 0)
PRAZO = dt.date(2027, 5, 24)


class Ambiente(unittest.TestCase):
    """Pastas de mentira e a disciplina liga_teste instalada."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        raiz = Path(self._tmp.name).resolve()
        self.cat_arq = disciplina_teste.catalogo(caminhos.CATALOGO, raiz / "catalogo.json")
        for nome, valor in (("JORNADA_HOME", raiz / "casa"), ("JORNADA_CONFIG", raiz / "cfg"), ("JORNADA_CATALOGO", self.cat_arq)):
            antigo = os.environ.get(nome)
            os.environ[nome] = str(valor)
            self.addCleanup(self._restaurar, nome, antigo)
        self.raiz = disciplina_teste.criar(raiz / "casa")
        self.cat = disciplinas.carregar_catalogo()
        self.d = disciplinas.buscar(self.cat, disciplina_teste.ID)
        self.cogno = cogno_teste.Cogno()

    @staticmethod
    def _restaurar(nome, antigo):
        os.environ.pop(nome, None)
        if antigo is not None:
            os.environ[nome] = antigo

    def abrir(self, nivel, prazo=PRAZO, email=EMAIL, disciplina=disciplina_teste.ID, **kw):
        return self.cogno.abertura(email, disciplina, nivel, prazo, abertura=DIA.date(), **kw)

    def painel(self, agora=DIA):
        return trabalho.painel(self.d, self.raiz, agora)

    def item(self, c, agora=DIA):
        return next(x for x in self.painel(agora)["chamados"] if x["id"] == c)


class CodigoDePrimeirosPassos(Ambiente):
    """Em Primeiros passos, pedir por texto não gera o código: a tela manda colar o certificado de aluno."""

    def test_proximo_passo_sem_codigo(self):
        pp = disciplinas.buscar(self.cat, "jornada_primeiros_passos")
        self.assertEqual(trabalho.painel(pp, self.raiz, DIA)["proximo"]["texto"],
                         "Em Primeiros passos na Jornada, cole a mensagem do seu certificado, inteira, no grupo da Liga ou no privado do "
                         "Oráculo. O código de abertura (começa com OS-) chega no seu privado. Se o Cogno responder no grupo com um link, toque nele e envie a mensagem pronta. Junto com o código vem o convite do seu grupo ou o aviso de que você entrou na lista de espera. O convite é só para você: não repasse. "
                         "Ainda não tem o certificado? Faça o cadastro em Entrar na Liga (https://sudoers-ai.github.io/#/entrar).")
        self.assertEqual(self.painel()["proximo"]["texto"], "Este curso ainda não abre nesta fase da Liga. Comece por Primeiros Passos, SQL do zero, Python do zero e Linux do zero, nesta ordem.")

    def test_um_curso_por_vez(self):
        for id_, antes in (("jornada_sql_do_zero", "Primeiros Passos"), ("jornada_python_do_zero", "SQL do zero"),
                           ("jornada_linux_do_zero", "Python do zero")):
            texto = trabalho.painel(disciplinas.buscar(self.cat, id_), self.raiz, DIA)["proximo"]["texto"]
            self.assertIn("Este curso abre com o certificado de conclusão de %s. " % antes, texto)
            self.assertIn("clique em Copiar token", texto)
        self.assertEqual(trabalho.como_abre("jornada_dados"), "Este curso ainda não abre nesta fase da Liga. Comece por Primeiros Passos, SQL do zero, Python do zero e Linux do zero, nesta ordem.")
        self.assertEqual(trabalho._abre_o_proximo("jornada_sql_do_zero"),
                         " Depois de colar o crédito, o seu certificado abre o próximo curso: Python do zero.")
        self.assertEqual((trabalho._abre_o_proximo("jornada_linux_do_zero"), trabalho._abre_o_proximo("jornada_dados")), ("", ""))
        # a tela e o servidor dizem a mesma ordem e a mesma frase, e a ordem é a da trilha Fundamentos
        js = (caminhos.WEB / "app.js").read_text(encoding="utf-8")
        bloco = js[js.index("const CURSO_ANTERIOR = {"):]
        pares = re.findall(r"(jornada_\w+): '([^']*)'", bloco[:bloco.index("};")])
        nomes = [""] + [n for _, n in trabalho.ORDEM_CURSOS]
        self.assertEqual(pares, [(c, nomes[i]) for i, (c, _) in enumerate(trabalho.ORDEM_CURSOS)])
        self.assertIn("const NAO_ABRE = '%s';" % trabalho.NAO_ABRE, js)
        fund = next(t for t in self.cat["trilhas"] if t["id"] == "fundamentos")
        self.assertEqual(fund["disciplinas"][:4], [c for c, _ in trabalho.ORDEM_CURSOS])   # o 5º é o curso de teste
        self.assertNotIn("você pode abrir qualquer curso", js)

    def test_codigo_de_sql_com_problema_manda_colar_o_certificado(self):
        sql = disciplinas.buscar(self.cat, "jornada_sql_do_zero")
        trabalho.cadastrar("Ana Souza", EMAIL)
        cole = "cole de novo o token do certificado de Primeiros Passos no privado do Cogno."
        self.assertIn(cole, self.recusa_de(sql, self.abrir("iniciante", email="bia@email.com", disciplina=sql["id"])))
        usado = self.abrir("iniciante", disciplina=sql["id"])
        trabalho.colar_codigo(sql, usado, self.cat, DIA)
        self.assertIn(cole, self.recusa_de(sql, usado))
        self.assertIn("peça o código de novo no chat", self.recusa_de(sql, self.abrir("junior", email="bia@email.com", disciplina=sql["id"])))

    def test_quem_ja_tem_codigo_nao_le_que_o_curso_nao_abre(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        trabalho.colar_codigo(self.d, self.abrir("junior"), self.cat, DIA)   # só o Júnior, sem o Iniciante
        self.assertEqual(self.painel()["proximo"]["texto"],
                         "Falta colar o código de abertura do Iniciante. Ele começa com OS- e chega no seu privado.")
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        self.assertEqual(self.painel()["proximo"]["acao"], "etapa")

    def test_curso_concluido_e_confirmado_aponta_para_o_certificado(self):
        def nivel(n, estado, a_confirmar=0):
            return {"nivel": n, "estado": estado, "a_confirmar": a_confirmar}
        pp = disciplinas.buscar(self.cat, "jornada_primeiros_passos")
        etapas = [{"id": "1", "titulo": "x", "extra": False, "certo_em": "2026-12-23"}]
        chamados = [{"id": "j1", "nivel": "junior", "resolvido_em": None, "estado": "trancado", "de": None, "titulo": "y"}]
        fechados = [nivel(n, "sem_codigo") for n in ("junior", "pleno", "senior")]
        p = trabalho._proximo(pp, [nivel("iniciante", "feito", 100)] + fechados, etapas, chamados)   # falta o crédito
        self.assertEqual((p["acao"], p["nivel"]), ("entregar", "junior"))
        self.assertIn("Depois de colar o crédito, o seu certificado abre o próximo curso: SQL do zero.", p["texto"])
        p = trabalho._proximo(pp, [nivel("iniciante", "feito")] + fechados, etapas, chamados)
        self.assertEqual(p["acao"], "certificado")
        self.assertIn("Para abrir o próximo, SQL do zero: em Certificados, clique em Copiar token", p["texto"])
        self.assertNotIn("Entregue a chave", p["texto"])
        linux = disciplinas.buscar(self.cat, "jornada_linux_do_zero")   # o último da ordem: segue para o Júnior
        self.assertEqual(trabalho._proximo(linux, [nivel("iniciante", "feito")] + fechados, etapas, chamados)["acao"], "entregar")

    def test_o_aviso_do_proximo_curso_some_quando_ele_abre(self):
        sql = disciplinas.buscar(self.cat, "jornada_sql_do_zero")
        trabalho.cadastrar("Ana Souza", EMAIL)
        self.assertEqual(trabalho._abre_o_proximo("jornada_primeiros_passos", True), " O seu certificado já abre o próximo curso: SQL do zero.")
        trabalho.colar_codigo(sql, self.abrir("iniciante", disciplina=sql["id"]), self.cat, DIA)
        self.assertEqual(trabalho._abre_o_proximo("jornada_primeiros_passos", True), "")


    def recusa_de(self, d, codigo):
        with self.assertRaises(trabalho.Recusa) as r:
            trabalho.colar_codigo(d, codigo, self.cat, DIA)
        return str(r.exception)

    def test_erros_sem_pedir_de_novo(self):
        pp = disciplinas.buscar(self.cat, "jornada_primeiros_passos")
        trabalho.cadastrar("Ana Souza", EMAIL)
        cole = "cole de novo a mensagem do seu certificado, inteira, no privado do Oráculo"
        # outro e-mail: colar o mesmo certificado não resolve; é conferir o e-mail no app e no site
        m = self.recusa_de(pp, self.abrir("iniciante", email="bia@email.com", disciplina=pp["id"]))
        for trecho in (EMAIL, "O Cogno guarda o primeiro certificado", "Entrar na Liga", "«Como funciona»"):
            self.assertIn(trecho, m)
        self.assertNotIn("refaça o cadastro", m)
        self.assertNotIn(cole, m)
        self.assertIn("peça o código de novo no chat", self.recusa_de(self.d, self.abrir("iniciante", email="bia@email.com")))
        for d, esperado, outro in ((pp, cole, "peça"), (self.d, "peça", cole)):
            usado = self.abrir("iniciante", disciplina=d["id"])
            trabalho.colar_codigo(d, usado, self.cat, DIA)
            m = self.recusa_de(d, usado)
            self.assertIn(esperado, m)
            self.assertNotIn(outro, m)
        # o certificado só dá o código do passo a passo: o do Júnior continua como antes
        self.assertIn("peça o código de novo no chat", self.recusa_de(pp, self.abrir("junior", email="bia@email.com", disciplina=pp["id"])))

    def test_certificado_no_campo_do_codigo(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        cert = trabalho.token_aluno(EMAIL, 0, 4, "2026-12-17")
        esperado = ("Esse é o seu certificado de aluno: cole a mensagem do seu certificado, inteira, no grupo da Liga ou no privado do Oráculo. "
                    "Aqui se cola o código que começa com OS-.")
        mensagem = "Sou Ana Souza e entrei na Liga Sudoers como Recruta. Meu certificado de aluno: %s\nPadrinho: nenhum"
        for colado in (cert, cert.lower(), mensagem % cert):
            self.assertEqual(self.recusa_de(self.d, colado), esperado)
        de_curso = self.recusa_de(self.d, trabalho.token_certificado(EMAIL, "jornada_sql_do_zero", "2026-12-17"))
        self.assertEqual(de_curso, "Esse é um certificado, não um código do Cogno. Aqui se cola o código que começa com OS-.")

    def test_outro_email_depois_de_colar_um_codigo(self):
        pp = disciplinas.buscar(self.cat, "jornada_primeiros_passos")
        trabalho.cadastrar("Ana Souza", EMAIL)
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        m = self.recusa_de(pp, self.abrir("iniciante", email="bia@email.com", disciplina=pp["id"]))
        for trecho in (EMAIL, "não dá mais para trocar", "Fale com a equipe no grupo da Liga."):
            self.assertIn(trecho, m)
        for trecho in ("Como funciona", "Se errou no app"):   # o app recusaria a troca
            self.assertNotIn(trecho, m)
        with self.assertRaises(trabalho.Recusa):
            trabalho.cadastrar("Ana Souza", "bia@email.com")

    def test_o_codigo_da_turma_nao_trava_o_email(self):
        pp = disciplinas.buscar(self.cat, "jornada_primeiros_passos")
        trabalho.cadastrar("Ana Souza", "ana.sousa@email.com")   # errou uma letra no app
        trabalho.colar_codigo(pp, self.abrir("iniciante", email=None, disciplina=pp["id"]), self.cat, DIA)
        # o código seguinte é do e-mail certo: a recusa diz como corrigir, e o app deixa
        junior = self.abrir("junior", disciplina=pp["id"])
        self.assertIn("«Como funciona»", self.recusa_de(pp, junior))
        self.assertEqual(trabalho.cadastrar("Ana Souza", EMAIL)["email"], EMAIL)
        self.assertEqual(trabalho.colar_codigo(pp, junior, self.cat, DIA)["nivel"], "junior")
        # depois do primeiro código feito para ela, o e-mail não troca mais
        with self.assertRaises(trabalho.Recusa):
            trabalho.cadastrar("Ana Souza", "bia@email.com")

    def test_o_codigo_da_turma_depois_do_pessoal_nao_destrava(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        trabalho.colar_codigo(self.d, self.abrir("iniciante", email=None), self.cat, DIA)
        with self.assertRaises(trabalho.Recusa):
            trabalho.cadastrar("Ana Souza", "bia@email.com")
        m = self.recusa_de(self.d, self.abrir("junior", email="bia@email.com"))
        self.assertNotIn("Como funciona", m)
        self.assertIn("fale com a equipe no grupo da Liga", m)

    def test_a_insignia_trava_o_email(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        trabalho.colar_codigo(self.d, self.abrir("iniciante", email=None), self.cat, DIA)
        trabalho.colar_codigo(self.d, self.cogno.brasao(EMAIL, "regra", 7), self.cat, DIA)
        with self.assertRaises(trabalho.Recusa):
            trabalho.cadastrar("Ana Souza", "bia@email.com")

    def test_o_credito_trava_o_email(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        trabalho.colar_codigo(self.d, self.abrir("iniciante", email=None), self.cat, DIA)
        trabalho.colar_codigo(self.d, self.cogno.credito(EMAIL, disciplina_teste.ID, "iniciante", "extra", 15), self.cat, DIA)
        with self.assertRaises(trabalho.Recusa):
            trabalho.cadastrar("Ana Souza", "bia@email.com")

    def test_certificado_junto_de_um_codigo(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        cert = trabalho.token_aluno(EMAIL, 0, 4, "2026-12-17")
        for n, forma in enumerate(("Meu certificado: {c} e o código: {o}", "{o}\n{c}", "{c}\n{o}")):
            codigo = self.abrir("iniciante")
            r = trabalho.colar_codigo(self.d, forma.format(c=cert, o=codigo), self.cat, DIA)
            self.assertEqual(r["tipo"], "abertura", n)
        credito = self.cogno.credito(EMAIL, disciplina_teste.ID, "iniciante", "extra", 15)
        self.assertEqual(trabalho.colar_codigo(self.d, "%s %s" % (cert, credito), self.cat, DIA)["tipo"], "credito")
        # um OS- cortado ao lado do certificado: diz que o código está incompleto, e não fala do certificado
        self.assertIn("incompleto", self.recusa_de(self.d, "%s %s" % (cert, self.abrir("iniciante")[:-3])))

    def test_certificado_de_curso_numa_frase_nao_e_o_de_aluno(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        de_curso = trabalho.token_certificado(EMAIL, "jornada_sql_do_zero", "2026-12-17")
        m = self.recusa_de(self.d, "Olha o meu certificado: %s, o do SQL" % de_curso)
        self.assertEqual(m, "Esse é um certificado, não um código do Cogno. Aqui se cola o código que começa com OS-.")

    def test_certificado_na_pagina_da_liga(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        for cert in (trabalho.token_aluno(EMAIL, 0, 4, "2026-12-17"),
                     trabalho.token_certificado(EMAIL, "jornada_sql_do_zero", "2026-12-17")):
            m = self.recusa_de(None, cert)
            self.assertIn("Aqui se cola o crédito, que começa com CREDITO-.", m)
            self.assertNotIn("OS-", m)

    def test_so_curso_com_entrega_conta_na_apresentacao(self):
        js = (caminhos.WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn("E.inicio.disciplinas.filter((d) => d.instalada && comEntrega(d))", js)
        self.assertIn("!lista.some((d) => d.instalada && comEntrega(d))", js)

    def test_a_chave_de_entrega_vai_para_o_grupo_ou_para_o_privado(self):
        js = (caminhos.WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn("copiarParaColar(caixa.value, 'Chave copiada. Cole no grupo da Liga (lá a pergunta do Cogno vale o dobro) ou no privado do Cogno.')", js)
        self.assertIn("h('li', null, 'Cole no ', grupoLiga(), ': lá a pergunta do Cogno vale o dobro. Se preferir, cole no privado do Cogno.')", js)
        self.assertNotIn("e não no privado", js)
        como = (caminhos.WEB / "como_funciona.md").read_text(encoding="utf-8")
        self.assertIn("no grupo da Liga, 10, 20, 35 ou 60 (Iniciante, Júnior, Pleno e Sênior); no privado do Cogno, 5, 10, 18 ou 30.", como)
        self.assertIn("A chave de entrega pode ir no grupo da Liga (o de entrada ou a sua sala) ou no privado do Cogno. "
                      "O trabalho vale o mesmo nos dois. Prefira o grupo: lá a pergunta do Cogno vale mais.", como)

    def test_entregar_a_chave_cita_o_grupo_e_o_privado(self):
        js = (caminhos.WEB / "app.js").read_text(encoding="utf-8")
        py = Path(trabalho.__file__).read_text(encoding="utf-8")
        for velho in ("chave ao Cogno", "chave no chat do Cogno", "entrega no chat do Cogno", "grupo do Cogno"):
            self.assertNotIn(velho, js)
            self.assertNotIn(velho, py)
        self.assertIn("gera a chave que você entrega no ', grupoLiga(), ' ou no privado do Cogno.'", js)
        self.assertIn("entregue a chave no ', grupoLiga(), ' ou no privado do Cogno. O código de abertura do ' + nv.nome + ' chega no seu privado.'", js)
        # toda frase que manda entregar no grupo tambem diz que da para entregar no privado
        for texto in (js, py):
            for frase in re.findall(r"[Ee]ntregue a chave no grupo da Liga[^'\"]*", texto):
                self.assertIn("ou no privado do Cogno", frase)

    def test_para_entrar_se_cola_a_mensagem_inteira_do_certificado(self):
        textos = [(caminhos.WEB / n).read_text(encoding="utf-8") for n in ("app.js", "como_funciona.md")]
        textos.append(Path(trabalho.__file__).read_text(encoding="utf-8"))
        for texto in textos:
            for velho in ("o seu certificado de aluno no ", "o certificado novo no grupo", "envie o certificado"):
                self.assertNotIn(velho, texto)
            self.assertIn("a mensagem do seu certificado, inteira,", texto)

    def test_responder_a_pergunta_do_cogno_antes_do_credito(self):
        js = (caminhos.WEB / "app.js").read_text(encoding="utf-8")
        passo = ("h('li', null, 'O Cogno pode fazer uma pergunta. Se fizer, segure a mensagem dele, toque em ', "
                 "h('b', null, 'Responder'), ' e mande só a letra.'),")
        self.assertNotIn("O Cogno faz uma pergunta. Para responder", js)
        self.assertIn("['❓', 'Pode fazer uma pergunta',", js)
        self.assertIn(passo, js)
        self.assertLess(js.index("Se preferir, cole no privado do Cogno.')"), js.index(passo))
        self.assertLess(js.index(passo), js.index("O Cogno confere e responde com um crédito (CREDITO-)."))
        self.assertIn("Vem um crédito extra, que soma. Para responder, segure a mensagem dele, toque em Responder e mande só a letra.", js)

    def test_o_aviso_do_que_nao_entrou_fica_na_tela(self):
        js = (caminhos.WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn("if (!fica) setTimeout(() => el.remove(), erro ? 9000 : 4500);", js)
        self.assertEqual(js.count("fecharAvisosQueFicam();"), 2)                 # o campo de código e o de insígnia
        self.assertEqual(js.count("recado(r.mensagem, false, r.fica);"), 2)      # a disciplina e a página da Liga
        self.assertIn("recado(x.mensagem, false, x.fica);", js)

    def test_a_linha_de_situacao_aponta_para_entrar_na_liga(self):
        js = (caminhos.WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn("no campo Código do Cogno. ', ...semCertificado()]", js)

    def test_textos_do_codigo_de_primeiros_passos(self):
        raiz = Path(__file__).resolve().parent.parent
        como = (caminhos.WEB / "como_funciona.md").read_text(encoding="utf-8")
        self.assertNotIn("](", como)   # a página #/como não interpreta link em Markdown
        self.assertIn("no grupo da Liga ou no privado do Oráculo. O código de abertura (começa com OS-) chega no seu privado. Se o Cogno responder no grupo com um link, toque nele e envie a mensagem pronta. Junto com o código vem o convite do seu grupo ou o aviso de que você entrou na lista de espera. O convite é só para você: não repasse.", como)
        self.assertIn("Faça o cadastro em Entrar na Liga (https://sudoers-ai.github.io/#/entrar).", como)
        self.assertIn("os códigos de abertura chegam no seu privado", trabalho.MSG_CORTADO)
        self.assertIn("Os códigos de abertura chegam no seu privado",
                      (caminhos.WEB / "app.js").read_text(encoding="utf-8"))
        self.assertIn("abertura chegam sempre no privado do aluno", (raiz / "README.md").read_text(encoding="utf-8"))

    def test_tem_codigo_e_o_exemplo_do_oraculo(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        self.assertFalse(trabalho.tem_codigo())
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        self.assertTrue(trabalho.tem_codigo())
        js = (caminhos.WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn("Quero o código do Júnior de Primeiros Passos", js)
        self.assertNotIn("abertura do Júnior de jornada_primeiros_passos", js)


class CodigoDentroDaMensagem(Ambiente):
    """No WhatsApp, copiar leva a mensagem inteira do Cogno: o campo acha o código dentro dela."""

    SALA = "\nSala: Primeiros passos\nhttps://chat.whatsapp.com/ExemploDeSala123"

    def setUp(self):
        super().setUp()
        trabalho.cadastrar("Ana Souza", EMAIL)

    def colar(self, texto, d=None):
        return trabalho.colar_codigo(d or self.d, texto, self.cat, DIA)

    def recusa(self, texto, d=None):
        with self.assertRaises(trabalho.Recusa) as r:
            self.colar(texto, d)
        return r.exception.mensagem

    def estado(self):
        return trabalho._ler()["disciplinas"].get(disciplina_teste.ID, {})

    def boas_vindas(self, codigo):
        return ("Boas-vindas à Liga! Você já está dentro. Seu código de Primeiros Passos é %s (prazo: 21/01/2027)."
                % codigo)

    def test_a_mensagem_de_boas_vindas_inteira(self):
        for resto in ("", self.SALA):
            r = self.colar(self.boas_vindas(self.abrir("iniciante")) + resto)
            self.assertEqual((r["tipo"], r["nivel"]), ("abertura", "iniciante"))

    def test_os_formatos_do_whatsapp(self):
        meio = lambda c: c[:14] + "\n" + c[14:]  # noqa: E731
        marca, vazio = chr(0x200E), chr(0x200B)    # os caracteres invisíveis que vêm junto no copiar
        formas = ("{c}.", "{c}, pronto!", "Código: {c};", "({c})", "[{c}]", "«{c}»", '"{c}"', "*{c}*", "_{c}_", "~{c}~",
                  "```{c}```", "Seu código é{c}", "{c}Entre na sala", "Seu código é:\n{c}\n(prazo", "👉{c}👈",
                  marca + "{c}" + vazio)
        for forma in formas:
            r = self.colar(forma.format(c=self.abrir("iniciante")))
            self.assertEqual(r["tipo"], "abertura", forma)
        for muda in (meio, str.lower, lambda c: c.replace("-", " - "), lambda c: c.replace("-", chr(0x2013)),
                     lambda c: c[:9] + " " + c[9:20] + "\r\n" + c[20:]):
            c = self.abrir("iniciante")
            self.assertEqual(self.colar(self.boas_vindas(muda(c)))["tipo"], "abertura", muda(c))

    def test_credito_e_brasao_dentro_da_mensagem(self):
        credito = self.cogno.credito(EMAIL, disciplina_teste.ID, "iniciante", "extra", 15)
        r = self.colar("Muito bem! Seu crédito: *%s*. Cole cada código no aplicativo." % credito)
        self.assertEqual(r["tipo"], "credito")
        insignia = self.cogno.brasao(EMAIL, "regra", 11, frase="Comentário certeiro, Guardiã!")
        r = self.colar("Os passos foram conferidos (ótimo).\nInsígnia: %s\nAté a próxima." % insignia)
        self.assertEqual((r["tipo"], r["brasao"]), ("brasao", "regra"))
        self.assertNotIn("não veio inteira", r["mensagem"])
        # o campo de insígnia também aceita a mensagem inteira, e a frase certa vale mesmo com outras « » antes
        outra = self.cogno.brasao(EMAIL, "regra", 13, frase="Mensagem original")
        r = trabalho.colar_brasao("O BRASAO- abaixo é seu: «Cole no aplicativo» (%s)." % outra, DIA)
        self.assertEqual((r["brasao"], "não veio inteira" in r["mensagem"]), ("regra", False))

    def test_o_mesmo_codigo_repetido_e_um_so(self):
        c = self.abrir("iniciante")
        self.assertEqual(self.colar("%s\nRepetindo: %s" % (c, c))["tipo"], "abertura")

    def test_codigos_diferentes_um_de_cada_vez(self):
        a, b = self.abrir("iniciante"), self.abrir("junior")
        credito = self.cogno.credito(EMAIL, disciplina_teste.ID, "iniciante", "extra", 15)
        insignia = self.cogno.brasao(EMAIL, "regra", 11)
        for texto in ("%s e %s" % (a, b), "%s %s" % (a, credito), "%s\n%s" % (a, insignia), "%s %s %s" % (credito, a, insignia)):
            m = self.recusa(texto)
            self.assertIn("códigos diferentes", m)
            self.assertIn("um de cada vez", m)
        self.assertEqual((self.estado().get("codigos", {}), trabalho._ler().get("brasoes", [])), ({}, []))

    def test_codigo_adulterado_nao_passa_pela_busca(self):
        c = self.abrir("iniciante")
        adulterados = [c[:i] + ("A" if c[i] != "A" else "B") + c[i + 1:] for i in range(3, len(c))]   # cada posição
        adulterados += [c[:-1], c[:-4], c[:12] + c[13:], c[:12] + "7" + c[12:]]                       # cortado, faltando, sobrando
        for ruim in adulterados:
            for texto in (ruim, self.boas_vindas(ruim) + self.SALA):
                self.assertIn("incompleto ou tem um caractere trocado", self.recusa(texto), texto)
        self.assertEqual(self.estado().get("codigos", {}), {})

    def test_codigo_bom_com_outro_cortado(self):
        aviso = "Há outro código incompleto nesta mensagem. Copie de novo e cole."
        credito = lambda v=15: self.cogno.credito(EMAIL, disciplina_teste.ID, "iniciante", "extra", v)  # noqa: E731
        for forma in ("{bom}\n{ruim}", "{ruim}\n{bom}", "Seu código é {bom} (prazo) e o crédito {ruim}."):
            bom = self.abrir("iniciante")
            r = self.colar(forma.format(bom=bom, ruim=credito()[:-4]))
            self.assertEqual((r["tipo"], r["mensagem"].endswith(" " + aviso), r.get("fica")), ("abertura", True, True), forma)
        r = self.colar("%s e %s" % (self.abrir("junior")[:-5], credito()))
        self.assertEqual((r["tipo"], r["mensagem"].endswith(" " + aviso)), ("credito", True))
        r = self.colar("Insígnia: %s\nCrédito: %s" % (self.cogno.brasao(EMAIL, "regra", 11), credito()[:-4]))
        self.assertEqual((r["tipo"], r["mensagem"]), ("brasao", "Insígnia YouTube! O Cogno confirmou. " + aviso))
        # sozinho, ou ao lado de palavras com «os -» e números, não há aviso
        for texto in (self.abrir("iniciante"), "Jornada de Dados - turmas de 2027 2028. " + self.abrir("iniciante")):
            self.assertNotIn(aviso, self.colar(texto)["mensagem"], texto)

    def test_certificado_depois_de_uma_palavra_que_acaba_em_os(self):
        cert = trabalho.token_aluno(EMAIL, 0, 4, "2026-12-17")
        for texto in ("Jornada de Dados - %s" % cert, "Meus dados-%s" % cert):
            self.assertIn("Esse é o seu certificado de aluno", self.recusa(texto), texto)
        self.assertIn("Esse é um certificado", self.recusa("Jornada de Dados - %s" % cert[:-5]))
        r = self.colar("Jornada de Dados - %s\nSeu código é%s" % (cert, self.abrir("iniciante")))
        self.assertEqual((r["tipo"], "incompleto" in r["mensagem"]), ("abertura", False))

    def test_texto_sem_codigo_continua_com_a_mensagem_de_sempre(self):
        for texto in ("Boas-vindas à Liga!" + self.SALA, "O código de abertura começa com OS- e o crédito com CREDITO-."):
            self.assertIn("não parece um código", self.recusa(texto))


class VariosCreditosNaMesmaMensagem(Ambiente):
    """O acerto chega com dois CREDITO- (trabalho e pergunta) e o WhatsApp copia a mensagem inteira: entram todos."""

    ENSAIO = "aluno.ensaio@jornada.invalid"
    ABERTURA = "OS-3FZ0N0N3YS805HG60GA0002YESHJMVR"
    TRABALHO = "CREDITO-3FZ0N0N3YS800F7QACZD128"
    PERGUNTA = "CREDITO-3FZ0N0N3YS8402NFHTCETEG"
    ACERTO = ("Certo, Aluno Ensaio! Cole cada código no aplicativo, em Código do Cogno:\n"
              "Trabalho, nível Iniciante, 60 tokens de conhecimento: " + TRABALHO + "\n"
              "Pergunta, 10 tokens de conhecimento: " + PERGUNTA + "\n"
              "Mandei o material para estudar no seu privado.")

    def setUp(self):
        super().setUp()
        trabalho.cadastrar("Aluno Ensaio", self.ENSAIO)
        self.pp = disciplinas.buscar(self.cat, "jornada_primeiros_passos")

    def colar(self, texto, d=None):
        return trabalho.colar_codigo(d or self.d, texto, self.cat, DIA)

    def recusa(self, texto, d=None):
        with self.assertRaises(trabalho.Recusa) as r:
            self.colar(texto, d)
        return r.exception.mensagem

    def saldo(self, d=None):
        return trabalho.painel(d or self.d, self.raiz, DIA)["saldo"]

    def estado(self):
        return trabalho._ler()

    def credito(self, classe="trabalho", valor=60, nivel="iniciante", email=None, disciplina=disciplina_teste.ID):
        return self.cogno.credito(email or self.ENSAIO, disciplina, nivel, classe, valor)

    def test_a_mensagem_real_do_acerto(self):
        for texto in (self.ACERTO, self.ACERTO.replace("\n", ""), self.ACERTO.replace("\n", " ")):
            trabalho._arquivo().unlink()
            trabalho.cadastrar("Aluno Ensaio", self.ENSAIO)
            self.colar(self.ABERTURA, self.pp)
            r = self.colar(texto, self.pp)
            self.assertEqual(r["mensagem"], "Confirmado: trabalho do Iniciante (🪙 60) e pergunta do Iniciante (🪙 10); "
                             "saldo confirmado de Primeiros passos na Jornada: 🪙 70 tokens de conhecimento.")
            self.assertEqual((r["tipo"], r["nivel"], r.get("fica"), self.saldo(self.pp)), ("credito", "iniciante", None, 70))
        self.assertIn("já foi usado", self.recusa(self.ACERTO, self.pp))
        self.assertEqual(self.saldo(self.pp), 70)

    def test_usado_junto_de_um_novo_credita_o_novo(self):
        um, dois = self.credito(), self.credito("pergunta", 10)
        self.colar(um)
        r = self.colar(um + "\n" + dois)
        self.assertEqual(r["mensagem"], "Confirmado: pergunta do Iniciante (🪙 10); saldo confirmado de %s: 🪙 70 tokens de "
                         "conhecimento." % self.d["titulo"])
        self.assertIn("já foi usado", self.recusa(um + "\n" + dois))
        self.assertEqual(self.saldo(), 70)

    def test_o_trabalho_vale_o_maior_e_a_pergunta_soma(self):
        r = self.colar(" ".join([self.credito(valor=60), self.credito(valor=40), self.credito("pergunta", 10),
                                 self.credito("pergunta", 5)]))
        self.assertIn("trabalho do Iniciante (🪙 60)", r["mensagem"])
        self.assertEqual(r["mensagem"].count("trabalho do Iniciante"), 1)
        self.assertEqual(self.saldo(), 75)
        r = self.colar(self.credito(valor=50) + " " + self.credito("pergunta", 5))
        self.assertIn("trabalho do Iniciante (já estava somado)", r["mensagem"])

    def test_o_que_falha_nao_impede_os_bons_e_a_mensagem_diz_qual(self):
        outro = self.credito(email="bia@email.com")
        cortado = self.credito("pergunta", 10)[:-4]
        alheio = self.credito(disciplina="jornada_dados_ml")
        for ruim, motivo in ((outro, "de outro e-mail"), (cortado, "incompleto ou com um caractere trocado"),
                             (alheio, "Machine Learning")):
            trabalho._arquivo().unlink()
            trabalho.cadastrar("Aluno Ensaio", self.ENSAIO)
            r = self.colar(self.credito(valor=60) + "\n" + ruim)
            nome = "2º crédito, " if ruim == cortado else "2º crédito (final %s), " % ruim[-5:]
            self.assertIn(" Não entrou: " + nome, r["mensagem"])
            self.assertIn(motivo, r["mensagem"])
            self.assertEqual((r.get("fica"), self.saldo()), (True, 60))

    def test_nenhum_credito_reconhecivel_some_em_silencio(self):
        inteiro = self.credito("pergunta", 10)[len("CREDITO-"):]
        for ruim in ("CREDITO-" + inteiro[:4], "CREDITO-" + inteiro[:1], "CREDITO - " + inteiro[:12], "*CREDITO*-" + inteiro[:12],
                     "*CREDITO* - " + inteiro[:3]):
            trabalho._arquivo().unlink()
            trabalho.cadastrar("Aluno Ensaio", self.ENSAIO)
            r = self.colar(self.credito(valor=60) + "\nPergunta: " + ruim)
            self.assertIn(" Não entrou: 2º crédito, incompleto ou com um caractere trocado.", r["mensagem"], ruim)
            self.assertNotIn("(final", r["mensagem"], ruim)
            self.assertEqual((r.get("fica"), self.saldo()), (True, 60), ruim)
            # ao lado de um código de abertura, o aviso de código incompleto
            r = self.colar(self.abrir("junior", email=self.ENSAIO) + "\n" + ruim)
            self.assertIn(trabalho.MSG_OUTRO_CORTADO, r["mensagem"], ruim)

    def test_com_espaco_ou_asterisco_o_codigo_inteiro_entra(self):
        um, dois = self.credito(valor=60), self.credito("pergunta", 10)
        r = self.colar(um.replace("-", " - ") + "\n" + dois.replace("CREDITO-", "*CREDITO*-"))
        self.assertNotIn("Não entrou", r["mensagem"])
        self.assertEqual(self.saldo(), 70)

    def test_texto_que_so_fala_de_credito_nao_vira_falha(self):
        r = self.colar("Um crédito (CREDITO-) do trabalho: %s\nCole o CREDITO- no app, ou o CREDITO - e pronto. CREDITO-…" % self.credito())
        self.assertNotIn("incompleto", r["mensagem"])
        self.assertIsNone(r.get("fica"))

    def test_credito_de_outro_curso_que_ja_entrou_la(self):
        de_la = self.credito("extra", 15, disciplina="jornada_primeiros_passos")
        self.colar(de_la, self.pp)
        r = self.colar(self.credito() + " " + de_la)
        self.assertIn("um crédito que já estava somado em %s" % self.pp["titulo"], r["mensagem"])
        self.assertNotIn("Não entrou", r["mensagem"])
        self.assertEqual((r.get("fica"), self.saldo(), self.saldo(self.pp)), (None, 60, 15))
        self.assertEqual(self.recusa(de_la), "Este crédito já estava somado em %s." % self.pp["titulo"])
        self.assertEqual(self.recusa(de_la + " " + self.credito(email="bia@email.com"))[:len("Este código foi feito")], "Este código foi feito")

    def test_parcial_e_total_do_mesmo_nivel_aparecem_como_um_so(self):
        for valores in ((60, 100), (100, 60)):
            trabalho._arquivo().unlink()
            trabalho.cadastrar("Aluno Ensaio", self.ENSAIO)
            r = self.colar(" ".join(self.credito(valor=v) for v in valores))
            self.assertTrue(r["mensagem"].startswith("Confirmado: trabalho do Iniciante (🪙 100); saldo"), r["mensagem"])
            self.assertEqual(self.saldo(), 100)

    def test_se_nada_entra_a_recusa_e_a_de_sempre_e_nada_e_gravado(self):
        texto = self.credito(email="bia@email.com") + " " + self.credito("pergunta", 10, email="bia@email.com")
        self.assertIn("feito para outro e-mail", self.recusa(texto))
        self.assertEqual(self.estado()["disciplinas"], {})

    def test_uma_gravacao_so_e_dois_cliques_nao_dobram(self):
        texto = self.credito() + " " + self.credito("pergunta", 10)
        original, gravacoes = trabalho._gravar, []
        trabalho._gravar = lambda dados: (gravacoes.append(1), original(dados))
        self.addCleanup(setattr, trabalho, "_gravar", original)
        respostas = []

        def clicar():
            try:
                respostas.append(self.colar(texto)["tipo"])
            except trabalho.Recusa:
                respostas.append("recusa")

        cliques = [threading.Thread(target=clicar) for _ in range(2)]
        for t in cliques:
            t.start()
        for t in cliques:
            t.join()
        self.assertEqual((sorted(respostas), len(gravacoes), self.saldo()), (["credito", "recusa"], 1, 70))

    def test_credito_da_liga_junto_de_um_da_disciplina(self):
        r = self.colar(self.credito() + " " + self.credito("extra", 15, disciplina=None))
        self.assertIn("crédito da Liga (🪙 15)", r["mensagem"])
        self.assertIn("🪙 15 na Liga", r["mensagem"])
        self.assertEqual(self.saldo(), 60)

    def test_creditos_com_a_insignia_e_a_frase(self):
        frase = "Acertou na segunda tentativa!"
        insignia = self.cogno.brasao(self.ENSAIO, "regra", 7, frase=frase)
        for creditos in ([self.credito("pergunta", 5)], [self.credito(), self.credito("pergunta", 5)]):
            trabalho._arquivo().unlink()
            trabalho.cadastrar("Aluno Ensaio", self.ENSAIO)
            r = self.colar("\n".join(creditos + [insignia]))
            self.assertIn("insígnia Segunda chance", r["mensagem"])
            self.assertNotIn("BRASAO-", r["mensagem"])
            self.assertEqual([b.get("frase") for b in self.estado()["brasoes"]], [frase])

    def test_insignia_sem_a_frase_fica_para_depois(self):
        insignia = self.cogno.brasao(self.ENSAIO, "regra", 7, frase="Acertou na segunda tentativa!")
        r = self.colar(self.credito("pergunta", 5) + " " + insignia.split(" «")[0])
        self.assertTrue(r["mensagem"].endswith(" Para a insígnia, cole só o BRASAO-, com a frase entre « »."), r["mensagem"])
        self.assertEqual((r.get("fica"), self.saldo(), self.estado().get("brasoes", [])), (True, 5, []))
        self.assertEqual(self.colar(insignia)["tipo"], "brasao")


class OCognoNaoDaANota(unittest.TestCase):
    """O Cogno so confere e confirma moedas: nenhum texto diz que ele da a nota ou responde com ela."""

    def test_nenhum_texto_diz_que_o_cogno_da_a_nota(self):
        raiz = Path(__file__).resolve().parent.parent
        proibido = re.compile(r"\b(d[áa]|responde com) a (sua )?nota\b|\ba nota [ée] do cogno", re.I)
        for rel in ("jornada/web/app.js", "jornada/trabalho.py", "README.md", "CLAUDE.md"):
            achados = [l.strip() for l in (raiz / rel).read_text(encoding="utf-8").splitlines() if proibido.search(l)]
            self.assertEqual(achados, [], rel)


class Missoes(Ambiente):
    def test_missao_da_pontos_uma_vez_so(self):
        r = trabalho.cumprir_missao("ep0")
        self.assertEqual((r["nova"], r["ganhou"], r["pontos"]), (True, 10, 10))
        r = trabalho.cumprir_missao("ep0")
        self.assertEqual((r["nova"], r["ganhou"], r["pontos"]), (False, 0, 10))
        trabalho.cumprir_missao("comentar")
        self.assertEqual(trabalho.missoes(), {"feitas": ["comentar", "ep0"], "pontos": 40, "maximo": 430, "codigo": None})
        with self.assertRaises(trabalho.Recusa):
            trabalho.cumprir_missao("curtir-tudo")

    def test_codigo_de_heroi_e_indicacao(self):
        from cogno_teste import codigo_heroi as do_cogno
        meu, colega = trabalho.codigo_heroi("ana@x.com"), trabalho.codigo_heroi("bia@x.com")
        self.assertRegex(meu, r"^LIGA-[0-9A-Z]{6}$")
        self.assertEqual(meu, do_cogno("ana@x.com"))  # o Cogno refaz o mesmo codigo
        with self.assertRaises(trabalho.Recusa) as e:
            trabalho.cadastrar("Ana Souza", "ana@x.com", indicado=meu)
        self.assertEqual(e.exception.extra["campo"], "indicado")
        with self.assertRaises(trabalho.Recusa):
            trabalho.cadastrar("Ana Souza", "ana@x.com", indicado="LIGA-12")
        al = trabalho.cadastrar("Ana Souza", "ana@x.com", indicado=" liga " + colega[5:].lower())
        self.assertEqual(al["indicado"], colega)
        self.assertEqual(trabalho._ler_indicado("#LIGA" + colega[5:]), colega)   # o # de heroi tambem vale
        self.assertEqual(trabalho.missoes()["codigo"], meu)


class Moedas(unittest.TestCase):
    """A tabela aprovada em 15/12/2026 é o teste: os mesmos casos vão testar o Cogno."""

    TABELA = {  # nivel: (dentro, ate o dobro, mais que o dobro, cada dica paga, 3 dicas no tempo, pior caso)
        "junior": (40, 32, 24, 4, 32, 10),
        "pleno": (140, 112, 84, 28, 84, 25),
        "senior": (360, 288, 216, 108, 144, 43),
    }

    def test_a_tabela(self):
        for nivel, esperado in self.TABELA.items():
            h, m, d = cogno_teste.TABELA[nivel]
            p = m * 60
            obtido = (trabalho.moedas(h, m, d, 0, p, 0), trabalho.moedas(h, m, d, 0, 2 * p, 0), trabalho.moedas(h, m, d, 0, 2 * p + 1, 0),
                      trabalho.moedas(h, m, d, 1, 0, 0) - trabalho.moedas(h, m, d, 2, 0, 0), trabalho.moedas(h, m, d, 3, 0, 0),
                      trabalho.moedas(h, m, d, 3, 2 * p + 1, 8))
            self.assertEqual(obtido, esperado, nivel)
        self.assertEqual([trabalho.moedas(20, 0, 0, 0, 99999, a) for a in (0, 7, 8)], [20, 15, 10])

    def test_empate_de_meia_moeda_com_dizima(self):
        """550 * 815/60 * 0,6 = 4482,5 exatos: arredonda para cima nos dois lados (achado pela sessão do Cogno)."""
        self.assertEqual(trabalho.moedas(550, 815, 58, 0, 303605, -1), 4483)
        self.assertEqual(cogno_teste.conta(550, 815, 58, 0, 303605, -1), 4483)

    def test_o_maximo(self):
        maximo = 6 * 20 + sum(3 * self.TABELA[n][0] for n in self.TABELA)
        self.assertEqual(maximo, 1740)

    def test_todas_as_combinacoes(self):
        """Resolver rende pelo menos 1; dica, tempo e atraso nunca aumentam; o nível de cima rende mais; o Cogno concorda."""
        niveis = ["junior", "pleno", "senior"]
        for nivel, dicas, frac, atraso in itertools.product(niveis, range(4), (0, .5, 1, 1.5, 2, 3), (-3, 0, 1, 7, 8, 40)):
            h, m, d = cogno_teste.TABELA[nivel]
            seg = int(frac * m * 60)
            v = trabalho.moedas(h, m, d, dicas, seg, atraso)
            self.assertGreaterEqual(v, 1)
            self.assertEqual(v, cogno_teste.conta(h, m, d, dicas, seg, atraso))
            if dicas < 3:
                self.assertGreaterEqual(v, trabalho.moedas(h, m, d, dicas + 1, seg, atraso))
            self.assertGreaterEqual(v, trabalho.moedas(h, m, d, dicas, seg + m * 60, atraso))
            self.assertGreaterEqual(v, trabalho.moedas(h, m, d, dicas, seg, atraso + 7))
            if nivel != "senior":
                h2, m2, d2 = cogno_teste.TABELA[niveis[niveis.index(nivel) + 1]]
                self.assertGreater(trabalho.moedas(h2, m2, d2, dicas, int(frac * m2 * 60), atraso), v)


class Codigos(Ambiente):
    def setUp(self):
        super().setUp()
        trabalho.cadastrar("Ana Souza", EMAIL)

    def colar(self, codigo):
        return trabalho.colar_codigo(self.d, codigo, self.cat, DIA)

    def recusa(self, codigo, trecho):
        with self.assertRaises(trabalho.Recusa) as r:
            self.colar(codigo)
        self.assertIn(trecho, r.exception.mensagem)

    def test_abertura(self):
        r = self.colar(self.abrir("junior"))
        self.assertEqual((r["tipo"], r["nivel"]), ("abertura", "junior"))
        self.assertIn("24/05/2027", r["mensagem"])
        nv = {n["nivel"]: n for n in self.painel()["niveis"]}
        self.assertEqual((nv["junior"]["estado"], nv["junior"]["faltam"], nv["pleno"]["estado"]), ("aberto", 34, "sem_codigo"))

    def test_aceita_codigo_mal_colado(self):
        c = self.abrir("iniciante")
        self.colar("  " + c.lower().replace("0", "o") + "\n")

    def test_recusas_com_mensagem_clara(self):
        self.recusa(self.abrir("junior", email="bia@email.com"), "outro e-mail")
        self.recusa(self.abrir("junior", disciplina="jornada_dados_ml"), "Machine Learning")
        c = self.abrir("junior")
        self.recusa(c[:-3], "incompleto")
        trocado = c[:10] + ("A" if c[10] != "A" else "B") + c[11:]
        self.recusa(trocado, "incompleto")
        self.recusa("ola", "não parece um código")
        self.recusa("LIGA1-abc.123", "chave de entrega")
        self.recusa("LIGA2-ABCDE-FGHJK", "Isso é uma chave de entrega: ela vai para o grupo da Liga ou para o privado do Cogno, não para cá.")
        self.recusa("BONUS-2PPTA033YS9GY0876CN45G", "bônus antigo")
        self.recusa(self.cogno.credito("bia@email.com", disciplina_teste.ID, "junior", "extra", 10), "outro e-mail")
        self.colar(c)
        self.recusa(c, "já foi usado")

    def test_codigo_novo_do_mesmo_nivel_troca_o_prazo(self):
        self.colar(self.abrir("junior"))
        r = self.colar(self.abrir("junior", prazo=dt.date(2027, 6, 1)))
        self.assertIn("atualizado", r["mensagem"])
        self.assertEqual(next(n for n in self.painel()["niveis"] if n["nivel"] == "junior")["prazo"], "2027-06-01")

    def test_codigo_da_turma_serve_para_todos_so_na_abertura(self):
        r = self.colar(self.cogno.abertura(None, disciplina_teste.ID, "junior", PRAZO, abertura=DIA.date()))
        self.assertEqual((r["tipo"], r["nivel"]), ("abertura", "junior"))
        # o credito sempre tem dono: com e-mail 0, e de outro aluno
        cred = trabalho.montar_codigo("CREDITO", {"email": 0, "disciplina": trabalho.codigo_disciplina(disciplina_teste.ID),
                                                  "nivel": 1, "classe": 0, "valor": 40, "numero": 77})
        self.recusa(cred, "outro e-mail")

    def test_credito_de_trabalho_vale_o_maior_total(self):
        cred = lambda v: self.cogno.credito(EMAIL, disciplina_teste.ID, "junior", "trabalho", v)  # noqa: E731
        self.assertIn("🪙 40 tokens de conhecimento confirmados", self.colar(cred(40))["mensagem"])
        self.colar(cred(100))
        self.assertIn("já estava somado", self.colar(cred(40))["mensagem"])  # fora de ordem: vale o maior
        nv = next(n for n in self.painel()["niveis"] if n["nivel"] == "junior")
        self.assertEqual((nv["moedas"], nv["extras"]), (100, 0))
        self.assertEqual(self.painel()["saldo"], 100)

    def test_credito_extra_soma_mesmo_com_nivel_trancado(self):
        self.colar(self.cogno.credito(EMAIL, disciplina_teste.ID, "senior", "pergunta", 60))
        r = self.colar(self.cogno.credito(EMAIL, disciplina_teste.ID, "senior", "extra", 30))
        self.assertIn("extra", r["mensagem"])
        p = self.painel()
        self.assertEqual((p["saldo"], p["a_confirmar"]), (90, 0))
        self.assertEqual([c["classe"] for c in p["creditos"]], ["pergunta", "extra"])

    def test_bonus_antigo_conta_como_extra(self):
        dados = trabalho._ler()
        trabalho._disc(dados, disciplina_teste.ID)["bonus"] = [{"numero": 5, "nivel": "junior", "valor": 20, "colado_em": "2027-04-20T09:00:00"}]
        trabalho._gravar(dados)
        self.assertEqual(self.painel()["saldo"], 20)

    def test_sem_cadastro_nao_cola(self):
        os.remove(caminhos.config() / "trabalho.json")
        self.recusa(self.abrir("junior"), "cadastro")


class CreditoDaLiga(Ambiente):
    """O CREDITO- de uma tarefa da Liga: disciplina 0, classe extra. Soma no total e em nenhuma disciplina."""

    def setUp(self):
        super().setUp()
        trabalho.cadastrar("Ana Souza", EMAIL)

    def liga(self, valor, email=EMAIL, classe="extra"):
        return self.cogno.credito(email, None, "iniciante", classe, valor)

    def colar(self, d, codigo):
        return trabalho.colar_codigo(d, codigo, self.cat, DIA)

    def recusa(self, d, codigo, trecho):
        with self.assertRaises(trabalho.Recusa) as r:
            self.colar(d, codigo)
        self.assertIn(trecho, r.exception.mensagem)
        return r.exception.mensagem

    def resumo(self):
        return trabalho.resumo(self.cat, lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada", DIA)

    def test_cola_na_disciplina_e_na_liga(self):
        r = self.colar(self.d, self.liga(15))  # o campo Código do Cogno de qualquer disciplina
        self.assertEqual((r["tipo"], r["liga"], r["mensagem"]), ("credito", True, "Crédito da Liga de 🪙 15 tokens de conhecimento somado."))
        r = self.colar(None, self.liga(25))  # o campo da pagina da Liga
        self.assertEqual(r["mensagem"], "Crédito da Liga de 🪙 25 tokens de conhecimento somado.")
        p = self.painel()
        self.assertEqual((p["saldo"], p["creditos"], p["a_confirmar"]), (0, [], 0))  # em nenhuma disciplina
        self.assertEqual(sorted(trabalho._ler()["liga"]), ["creditos", "usados"])

    def test_saldo_total(self):
        self.colar(self.d, self.cogno.credito(EMAIL, disciplina_teste.ID, "junior", "pergunta", 20))
        antes = trabalho.chave(self.d, self.raiz, DIA)["chave"]
        self.colar(None, self.liga(15))
        self.colar(self.d, self.liga(10))
        self.assertEqual(trabalho.chave(self.d, self.raiz, DIA)["chave"], antes)  # a chave LIGA2 nao muda
        r = self.resumo()
        self.assertEqual((r["total"], r["liga"]["saldo"], r["disciplinas"][0]["saldo"]), (45, 25, 20))
        self.assertEqual([c["valor"] for c in r["liga"]["creditos"]], [15, 10])
        self.assertNotIn("numero", r["liga"]["creditos"][0])
        trabalho.cadastrar("Ana Souza Lima", EMAIL)
        self.assertEqual(self.resumo()["total"], 45)

    def test_maximo_inclui_as_perguntas(self):
        """Regra B: o teto do curso é a fórmula do catálogo (maximo_por_etapas), com 1 pergunta do Cogno por nível.
        painel e resumo devolvem o MESMO máximo para o mesmo curso, com e sem etapas extra."""
        esperado = trabalho.maximo_por_etapas(trabalho.etapas_que_contam(self.d["avaliacao"]))
        self.assertEqual(esperado, 3 * 20 + 3 * (40 + 140 + 360) + (10 + 20 + 35 + 60))  # 1.805: 3 etapas, sem extra
        self.assertEqual(self.painel()["maximo"], esperado)
        self.assertEqual(self.resumo()["disciplinas"][0]["maximo"], esperado)  # o resumo copia o máximo do painel
        # com etapas extra (opcionais): não entram no teto; contam só as 3 que valem
        com_extra = dict(self.d, avaliacao={"etapas": self.d["avaliacao"]["etapas"] + [
            {"e": "x1", "titulo": "Extra 1", "extra": True}, {"e": "x2", "titulo": "Extra 2", "extra": True}]})
        pe = trabalho.painel(com_extra, self.raiz, DIA)
        self.assertEqual(pe["maximo"], trabalho.maximo_por_etapas(trabalho.etapas_que_contam(com_extra["avaliacao"])))
        self.assertEqual(pe["maximo"], esperado)  # as 2 etapas extra não mudam o teto

    def test_codigo_repetido(self):
        c = self.liga(15)
        self.colar(None, c)
        self.assertEqual(self.recusa(None, c, "já foi usado"), "Este código já foi usado.")
        self.assertEqual(self.recusa(self.d, c, "já foi usado"), "Este código já foi usado.")
        self.assertEqual(self.resumo()["total"], 15)

    def test_email_de_outro(self):
        for d in (None, self.d):
            self.recusa(d, self.liga(15, email="bia@email.com"), "outro e-mail")
        self.assertEqual(self.resumo()["total"], 0)

    def test_classe_errada(self):
        for classe in ("trabalho", "pergunta"):
            for d in (None, self.d):
                self.assertIn("Crédito de %s" % classe, self.recusa(d, self.liga(15, classe=classe), "Na Liga só vale o crédito extra"))
        self.assertEqual(self.resumo()["total"], 0)

    def test_abertura_com_disciplina_0(self):
        do_aluno = self.cogno.abertura(EMAIL, None, "iniciante", PRAZO, abertura=DIA.date())
        da_turma = self.cogno.abertura(None, None, "junior", PRAZO, abertura=DIA.date())
        for c in (do_aluno, da_turma):
            for d in (None, self.d):
                self.recusa(d, c, "Este código de abertura não é de nenhuma disciplina")
        self.assertEqual([n["estado"] for n in self.painel()["niveis"]], ["sem_codigo"] * 4)
        self.assertNotIn("liga", trabalho._ler())

    def test_campo_da_liga_manda_o_da_disciplina_para_o_meu_trabalho(self):
        self.recusa(None, self.abrir("iniciante"), "Este código é de Liga de teste. Abra o Meu trabalho")
        self.recusa(None, self.cogno.credito(EMAIL, disciplina_teste.ID, "junior", "extra", 10), "Abra o Meu trabalho")
        self.assertEqual(self.colar(None, self.cogno.brasao(EMAIL, "regra", 16))["tipo"], "brasao")  # o BRASAO- tambem vale
        self.assertEqual(self.resumo()["total"], 0)

    def test_nao_troca_o_email_depois_de_colar_o_credito_da_liga(self):
        self.colar(None, self.liga(15))
        with self.assertRaises(trabalho.Recusa):
            trabalho.cadastrar("Ana Souza", "outro@email.com")


class Cadastro(Ambiente):
    def test_valida(self):
        for nome, email, campo in (("A", EMAIL, "nome"), ("Ana Souza", "ana@", "email"), ("Ana Souza", "", "email")):
            with self.assertRaises(trabalho.Recusa) as r:
                trabalho.cadastrar(nome, email)
            self.assertEqual(r.exception.extra["campo"], campo)
        self.assertEqual(trabalho.cadastrar("  Ana   Souza ", " Ana.Souza@Email.com ")["email"], EMAIL)

    def test_arquivo_privado(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        self.assertEqual((caminhos.config() / "trabalho.json").stat().st_mode & 0o077, 0)

    def test_nao_troca_o_email_depois_de_colar_codigo(self):
        trabalho.cadastrar("Ana Souza", "ana@errado.com")
        trabalho.cadastrar("Ana Souza", EMAIL)  # antes de colar codigo, pode corrigir
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        with self.assertRaises(trabalho.Recusa):
            trabalho.cadastrar("Ana Souza", "outro@email.com")
        trabalho.cadastrar("Ana Souza Lima", EMAIL)  # o nome pode mudar


class Caminho(Ambiente):
    """O caminho do aluno, do cadastro à chave, com o relógio controlado."""

    def setUp(self):
        super().setUp()
        trabalho.cadastrar("Ana Souza", EMAIL)

    def conferir(self, agora, e=None, c=None, certo=True):
        return trabalho.registrar_conferencia(self.d, self.raiz, e=e, c=c, certo=certo, mensagem="msg", agora=agora)

    def andar(self, inicio, segundos, passo=10):
        """O relógio do servidor batendo com a página aberta."""
        t = inicio
        for _ in range(int(segundos // passo)):
            t += dt.timedelta(seconds=passo)
            trabalho.tique(True, t)
        return t

    def test_proximo_passo_guia_o_aluno(self):
        self.assertEqual(self.painel()["proximo"]["acao"], "primeiros")   # fora dos quatro: comece por Primeiros passos
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        self.assertEqual((self.painel()["proximo"]["acao"], self.painel()["proximo"]["id"]), ("etapa", "1"))
        for e in "123":
            self.conferir(DIA, e=e)
        p = self.painel()["proximo"]
        self.assertEqual((p["acao"], p["nivel"]), ("entregar", "junior"))
        self.assertEqual(p["texto"], "Você terminou o Iniciante. Entregue a chave no grupo da Liga ou no privado do Cogno: ele confere, "
                                     "e o código de abertura do Júnior chega no seu privado.")
        trabalho.colar_codigo(self.d, self.abrir("junior"), self.cat, DIA)
        self.assertEqual(self.painel()["proximo"]["rotulo"], "Abrir o chamado j1")
        trabalho.abrir_chamado(self.d, self.raiz, "j1", DIA)
        self.assertEqual(self.painel()["proximo"]["rotulo"], "Continuar o chamado j1")

    def test_etapas(self):
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        r = self.conferir(DIA, e="1", certo=False)
        self.assertEqual((r["certo"], r["moedas"], r["saldo"], r["a_confirmar"]), (False, None, 0, 0))
        r = self.conferir(DIA, e="1")
        # a moeda fica a confirmar: so entra no saldo com o credito do Cogno
        self.assertEqual((r["primeira"], r["moedas"], r["saldo"], r["a_confirmar"]), (True, 20, 0, 20))
        self.assertFalse(self.conferir(DIA, e="1")["primeira"])  # paga uma vez
        self.assertIsNone(self.conferir(DIA, e="9"))  # etapa que nao conta nao e registrada
        atrasado = dt.datetime.combine(PRAZO + dt.timedelta(days=3), dt.time(10))
        self.assertEqual(self.conferir(atrasado, e="2")["moedas"], 15)
        e1 = self.painel()["etapas"][0]
        self.assertEqual((e1["tentativas"], e1["moedas"]), (3, 20))

    def test_etapas_extra_nao_contam_para_a_trilha(self):
        """Uma etapa com extra: true e opcional: fica fora da trilha completa, da nota e das moedas; a chave nao muda."""
        self.d["avaliacao"]["etapas"] = [
            {"e": "3", "titulo": "A", "roteiro": "t/3"}, {"e": "4", "titulo": "B", "roteiro": "t/4"},
            {"e": "5", "titulo": "C", "roteiro": "t/5", "extra": True}, {"e": "6", "titulo": "D", "roteiro": "t/6", "extra": True},
            {"e": "7", "titulo": "E", "roteiro": "t/7", "extra": True},
            {"e": "8", "titulo": "F", "roteiro": "t/8"}, {"e": "9", "titulo": "G", "roteiro": "t/9"},
            {"e": "10", "titulo": "H", "roteiro": "t/10"}, {"e": "11", "titulo": "I", "roteiro": "t/11"},
        ]
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        ids = [str(e["e"]) for e in self.d["avaliacao"]["etapas"]]
        extras = [e["e"] for e in self.d["avaliacao"]["etapas"] if e.get("extra")]
        cert = lambda: next(x for x in trabalho.certificados(self.cat, lambda i: self.raiz, DIA) if x["disciplina"] == disciplina_teste.ID)  # noqa: E731
        # faz 3, 4, 8, 9, 10 (que contam, menos a 11) e as tres extra 5, 6, 7
        for e in ("3", "4", "5", "6", "7", "8", "9", "10"):
            self.conferir(DIA, e=e)
        nv = self.painel()["niveis"][0]
        self.assertEqual((nv["feitos"], nv["total"], nv["estado"]), (5, 6, "aberto"))  # 6 contam; 11 falta
        self.assertEqual((cert()["estado"], cert()["etapas"], cert()["feitas"]), ("andamento", 6, 5))
        # fecha a 11: a trilha fica completa, mesmo com as extra no meio (so 5, 6, 7 feitas nao fechariam)
        self.conferir(DIA, e="11")
        nv = self.painel()["niveis"][0]
        self.assertEqual((nv["feitos"], nv["total"], nv["estado"]), (6, 6, "feito"))
        self.assertEqual(cert()["estado"], "a_confirmar")
        pe = {e["id"]: e for e in self.painel()["etapas"]}
        self.assertEqual((pe["5"]["extra"], pe["3"]["extra"]), (True, False))  # a marca vai para o placar
        # a chave encode todas as 9 etapas (a codificacao nao muda); com o campo extras, app e Cogno batem
        p = self.painel()
        r = trabalho.chave(self.d, self.raiz, DIA)
        self.assertEqual(len(trabalho.ler_chave(r["chave"])["etapas"]), 9)
        calc = p["niveis"][0]["calculado"]
        self.assertEqual(self.cogno.creditar(r["chave"], EMAIL, ids, extras)["por_nivel"]["iniciante"], calc)
        self.assertGreater(self.cogno.avaliar(r["chave"], EMAIL, ids)["por_nivel"]["iniciante"], calc)  # sem extras, somaria as opcionais

    def test_chamado_trancado_sem_codigo(self):
        self.assertIn("trancado", trabalho.pode_abrir(self.d, self.raiz, "j1"))
        self.assertIsNone(trabalho.abrir_chamado(self.d, self.raiz, "j1", DIA))
        self.assertEqual(self.item("j1")["estado"], "trancado")

    def test_chamado_com_dicas_e_relogio(self):
        trabalho.colar_codigo(self.d, self.abrir("pleno"), self.cat, DIA)
        self.assertEqual(self.conferir(DIA, c="p2")["contou"], False)  # sem abrir, nao conta
        trabalho.abrir_chamado(self.d, self.raiz, "p2", DIA)
        t = self.andar(DIA, 600)
        it = self.item("p2", t)
        self.assertEqual((it["estado"], it["segundos"], it["vale"]), ("aberto", 600, 140))
        self.assertEqual(it["faixas"], [{"ate": 7200, "valor": 140}, {"ate": 14400, "valor": 112}, {"ate": None, "valor": 84}])
        self.assertEqual(it["precos"], [0, 28, 28])
        self.assertEqual(trabalho.pedir_dica(self.d, self.raiz, "p2", agora=t)["custo"], 0)  # a 1a e gratis
        with self.assertRaises(trabalho.Recusa) as r:
            trabalho.pedir_dica(self.d, self.raiz, "p2", agora=t)  # a 2a pede confirmacao com o preco
        self.assertEqual(r.exception.extra["confirmar"], {"n": 2, "custo": 28, "de": 140, "para": 112})
        with self.assertRaises(trabalho.Recusa):
            trabalho.pedir_dica(self.d, self.raiz, "p2", custo=10, agora=t)  # preco errado nao passa
        d2 = trabalho.pedir_dica(self.d, self.raiz, "p2", custo=28, agora=t)
        self.assertIn("uniq -d", d2["texto"])
        trabalho.relogio(self.d, "p2", "pausar", t)
        t2 = t + dt.timedelta(hours=5)
        trabalho.tique(True, t2)
        self.assertEqual(self.item("p2", t2)["segundos"], 600)  # pausado nao anda
        trabalho.relogio(self.d, "p2", "continuar", t2)
        t3 = self.andar(t2, 7200)  # passa das 2h previstas: 80%
        r = self.conferir(t3, c="p2")
        self.assertEqual((r["primeira"], r["moedas"]), (True, 90))  # 70*2 * 0,8 (2 dicas: -20%) * 0,8 (tempo)
        it = self.item("p2", t3 + dt.timedelta(hours=1))
        self.assertEqual((it["estado"], it["segundos"], it["moedas"]), ("resolvido", 7800, 90))
        self.assertEqual(trabalho.pedir_dica(self.d, self.raiz, "p2", agora=t3)["custo"], 0)  # depois de resolver, gratis
        self.assertEqual(self.item("p2", t3)["moedas"], 90)

    def test_relogio_so_anda_com_a_pagina_aberta(self):
        trabalho.colar_codigo(self.d, self.abrir("junior"), self.cat, DIA)
        trabalho.abrir_chamado(self.d, self.raiz, "j1", DIA)
        t = self.andar(DIA, 100)
        t += dt.timedelta(hours=8)  # maquina dormindo: o buraco nao conta
        trabalho.tique(True, t)
        t = self.andar(t, 50)
        trabalho.tique(False, t + dt.timedelta(seconds=10))  # pagina fechada
        t += dt.timedelta(seconds=40)
        trabalho.tique(True, t)
        self.assertEqual(self.item("j1", t)["segundos"], 150)
        trabalho.abrir_chamado(self.d, self.raiz, "j2", t)  # abrir outro pausa o primeiro
        t = self.andar(t, 30)
        self.assertEqual((self.item("j1", t)["estado"], self.item("j1", t)["segundos"], self.item("j2", t)["segundos"]), ("pausado", 150, 30))
        trabalho.abrir_chamado(self.d, self.raiz, "0", t)  # make cenario c=0 desfaz e para o relogio
        self.assertEqual(self.item("j2", t)["estado"], "pausado")

    def montar(self):
        """Iniciante inteiro, Junior com dicas e tempos diferentes, um Pleno atrasado."""
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        for e in "123":
            self.conferir(DIA, e=e)
        trabalho.colar_codigo(self.d, self.abrir("junior"), self.cat, DIA)
        t = DIA
        for c, dicas, segundos in (("j1", 0, 600), ("j2", 2, 3601), ("j3", 3, 9000)):
            trabalho.abrir_chamado(self.d, self.raiz, c, t)
            for _ in range(dicas):
                try:
                    trabalho.pedir_dica(self.d, self.raiz, c, agora=t)
                except trabalho.Recusa as r:
                    trabalho.pedir_dica(self.d, self.raiz, c, custo=r.extra["confirmar"]["custo"], agora=t)
            t = self.andar(t, segundos) + dt.timedelta(seconds=segundos % 10)  # o resto do passo conta ao conferir
            self.conferir(t, c=c)
        atrasado = dt.datetime.combine(PRAZO + dt.timedelta(days=10), dt.time(10))
        trabalho.colar_codigo(self.d, self.abrir("pleno"), self.cat, DIA)
        trabalho.abrir_chamado(self.d, self.raiz, "p1", atrasado)
        self.conferir(self.andar(atrasado, 60), c="p1")
        trabalho.abrir_chamado(self.d, self.raiz, "p2", atrasado)  # aberto, sem resolver

    def test_a_chave_e_o_cogno_chegam_as_mesmas_moedas(self):
        self.montar()
        p = self.painel()
        calc = {n["nivel"]: n["calculado"] for n in p["niveis"]}
        # j2 com 3601 s: passou 1 s do previsto, e os minutos arredondados para cima mantem os 80%
        self.assertEqual(calc, {"iniciante": 60, "junior": 40 + 29 + 19, "pleno": 70, "senior": 0})
        self.assertEqual((p["saldo"], p["a_confirmar"]), (0, 60 + 88 + 70))
        r = trabalho.chave(self.d, self.raiz, DIA)
        self.assertRegex(r["chave"], r"^LIGA2-([0-9A-Z]{1,5}-)*[0-9A-Z]{1,5}$")
        self.assertLess(len(r["chave"]), 110)
        etapas = [str(e["e"]) for e in self.d["avaliacao"]["etapas"]]
        a = self.cogno.creditar(r["chave"], EMAIL, etapas)
        self.assertTrue(a["ok"], a)
        self.assertEqual(a["por_nivel"], calc)
        self.assertFalse(self.cogno.avaliar(r["chave"], "bia@email.com")["ok"])
        self.assertFalse(self.cogno.avaliar(r["chave"], EMAIL, ["x"] + etapas)["ok"])  # a lista de etapas mudou
        self.assertTrue(self.cogno.avaliar(r["chave"], EMAIL, etapas + ["4"])["ok"])  # cresceu no fim: ainda vale
        outro = cogno_teste.Cogno(semente=99)  # um Cogno que nao emitiu esses codigos nao paga nada
        self.assertEqual(outro.avaliar(r["chave"], EMAIL)["total"], 0)
        # o aluno cola os creditos: tudo confirmado, nada a confirmar; colar de novo nao dobra
        for cred in a["creditos"]:
            trabalho.colar_codigo(self.d, cred, self.cat, DIA)
        p = self.painel()
        self.assertEqual((p["saldo"], p["a_confirmar"]), (218, 0))
        self.assertEqual(self.cogno.creditar(r["chave"], EMAIL, etapas)["creditos"], [])
        # o app e o Cogno leem a chave igual; cortada ou trocada, recusa
        lida = trabalho.ler_chave(r["chave"])
        self.assertEqual({k: lida[k] for k in ("heroi", "indicado", "brasao")},
                         {"heroi": trabalho.codigo_heroi(EMAIL), "indicado": None, "brasao": {"emblema": 0, "cor": 0}})
        self.assertEqual([lida["chamados"][c]["estado"] for c in ("j1", "p1", "p2", "s1")], ["resolvido", "resolvido", "aberto", "novo"])
        self.assertEqual(lida["chamados"]["j2"]["minutos"], 61)
        self.assertEqual(lida, {**lida, **{"etapas": [DIA.date().isoformat()] * 3}})
        with self.assertRaises(trabalho.Recusa):
            trabalho.ler_chave(r["chave"][:-3])
        trocada = r["chave"][:12] + ("A" if r["chave"][12] != "A" else "B") + r["chave"][13:]
        with self.assertRaises(trabalho.Recusa):
            trabalho.ler_chave(trocada)
        self.assertEqual(trabalho.ler_chave(" " + r["chave"].lower().replace("-", " ") + "\n")["heroi"], lida["heroi"])

    def test_humildade_pede_as_duas_do_zero(self):
        """A Humildade (19) acende so com o passo a passo de SQL do zero e de Python do zero, fechado e confirmado."""
        def painel(disc, fechado=True, confirmado=True):
            nivel = lambda n: {"nivel": n, "estado": "feito" if fechado and n == "iniciante" else "aberto",  # noqa: E731
                               "calculado": 10 if n == "iniciante" else 0,
                               "a_confirmar": 0 if confirmado else 10, "prazo": None}
            return {"disciplina": disc, "niveis": [nivel(n) for n in trabalho.NIVEIS],
                    "etapas": [{"certo_em": "2027-04-12T10:00:00"}], "chamados": [], "creditos": []}
        ganhas = lambda ps: {i["id"] for i in trabalho.insignias(ps) if i["ganhou"]}  # noqa: E731
        sql, py = trabalho.DO_ZERO
        self.assertEqual(ganhas([painel(sql)]), {"treino"})
        self.assertEqual(ganhas([painel(sql), painel(py, fechado=False)]), {"treino"})
        self.assertEqual(ganhas([painel(sql), painel(py, confirmado=False)]), {"treino"})
        self.assertEqual(ganhas([painel(sql), painel("jornada_dados_sql")]), {"treino"})
        self.assertEqual(ganhas([painel(sql), painel(py)]), {"treino", "humildade"})
        self.assertEqual(trabalho._NOME_INSIGNIA[19], ("humildade", "Humildade"))

    def test_insignias_e_borda_so_com_o_cogno(self):
        """Nada acende antes de o Cogno confirmar; a borda muda com o nivel fechado e confirmado, nao com o codigo colado."""
        self.montar()
        pasta = lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada"  # noqa: E731
        r = trabalho.resumo(self.cat, pasta, DIA)
        self.assertEqual(([i["id"] for i in r["insignias"] if i["ganhou"]], r["nivel_brasao"]), ([], 0))
        etapas = [str(e["e"]) for e in self.d["avaliacao"]["etapas"]]
        for cred in self.cogno.creditar(trabalho.chave(self.d, self.raiz, DIA)["chave"], EMAIL, etapas)["creditos"]:
            trabalho.colar_codigo(self.d, cred, self.cat, DIA)
        r = trabalho.resumo(self.cat, pasta, DIA)
        # Junior fechado e confirmado: borda dupla; j3 passou do dobro do tempo; o Pleno (so p1) ainda nao fecha
        self.assertEqual({i["id"] for i in r["insignias"] if i["ganhou"]}, {"treino", "maratona"})
        self.assertEqual(r["nivel_brasao"], 1)
        # tres perguntas certas, em tres niveis: Reconhecido
        for n in ("iniciante", "junior", "pleno"):
            trabalho.colar_codigo(self.d, self.cogno.credito(EMAIL, disciplina_teste.ID, n, "pergunta", 10), self.cat, DIA)
        self.assertIn("reconhecido", {i["id"] for i in trabalho.resumo(self.cat, pasta, DIA)["insignias"] if i["ganhou"]})

    def test_badge_da_jornada_com_todas_as_disciplinas_confirmadas(self):
        """O badge acende quando o passo a passo de todas as disciplinas da jornada esta confirmado pelo Cogno."""
        self.montar()
        pasta = lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada"  # noqa: E731
        self.cat["trilhas"].append({"id": "jornada_teste", "titulo": "Jornada teste", "insignia": "data_engineer",
                                    "disciplinas": [disciplina_teste.ID]})
        self.cat["trilhas"].append({"id": "jornada_longa", "titulo": "Jornada longa", "insignia": "data_analyst",
                                    "disciplinas": [disciplina_teste.ID, "jornada_dados_ds_eda"]})
        ganhas = lambda: {i["id"] for i in trabalho.resumo(self.cat, pasta, DIA)["insignias"] if i["ganhou"]}  # noqa: E731
        self.assertNotIn("data_engineer", ganhas())  # o trabalho existe, mas o Cogno ainda nao confirmou
        etapas = [str(e["e"]) for e in self.d["avaliacao"]["etapas"]]
        for cred in self.cogno.creditar(trabalho.chave(self.d, self.raiz, DIA)["chave"], EMAIL, etapas)["creditos"]:
            trabalho.colar_codigo(self.d, cred, self.cat, DIA)
        self.assertIn("data_engineer", ganhas())
        self.assertNotIn("data_analyst", ganhas())  # uma disciplina da jornada ainda vem em breve
        ins = {i["id"]: i for i in trabalho.resumo(self.cat, pasta, DIA)["insignias"]}
        self.assertEqual((ins["data_engineer"]["grupo"], ins["machine_learning"]["ganhou"]), ("jornadas", False))

    def test_etapa_com_insignia_da_a_insignia_quando_conferida(self):
        """A etapa com "insignia" no catalogo (em Primeiros passos, instalar a Jornada) da a insignia quando e conferida."""
        etapas = self.d["avaliacao"]["etapas"]
        etapas[0]["insignia"] = "base_propria"
        pasta = lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada"  # noqa: E731
        ganhas = lambda: {i["id"] for i in trabalho.resumo(self.cat, pasta, DIA)["insignias"] if i["ganhou"]}  # noqa: E731
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        self.assertNotIn("base_propria", ganhas())
        self.conferir(DIA, e=etapas[1]["e"])  # outra etapa nao vale
        self.assertNotIn("base_propria", ganhas())
        self.conferir(DIA, e=etapas[0]["e"])
        self.assertIn("base_propria", ganhas())
        ins = {i["id"]: i for i in trabalho.resumo(self.cat, pasta, DIA)["insignias"]}
        self.assertEqual(ins["base_propria"]["grupo"], "missoes")
        # o Cogno tambem pode mandar o badge, pelo numero (contrato): Machine Learning e o 24
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "regra", 24), DIA)
        self.assertIn("machine_learning", ganhas())

    def test_certificado_de_mestre_dos_dados(self):
        """O titulo de Mestre dos Dados (BRASAO- regra 25, so o Cogno) vira certificado, com o codigo do aluno no token."""
        trabalho.cadastrar("Ana Souza", EMAIL, brasao={"emblema": 0, "cor": 0})
        pasta = lambda i: self.raiz / "nada"  # noqa: E731
        self.assertEqual(trabalho.resumo(self.cat, pasta, DIA)["certificados"], [])
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "regra", 25), DIA)
        r = trabalho.resumo(self.cat, pasta, DIA)
        c = r["certificados"][0]
        self.assertEqual((c["titulo"], c["estado"], c["mestre"], c["dia"]), ("Mestre dos Dados", "emitido", True, DIA.date().isoformat()))
        self.assertIn("mestre_dados", {i["id"] for i in r["insignias"] if i["ganhou"]})
        heroi = cogno_teste.codigo_heroi(EMAIL)
        self.assertEqual(c["token"][5:11], heroi[5:])
        lido = trabalho.ler_certificado(c["token"])
        self.assertEqual((lido["heroi"], lido["mestre"]), (heroi, True))
        self.assertEqual(cogno_teste.ler_certificado(c["token"])["disciplina"], "mestre_dos_dados")
        self.assertNotEqual(c["token"], trabalho.token_certificado("bia@email.com", trabalho.MESTRE_ID, c["dia"]))

    def test_certificado_com_o_codigo_do_aluno_e_token_unico(self):
        """A trilha inteira vira certificado; o token sai quando o Cogno confirma e o Cogno de teste le de volta."""
        pasta = lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada"  # noqa: E731
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        self.conferir(DIA, e="1")
        c = trabalho.resumo(self.cat, pasta, DIA)["certificados"]
        self.assertEqual([(x["estado"], x["feitas"], x["token"]) for x in c], [("andamento", 1, None)])
        for e in "23":
            self.conferir(DIA, e=e)
        c = trabalho.resumo(self.cat, pasta, DIA)["certificados"][0]
        self.assertEqual((c["estado"], c["dia"], c["token"]), ("a_confirmar", "2027-04-20", None))  # falta o Cogno
        etapas = [str(e["e"]) for e in self.d["avaliacao"]["etapas"]]
        for cred in self.cogno.creditar(trabalho.chave(self.d, self.raiz, DIA)["chave"], EMAIL, etapas)["creditos"]:
            trabalho.colar_codigo(self.d, cred, self.cat, DIA)
        c = trabalho.resumo(self.cat, pasta, DIA)["certificados"][0]
        tok = c["token"]
        self.assertEqual(c["estado"], "emitido")
        self.assertRegex(tok, r"^CERT-[0-9A-Z]{6}-[0-9A-Z]{4}-[0-9A-Z]{4}-[0-9A-Z]{3}$")
        heroi = cogno_teste.codigo_heroi(EMAIL)
        self.assertEqual(tok[5:11], heroi[5:])  # o codigo do aluno esta no token
        self.assertEqual(cogno_teste.ler_certificado(tok, [disciplina_teste.ID]),
                         {"heroi": heroi, "disciplina": disciplina_teste.ID, "dia": "2027-04-20"})
        self.assertEqual(trabalho.ler_certificado(" " + tok.lower().replace("-", " "))["heroi"], heroi)
        # unico: outro dia, outra disciplina ou outro aluno dao outro token; uma letra trocada nao confere
        outros = {trabalho.token_certificado(EMAIL, disciplina_teste.ID, "2027-04-21"),
                  trabalho.token_certificado(EMAIL, "jornada_dados", "2027-04-20"),
                  trabalho.token_certificado("bia@email.com", disciplina_teste.ID, "2027-04-20")}
        self.assertEqual(len(outros | {tok}), 4)
        trocado = tok[:-1] + ("A" if tok[-1] != "A" else "B")
        with self.assertRaises(trabalho.Recusa):
            trabalho.ler_certificado(trocado)
        with self.assertRaises(ValueError):
            cogno_teste.ler_certificado(trocado)
        # a disciplina tirada da maquina continua com o certificado
        self.assertEqual(trabalho.resumo(self.cat, lambda i: self.raiz / "nada", DIA)["certificados"][0]["token"], tok)

    def test_recruta_vem_das_missoes(self):
        """A Recruta e a porta de entrada: o cadastro e os 3 episodios de A Guerra dos Dados."""
        self.montar()
        pasta = lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada"  # noqa: E731
        recruta = lambda: next(i for i in trabalho.resumo(self.cat, pasta, DIA)["insignias"] if i["id"] == "recruta")["ganhou"]  # noqa: E731
        for m in ("ep0", "ep1"):
            trabalho.cumprir_missao(m, DIA)
        self.assertFalse(recruta())
        trabalho.cumprir_missao("ep2", DIA)
        self.assertTrue(recruta())

    def test_brasao_do_cogno(self):
        """O BRASAO-: insignia das redes, a frase, a borda, os pontos e o que o app ainda nao conhece."""
        self.montar()
        pasta = lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada"  # noqa: E731
        ganhas = lambda: {i["id"]: i for i in trabalho.resumo(self.cat, pasta, DIA)["insignias"] if i["ganhou"]}  # noqa: E731
        yt = self.cogno.brasao(EMAIL, "regra", 11, frase="Comentário certeiro,   Guardiã!")
        r = trabalho.colar_brasao("O Cogno disse: " + yt + " Até a próxima.", DIA)
        self.assertEqual((r["brasao"], r["mensagem"]), ("regra", "Insígnia YouTube! O Cogno confirmou."))
        self.assertEqual(ganhas()["youtube"]["frase"], "Comentário certeiro, Guardiã!")
        with self.assertRaisesRegex(trabalho.Recusa, "já foi usado"):
            trabalho.colar_brasao(yt, DIA)
        # frase trocada: a insignia vale, a frase nao aparece
        li = self.cogno.brasao(EMAIL, "regra", 13, frase="Mensagem original")
        r = trabalho.colar_brasao(li.split("«")[0] + "«Mensagem trocada»", DIA)
        self.assertIn("não veio inteira", r["mensagem"])
        self.assertIsNone(ganhas()["linkedin"]["frase"])
        with self.assertRaisesRegex(trabalho.Recusa, "outro e-mail"):
            trabalho.colar_brasao(self.cogno.brasao("bia@email.com", "regra", 14), DIA)
        with self.assertRaisesRegex(trabalho.Recusa, "BRASAO-"):
            trabalho.ler_brasao("CREDITO-123")
        with self.assertRaisesRegex(trabalho.Recusa, "inteiro|cortad|copie"):
            trabalho.ler_brasao(yt[:20])
        # a caixa do Meu trabalho tambem aceita; a borda e os pontos vem do Cogno; o que o app nao conhece aparece mesmo assim
        trabalho.colar_codigo(self.d, self.cogno.brasao(EMAIL, "borda", 0, nivel="pleno"), self.cat, DIA)
        for v in (30, 12):
            trabalho.colar_brasao(self.cogno.brasao(EMAIL, "resiliencia", v, disciplina=disciplina_teste.ID), DIA)
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "regra", 8), DIA)
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "regra", 18), DIA)
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "regra", 99), DIA)
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "decisao", 0, frase="Que apresentação!"), DIA)
        r = trabalho.resumo(self.cat, pasta, DIA)
        self.assertEqual((r["nivel_brasao"], r["resiliencia"]), (2, 30))
        g = ganhas()
        self.assertEqual(set(g), {"youtube", "linkedin", "recrutador", "segredo", "nova", "decisao"})
        self.assertEqual(g["segredo"]["nome"], "Mandamento 1")
        self.assertEqual((g["decisao"]["nome"], g["decisao"]["grupo"], g["decisao"]["frase"]),
                         ("Destaque na apresentação", "professor", "Que apresentação!"))
        # as das redes sao pelo menos 40% da lista (fora os badges das jornadas, que sao de carreira)
        base = [i for i in r["insignias"] if i["grupo"] not in ("professor", "jornadas") and i["id"] not in ("recrutador", "segredo", "nova")]
        self.assertGreaterEqual(sum(i["grupo"] == "redes" for i in base) / len(base), 0.4)

    def test_insignia_bilingue(self):
        """A Bilingue (provisoria, trabalho.BILINGUE): o Cogno entrega com o numero dela; so a insignia, sem tokens."""
        self.montar()
        pasta = lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada"  # noqa: E731
        antes = trabalho.resumo(self.cat, pasta, DIA)
        i0 = next(i for i in antes["insignias"] if i["id"] == "bilingue")
        self.assertEqual((i0["nome"], i0["grupo"], i0["ganhou"]), ("🇬🇧 Bilíngue", "missoes", False))
        self.assertTrue(i0["em_breve"])   # o desafio ainda nao comecou: o interruptor e trabalho.BILINGUE_ABERTA
        self.assertIn("artigo em inglês", i0["como"])
        self.assertIn("conversou sobre ele com o Cogno, em inglês", i0["como"])
        self.assertEqual(trabalho.BILINGUE[4], 33)
        self.assertEqual(len({i[4] for i in trabalho.INSIGNIAS}), len(trabalho.INSIGNIAS))   # numero repetido trocaria duas insignias
        r = trabalho.colar_brasao(self.cogno.brasao(EMAIL, "regra", trabalho.BILINGUE[4], frase="Well read!"), DIA)
        self.assertEqual((r["brasao"], r["mensagem"]), ("regra", "Insígnia 🇬🇧 Bilíngue! O Cogno confirmou."))
        depois = trabalho.resumo(self.cat, pasta, DIA)
        i1 = next(i for i in depois["insignias"] if i["id"] == "bilingue")
        self.assertEqual((i1["ganhou"], i1["frase"]), (True, "Well read!"))
        self.assertEqual([d["saldo"] for d in depois["disciplinas"]], [d["saldo"] for d in antes["disciplinas"]])   # sem tokens
        self.assertEqual(depois["resiliencia"], antes["resiliencia"])

    def test_brasao_heroi(self):
        """O código de Herói é um BRASAO- decisão com o valor reservado: vira a mensagem de Herói e NÃO conta
        como insígnia de professor (nem para «Honra e dignidade», borda ou título)."""
        self.montar()
        pasta = lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada"  # noqa: E731
        ids = lambda: {i["id"] for i in trabalho.resumo(self.cat, pasta, DIA)["insignias"] if i["ganhou"]}  # noqa: E731
        antes = ids()
        heroi = self.cogno.brasao(EMAIL, "decisao", trabalho.VALOR_HEROI)
        r = trabalho.colar_brasao("O Cogno disse: " + heroi, DIA)
        self.assertIn("código de Herói", r["mensagem"])
        self.assertEqual(ids(), antes)   # o valor reservado não acrescenta insígnia de professor
        # uma insígnia de professor de verdade (valor de um motivo) continua valendo
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "decisao", 0), DIA)
        self.assertIn("decisao", ids())

    def resumo_de_teste(self):
        return trabalho.resumo(self.cat, lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada", DIA)

    def test_brasao_titulo(self):
        """O BRASAO- decisão de 16377 a 16382 é o título 1 a 6 do aluno: não é insígnia de professor."""
        self.montar()
        antes = self.resumo_de_teste()
        nomes = ("Aspirante Iniciante", "Aspirante Júnior", "Aspirante Pleno", "Aspirante Sênior", "Mestre da jornada")
        postos = ("Aspirante",) * 4 + ("Mestre da jornada",)
        for valor, nome, posto, nivel in zip(range(16377, 16382), nomes, postos, (0, 1, 2, 3, 3)):
            codigo = self.cogno.brasao(EMAIL, "decisao", valor)
            r = trabalho.colar_brasao("O Cogno disse: " + codigo, DIA)
            self.assertEqual((r["brasao"], r["mensagem"]), ("decisao", "Título %s! O Cogno confirmou." % nome))
            depois = self.resumo_de_teste()
            self.assertEqual((depois["posto"], depois["nivel_titulo"]), (posto, nivel), nome)
            self.assertEqual(depois["insignias"], antes["insignias"])   # nem professor, nem «Honra e dignidade»
            self.assertEqual(depois["nivel_brasao"], antes["nivel_brasao"])   # a borda é do nível fechado, não do título
            with self.assertRaisesRegex(trabalho.Recusa, "já foi usado"):
                trabalho.colar_brasao(codigo, DIA)
        # um título menor, colado depois, não rebaixa
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "decisao", 16377), DIA)
        self.assertEqual((self.resumo_de_teste()["posto"], self.resumo_de_teste()["nivel_titulo"]), ("Mestre da jornada", 3))

    def test_brasao_titulo_nao_rebaixa_o_nivel_do_app(self):
        self.montar()
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "borda", 0, nivel="pleno"), DIA)
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "decisao", 16377), DIA)
        self.assertEqual(self.resumo_de_teste()["nivel_titulo"], 2)

    def test_brasao_titulo_de_mestre_dos_dados_nao_pula_a_regra(self):
        """O 16382 não dá a insígnia, o certificado nem o posto de Mestre: isso é só do BRASAO- regra 25."""
        self.montar()
        antes = self.resumo_de_teste()
        r = trabalho.colar_brasao(self.cogno.brasao(EMAIL, "decisao", 16382), DIA)
        self.assertEqual(r["mensagem"], "Título Mestre dos Dados! O Cogno confirmou. Aqui no app ele aparece com a insígnia "
                                        "Mestre dos Dados, que tem um código próprio.")
        depois = self.resumo_de_teste()
        for campo in ("posto", "nivel_titulo", "insignias", "certificados"):
            self.assertEqual(depois[campo], antes[campo], campo)
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "regra", trabalho.INSIGNIA_MESTRE), DIA)
        self.assertEqual(self.resumo_de_teste()["posto"], "Mestre dos Dados")
        self.assertTrue(self.resumo_de_teste()["certificados"][0]["mestre"])

    def test_brasao_titulo_junto_com_credito(self):
        self.montar()
        r = trabalho.colar_codigo(self.d, "Título: %s\nCrédito: %s" % (
            self.cogno.brasao(EMAIL, "decisao", 16378),
            self.cogno.credito(EMAIL, disciplina_teste.ID, "iniciante", "trabalho", 60)), self.cat, DIA)
        self.assertIn("título Aspirante Júnior", r["mensagem"])
        self.assertNotIn("insígnia", r["mensagem"])
        self.assertEqual(self.resumo_de_teste()["nivel_titulo"], 1)

    def test_brasao_titulo_trava_o_email(self):
        self.montar()
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "decisao", 16377), DIA)
        with self.assertRaisesRegex(trabalho.Recusa, "já colou"):
            trabalho.cadastrar("Ana Souza", "outra@email.com")

    def test_fragmentos_do_pergaminho(self):
        """O BRASAO- regra 29 a 32: os fragmentos 1 a 4 do Pergaminho. Nao sao insignias e nao dao moedas."""
        self.montar()
        pasta = lambda i: self.raiz if i == disciplina_teste.ID else self.raiz / "nada"  # noqa: E731
        antes = trabalho.resumo(self.cat, pasta, DIA)
        self.assertEqual([f["revelado"] for f in antes["pergaminho"]], [False] * 4)
        self.assertEqual([f["nome"] for f in antes["pergaminho"]], ["Os Sete Selos", "", "", ""])
        um = self.cogno.brasao(EMAIL, "regra", 29, frase="O primeiro selo caiu.")
        r = trabalho.colar_brasao(um, DIA)
        self.assertEqual(r["mensagem"], "Fragmento 1 do Pergaminho, Os Sete Selos, revelado! O Cogno confirmou.")
        with self.assertRaisesRegex(trabalho.Recusa, "já foi usado"):
            trabalho.colar_brasao(um, DIA)
        r = trabalho.colar_codigo(self.d, self.cogno.brasao(EMAIL, "regra", 31), self.cat, DIA)
        self.assertEqual(r["mensagem"], "Fragmento 3 do Pergaminho revelado! O Cogno confirmou.")
        depois = trabalho.resumo(self.cat, pasta, DIA)
        self.assertEqual([f["revelado"] for f in depois["pergaminho"]], [True, False, True, False])
        # nem insignia nem moedas: a lista, a contagem e o saldo ficam iguais
        self.assertEqual(depois["insignias"], antes["insignias"])
        self.assertEqual((depois["total"], depois["liga"]), (antes["total"], antes["liga"]))
        for v in (30, 32):
            trabalho.colar_brasao(self.cogno.brasao(EMAIL, "regra", v), DIA)
        fim = trabalho.resumo(self.cat, pasta, DIA)
        self.assertTrue(all(f["revelado"] for f in fim["pergaminho"]))
        self.assertEqual((fim["insignias"], fim["total"]), (antes["insignias"], antes["total"]))
        # a regra das redes (pelo menos 40%) nao muda
        base = [i for i in fim["insignias"] if i["grupo"] not in ("professor", "jornadas")]
        self.assertGreaterEqual(sum(i["grupo"] == "redes" for i in base) / len(base), 0.4)
        self.assertFalse({29, 30, 31, 32} & ({i[4] for i in trabalho.INSIGNIAS} | set(trabalho._SO_COGNO)))

    def test_insignia_10_e_disciplina_dominada(self):
        """A 10 (id mestre) e a Disciplina dominada: so o nome mudou. Mestre dos Dados e o titulo, a 25."""
        self.assertEqual([i for i in trabalho.INSIGNIAS if i[4] == 10],
                         [("mestre", "Disciplina dominada", "Fechou os 4 níveis de uma disciplina.", "resiliencia", 10)])
        r = trabalho.colar_brasao(self.cogno.brasao(EMAIL, "regra", 10), DIA)
        self.assertEqual(r["mensagem"], "Insígnia Disciplina dominada! O Cogno confirmou.")
        self.assertEqual(trabalho._NOME_INSIGNIA[25][1], "Mestre dos Dados")

    def test_chave_com_etapa_antes_do_codigo_e_brasao(self):
        trabalho.cadastrar("Ana Souza", EMAIL, indicado=trabalho.codigo_heroi("bia@email.com"), brasao={"emblema": 7, "cor": 1})
        antes = DIA - dt.timedelta(days=4)
        self.conferir(antes, e="1")  # sem codigo ainda: registra, e vale quando o codigo entrar
        trabalho.colar_codigo(self.d, self.abrir("iniciante"), self.cat, DIA)
        r = trabalho.chave(self.d, self.raiz, DIA)
        lida = trabalho.ler_chave(r["chave"])
        self.assertEqual((lida["base"], lida["etapas"]), (antes.date().isoformat(), [antes.date().isoformat(), None, None]))
        self.assertEqual((lida["indicado"], lida["brasao"]), (trabalho.codigo_heroi("bia@email.com"), {"emblema": 7, "cor": 1}))
        self.assertEqual(self.cogno.avaliar(r["chave"], EMAIL)["por_nivel"]["iniciante"], 20)


class Repositorio(Ambiente):
    def test_le_os_chamados_do_repo(self):
        ch = trabalho.chamados_do_repo(self.raiz)
        self.assertEqual(list(ch), list(trabalho.CHAMADOS))
        self.assertEqual((ch["p2"]["de"], ch["p2"]["dicas"]), ("Rui, da logística", 3))
        self.assertEqual(ch["p2"]["titulo"], "Cliente comprando rápido demais")

    def test_ultima_linha(self):
        saida = b"\x1b[1mConferindo\x1b[0m...\r\n\x1b[31mFalta a etapa 2: o arquivo feito/2 n\xc3\xa3o existe.\x1b[0m\r\nmake: *** [Makefile:5: conferir] Error 1\r\n"
        self.assertEqual(trabalho.ultima_linha(saida), "Falta a etapa 2: o arquivo feito/2 não existe.")

    def test_catalogo_recusa_avaliacao_errada(self):
        for ruim in ({"etapas": []}, {"etapas": [{"e": "x", "titulo": "a"}]}, {"etapas": [{"e": "1"}]},
                     {"etapas": [{"e": "1", "titulo": "a"}, {"e": "1", "titulo": "b"}]},
                     {"etapas": [{"e": "1", "titulo": "a", "roteiro": "../fora.md"}]}):
            with self.assertRaises(ValueError, msg=ruim):
                disciplinas._validar_avaliacao({"id": "x", "avaliacao": ruim})

    def test_etapa_com_insignia_no_catalogo_de_verdade(self):
        """Em Primeiros passos, a etapa 1 (instalar a Jornada na propria maquina) da a Base propria (27)."""
        os.environ.pop("JORNADA_CATALOGO")
        cat = disciplinas.carregar_catalogo()
        pp = disciplinas.buscar(cat, "jornada_primeiros_passos")["avaliacao"]["etapas"]
        self.assertEqual((len(pp), pp[0]["e"], pp[0].get("insignia")), (5, "1", "base_propria"))
        numero = {i: num for i, _, _, _, num in trabalho.INSIGNIAS}
        self.assertEqual(numero["base_propria"], 27)
        usadas = {e["insignia"] for d in cat["disciplinas"] for e in (d.get("avaliacao") or {}).get("etapas", []) if e.get("insignia")}
        self.assertLessEqual(usadas, set(numero))

    def test_jornadas_no_catalogo_de_verdade(self):
        """Fundamentos, as 6 jornadas de carreira (cada uma com o seu badge, 20 a 24 e 26) e os outros laboratorios."""
        os.environ.pop("JORNADA_CATALOGO")
        cat = disciplinas.carregar_catalogo()
        ids = [t["id"] for t in cat["trilhas"]]
        self.assertEqual(ids, ["fundamentos", "data_engineer", "analytics_engineer", "data_analyst", "data_scientist",
                               "machine_learning", "dbre", "laboratorios"])
        numero = {i: num for i, _, _, grupo, num in trabalho.INSIGNIAS if grupo == "jornadas"}
        self.assertEqual(sorted(numero.values()), [20, 21, 22, 23, 24, 26])
        self.assertEqual({t["insignia"] for t in cat["trilhas"] if t.get("insignia")}, set(numero))
        reais = {d["id"] for d in cat["disciplinas"]}
        self.assertFalse(reais & {e["id"] for e in cat["em_breve"]})
        de = next(t for t in cat["trilhas"] if t["id"] == "data_engineer")["disciplinas"]
        self.assertEqual((de[0], len(de)), ("jornada_dados", 14))
        # a DBRE so com as disciplinas que ja existem, nada em breve
        dbre = next(t for t in cat["trilhas"] if t["id"] == "dbre")["disciplinas"]
        self.assertEqual((len(dbre), set(dbre) <= reais), (5, True))

    def test_catalogo_recusa_jornada_errada(self):
        base = lambda: {"disciplinas": [{"id": "a"}, {"id": "b"}], "em_breve": [{"id": "c", "titulo": "C"}, {"id": "a", "titulo": "velha"}],  # noqa: E731
                        "trilhas": [{"id": "j", "titulo": "J", "disciplinas": ["a", "b", "c"]}]}
        cat = base()
        disciplinas._validar_jornadas(cat, {"a", "b"})
        self.assertEqual([e["id"] for e in cat["em_breve"]], ["c"])  # a disciplina que ja existe sai do em breve
        cat = base()
        cat["trilhas"][0]["disciplinas"].append("x")
        with self.assertRaises(ValueError):
            disciplinas._validar_jornadas(cat, {"a", "b"})  # disciplina que nao existe
        cat = base()
        cat["trilhas"][0]["disciplinas"].remove("b")
        with self.assertRaises(ValueError):
            disciplinas._validar_jornadas(cat, {"a", "b"})  # disciplina fora de todas as jornadas
        cat = base()
        cat["trilhas"][0]["disciplinas"].remove("b")
        cat["disciplinas"][1]["trilha"] = "j"  # o jeito antigo ainda vale
        disciplinas._validar_jornadas(cat, {"a", "b"})
        self.assertEqual(cat["trilhas"][0]["disciplinas"], ["a", "c", "b"])

    def test_nenhuma_disciplina_tem_o_numero_da_liga(self):
        """A disciplina 0 e a Liga (LIGA_ID): um credito de disciplina nunca pode cair na Liga, nem o contrario."""
        self.assertEqual(trabalho.LIGA_ID, 0)
        os.environ.pop("JORNADA_CATALOGO")
        cat = disciplinas.carregar_catalogo()
        ids = [d["id"] for d in cat["disciplinas"]] + [e["id"] for e in cat.get("em_breve", [])]
        self.assertGreater(len(ids), 10)
        self.assertNotIn(trabalho.LIGA_ID, {trabalho.codigo_disciplina(i) for i in ids})

    def test_disciplinas_com_entrega_no_catalogo_de_verdade(self):
        os.environ.pop("JORNADA_CATALOGO")
        cat = disciplinas.carregar_catalogo()
        com = {d["id"]: [e["e"] for e in d["avaliacao"]["etapas"]] for d in cat["disciplinas"] if d.get("avaliacao")}
        self.assertEqual(com["jornada_dados"], ["1", "2", "3", "4", "5", "6"])
        self.assertEqual(com["jornada_dados_modelagem"], ["3", "4", "6", "7", "9"])
        self.assertEqual(com["jornada_dados_modelagem_ds"], ["3", "4", "5", "6", "7", "8", "9", "10", "11"])
        self.assertEqual(com["jornada_dados_ml"], ["1", "2", "3", "4", "5", "6", "7", "8", "12", "13", "14"])
        self.assertEqual(com["jornada_dados_mlops"], ["1", "2", "3", "4", "5", "6", "7", "8", "9", "11", "12", "13"])
        self.assertEqual(com["jornada_dados_nosql"], ["2", "3", "4", "5", "9"])
        self.assertNotIn("jornada_dados_sql", com)
        # na Modelagem DS, 5, 6 e 7 ficam como extra (opcionais): a lista so cresceu no fim
        mds = disciplinas.buscar(cat, "jornada_dados_modelagem_ds")["avaliacao"]["etapas"]
        self.assertEqual([e["e"] for e in mds if e.get("extra")], ["5", "6", "7"])


class Http(Ambiente):
    """Pelo servidor, como a página faz: só registra para quem se cadastrou."""

    def setUp(self):
        super().setUp()
        self.srv = servidor.criar(0)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.addCleanup(self.srv.central.fechar_todas)

    def pedir(self, metodo, caminho, corpo=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=10)
        c.request(metodo, caminho, json.dumps(corpo) if corpo is not None else None,
                  {"Cookie": "%s=%s" % (servidor.COOKIE, self.srv.token)})
        r = c.getresponse()
        dados = json.loads(r.read() or b"{}")
        c.close()
        return r.status, dados

    def rodar(self, alvo, **parametros):
        st, s = self.pedir("POST", "/api/sessoes", {"tipo": "comando", "disciplina": disciplina_teste.ID, "alvo": alvo, "parametros": parametros})
        if st != 201:
            return st, s
        for _ in range(200):
            sessao = self.srv.central._sessoes[s["id"]]
            if not sessao.viva:
                return sessao.codigo, sessao.historico.decode()
            time.sleep(0.03)
        self.fail("o comando nao terminou")

    def test_texto_grande_demais_e_recusado_e_nada_entra(self):
        self.assertEqual(self.pedir("POST", "/api/trabalho/cadastro", {"nome": "Ana Souza", "email": EMAIL})[0], 200)
        credito = self.cogno.credito(EMAIL, disciplina_teste.ID, "iniciante", "extra", 15)
        grande = credito + " " * (servidor.CODIGO_MAX - len(credito) + 1)
        for caminho in ("/api/trabalho/%s/codigo" % disciplina_teste.ID, "/api/trabalho/liga/codigo", "/api/trabalho/insignia"):
            st, r = self.pedir("POST", caminho, {"codigo": grande})
            self.assertEqual((st, r.get("erro")), (409, "A mensagem é grande demais. Copie só a mensagem do Cogno com os códigos."), caminho)
        self.assertEqual(trabalho._ler()["disciplinas"], {})
        st, r = self.pedir("POST", "/api/trabalho/%s/codigo" % disciplina_teste.ID, {"codigo": grande[:-1]})
        self.assertEqual((st, r["tipo"]), (200, "credito"))

    def test_sem_cadastro_nada_muda(self):
        self.assertEqual(self.rodar("conferir", e="1")[0], 2)
        self.assertEqual(self.rodar("cenario", c="j1")[0], 0)
        self.assertEqual(self.rodar("dica", c="j1")[0], 0)
        self.assertFalse((caminhos.config() / "trabalho.json").exists())
        self.assertIsNone(self.pedir("GET", "/api/inicio")[1]["aluno"])

    def test_caminho_pelo_servidor(self):
        st, r = self.pedir("POST", "/api/trabalho/cadastro", {"nome": "A", "email": EMAIL})
        self.assertEqual((st, r["campo"]), (409, "nome"))
        self.assertEqual(self.pedir("POST", "/api/trabalho/cadastro", {"nome": "Ana Souza", "email": EMAIL})[0], 200)
        st, r = self.pedir("POST", "/api/trabalho/%s/codigo" % disciplina_teste.ID, {"codigo": self.cogno.abertura(EMAIL, disciplina_teste.ID, "iniciante", PRAZO)})
        self.assertEqual((st, r["tipo"], r["painel"]["proximo"]["acao"]), (200, "abertura", "etapa"))
        self.assertEqual(self.rodar("conferir", e="1")[0], 2)
        (self.raiz / "feito").mkdir()
        (self.raiz / "feito" / "1").write_text("ok")
        self.assertEqual(self.rodar("conferir", e="1")[0], 0)
        st, p = self.pedir("GET", "/api/trabalho/%s" % disciplina_teste.ID)
        e1 = p["etapas"][0]
        self.assertEqual((e1["tentativas"], e1["moedas"], p["saldo"], p["a_confirmar"]), (2, 20, 0, 20))
        self.assertEqual(e1["mensagem"], "Etapa 1 certa.")
        st, r = self.rodar("cenario", c="j1")
        self.assertEqual((st, "trancado" in r["erro"]), (409, True))
        self.pedir("POST", "/api/trabalho/%s/codigo" % disciplina_teste.ID, {"codigo": self.cogno.abertura(EMAIL, disciplina_teste.ID, "junior", PRAZO)})
        self.assertEqual(self.rodar("cenario", c="j1")[0], 0)
        st, r = self.rodar("dica", c="j1")
        self.assertEqual((st, r.get("trabalho_dica")), (409, "j1"))
        st, r = self.pedir("POST", "/api/trabalho/%s/dica" % disciplina_teste.ID, {"c": "j1"})
        self.assertEqual((st, r["n"], r["custo"]), (200, 1, 0))
        st, r = self.pedir("POST", "/api/trabalho/%s/dica" % disciplina_teste.ID, {"c": "j1"})
        self.assertEqual((st, r["confirmar"]["custo"]), (409, 4))
        (self.raiz / "solucao").mkdir()
        (self.raiz / "solucao" / "j1").write_text("ok")
        self.assertEqual(self.rodar("conferir", c="j1")[0], 0)
        st, p = self.pedir("GET", "/api/trabalho/%s" % disciplina_teste.ID)
        self.assertEqual((p["chamados"][0]["estado"], p["chamados"][0]["moedas"], p["a_confirmar"]), ("resolvido", 40, 60))
        st, k = self.pedir("GET", "/api/trabalho/%s/chave" % disciplina_teste.ID)
        a = self.cogno.creditar(k["chave"], EMAIL)
        self.assertEqual(a["total"], 60)
        for cred in a["creditos"]:
            self.assertEqual(self.pedir("POST", "/api/trabalho/%s/codigo" % disciplina_teste.ID, {"codigo": cred})[0], 200)
        st, g = self.pedir("GET", "/api/trabalho")
        self.assertEqual((g["total"], g["a_confirmar"], g["disciplinas"][0]["id"]), (60, 0, disciplina_teste.ID))
        self.assertEqual({i["id"] for i in g["insignias"] if i["ganhou"]}, set())  # um chamado so nao fecha nivel
        st, x = self.pedir("POST", "/api/trabalho/insignia", {"codigo": self.cogno.brasao(EMAIL, "regra", 16)})
        self.assertEqual((st, x["mensagem"]), (200, "Insígnia Instagram! O Cogno confirmou."))
        self.assertIn("instagram", {i["id"] for i in x["resumo"]["insignias"] if i["ganhou"]})
        st, b = self.pedir("POST", "/api/trabalho/brasao", {"brasao": {"emblema": 3, "cor": 5}})
        self.assertEqual((st, b["aluno"]["brasao"]), (200, {"emblema": 3, "cor": 5}))
        self.assertEqual(self.pedir("POST", "/api/trabalho/brasao", {"brasao": {"emblema": 9, "cor": 0}})[0], 409)

    def test_credito_da_liga_pelo_servidor(self):
        self.pedir("POST", "/api/trabalho/cadastro", {"nome": "Ana Souza", "email": EMAIL})
        st, r = self.pedir("POST", "/api/trabalho/liga/codigo", {"codigo": self.cogno.credito(EMAIL, None, "iniciante", "extra", 15)})
        self.assertEqual((st, r["mensagem"], r["resumo"]["total"], r["resumo"]["liga"]["saldo"]), (200, "Crédito da Liga de 🪙 15 tokens de conhecimento somado.", 15, 15))
        st, r = self.pedir("POST", "/api/trabalho/%s/codigo" % disciplina_teste.ID, {"codigo": self.cogno.credito(EMAIL, None, "iniciante", "extra", 10)})
        self.assertEqual((st, r["mensagem"], r["painel"]["saldo"]), (200, "Crédito da Liga de 🪙 10 tokens de conhecimento somado.", 0))
        st, r = self.pedir("POST", "/api/trabalho/liga/codigo", {"codigo": self.cogno.credito(EMAIL, disciplina_teste.ID, "junior", "extra", 10)})
        self.assertEqual(st, 409)
        self.assertIn("Abra o Meu trabalho", r["erro"])
        st, g = self.pedir("GET", "/api/trabalho")
        self.assertEqual((g["total"], g["liga"]["saldo"], g["disciplinas"][0]["saldo"]), (25, 25, 0))

    def test_mensagem_longa_pelo_servidor(self):
        self.pedir("POST", "/api/trabalho/cadastro", {"nome": "Ana Souza", "email": EMAIL})
        antes = "Boas-vindas à Liga! " * 60   # mais de 1000 letras antes do código
        for caminho, codigo in (("/api/trabalho/%s/codigo" % disciplina_teste.ID, self.cogno.abertura(EMAIL, disciplina_teste.ID, "iniciante", PRAZO)),
                                ("/api/trabalho/liga/codigo", self.cogno.credito(EMAIL, None, "iniciante", "extra", 15)),
                                ("/api/trabalho/insignia", self.cogno.brasao(EMAIL, "regra", 16))):
            st, r = self.pedir("POST", caminho, {"codigo": antes + codigo + " " + "Até! " * 500})
            self.assertEqual(st, 200, (caminho, r))

    def test_disciplina_sem_entrega(self):
        (caminhos.pasta() / "jornada_dados_sql").mkdir()
        self.assertEqual(self.pedir("GET", "/api/trabalho/jornada_dados_sql")[0], 404)



class CertificadoDeAluno(unittest.TestCase):
    """O CERT- versao 2: o certificado de aluno, que sai do cadastro no site, e os titulos que o Cogno sobe."""

    VETORES = (("ana.souza@email.com", 0, 4, "2026-12-17", "CERT-F5VBE7-8200-02QH-SB0"),
               ("bruno.lima@email.com", 0, 2, "2027-04-12", "CERT-7GC25T-8100-03MG-Q60"),
               ("ana.souza@email.com", 3, 4, "2027-05-02", "CERT-F5VBE7-8E00-03SQ-NWM"))

    def test_vetores(self):
        for email, titulo, faixa, dia, esperado in self.VETORES:
            self.assertEqual(trabalho.token_aluno(email, titulo, faixa, dia), esperado)
            self.assertEqual(cogno_teste.certificado_titulo(email, titulo, faixa, dia), esperado)  # o Cogno refaz igual

    def test_le_de_volta_a_versao_2(self):
        for email, titulo, faixa, dia, tok in self.VETORES:
            esperado = {"tipo": "titulo", "heroi": trabalho.codigo_heroi(email), "titulo": titulo,
                        "nome_titulo": trabalho.TITULOS[titulo], "faixa": faixa, "dia": dia}
            self.assertEqual(trabalho.ler_certificado(tok), esperado)
            self.assertEqual(trabalho.ler_certificado(" " + tok.lower().replace("-", " ")), esperado)
            self.assertEqual(cogno_teste.ler_certificado(tok), esperado)
        self.assertEqual(trabalho.ler_certificado(self.VETORES[2][4])["nome_titulo"], "Pleno")
        for titulo, faixa in itertools.product(range(len(trabalho.TITULOS)), range(len(trabalho.FAIXAS))):
            lido = trabalho.ler_certificado(trabalho.token_aluno(EMAIL, titulo, faixa, "2027-01-31"))
            self.assertEqual((lido["titulo"], lido["faixa"], lido["dia"]), (titulo, faixa, "2027-01-31"))

    def test_versao_1_nao_muda(self):
        tok = trabalho.token_certificado("ana.souza@email.com", "jornada_primeiros_passos", "2026-12-17")
        self.assertEqual(tok, "CERT-F5VBE7-67XJ-G2QH-HK8")
        self.assertEqual(trabalho.ler_certificado(tok), {
            "tipo": "disciplina", "heroi": "LIGA-F5VBE7", "disciplina": trabalho.codigo_disciplina("jornada_primeiros_passos"),
            "mestre": False, "dia": "2026-12-17"})
        self.assertEqual(cogno_teste.ler_certificado(tok, ["jornada_primeiros_passos"]),
                         {"heroi": "LIGA-F5VBE7", "disciplina": "jornada_primeiros_passos", "dia": "2026-12-17"})

    def test_reservado_titulo_ou_versao_que_nao_conhece(self):
        """Reservado diferente de 0, titulo fora da lista ou versao de 3 a 7: e de uma versao mais nova."""
        dia = "2026-12-17"
        casos = {"reservado 1": trabalho._token_cert(EMAIL, 2, 1, dia),
                 "reservado alto": trabalho._token_cert(EMAIL, 2, (4 << 12) | 0x800, dia),
                 "titulo 7": trabalho._token_cert(EMAIL, 2, 7 << 15, dia),
                 "titulo 31": trabalho._token_cert(EMAIL, 2, 31 << 15, dia)}
        casos.update(("versao %d" % v, trabalho._token_cert(EMAIL, v, 0, dia)) for v in range(3, 8))
        for nome, tok in casos.items():
            with self.subTest(nome):
                with self.assertRaises(trabalho.Recusa) as e:
                    trabalho.ler_certificado(tok)
                self.assertIn("versão mais nova", e.exception.mensagem)
                with self.assertRaises(ValueError):
                    cogno_teste.ler_certificado(tok)
        for titulo, faixa in ((7, 0), (0, 8), (-1, 0)):
            with self.assertRaises(ValueError):
                trabalho.token_aluno(EMAIL, titulo, faixa, dia)

    def test_uma_letra_trocada_nao_confere(self):
        for tok in [v[4] for v in self.VETORES]:
            self.assertEqual(trabalho.ler_certificado(tok)["tipo"], "titulo")   # o certo confere; trocado, nao
            for i, ch in enumerate(tok):
                if i < 5 or ch == "-":
                    continue
                trocado = tok[:i] + ("A" if ch != "A" else "B") + tok[i + 1:]
                with self.subTest(trocado):
                    with self.assertRaises(trabalho.Recusa):
                        trabalho.ler_certificado(trocado)
                    with self.assertRaises(ValueError):
                        cogno_teste.ler_certificado(trocado)


class Site(Ambiente):
    """O site da Jornada (python3 -m jornada.site): a vitrine so de leitura, no nivel maximo."""

    def gerar(self):
        from jornada import site
        saida = Path(self._tmp.name) / "site"
        site.gerar(saida, Path(os.environ["JORNADA_HOME"]))
        return saida

    def test_site_mostra_tudo_concluido_sem_email_nem_pasta(self):
        trabalho.cadastrar("Ana Souza", EMAIL)
        trabalho.colar_codigo(None, self.cogno.credito(EMAIL, None, "iniciante", "extra", 15), self.cat)  # nao vai para o site
        saida = self.gerar()
        html = (saida / "index.html").read_text(encoding="utf-8")
        self.assertIn("window.JORNADA_SITE", html)
        self.assertNotIn('src="/', html)      # caminhos relativos: o site pode morar numa subpasta
        self.assertNotIn('href="/', html)
        for f in saida.rglob("*.json"):
            texto = f.read_text(encoding="utf-8")
            self.assertNotIn(EMAIL, texto, f)
            self.assertNotIn(self._tmp.name, texto, f)
        dados = saida / "dados"
        inicio = json.loads((dados / "inicio.json").read_text(encoding="utf-8"))
        self.assertEqual(inicio["aluno"]["nome"], "Ana Souza")
        self.assertNotIn("email", inicio["aluno"])
        self.assertEqual(inicio["aluno"]["codigo"], trabalho.codigo_heroi(EMAIL))
        d = next(x for x in inicio["disciplinas"] if x["id"] == disciplina_teste.ID)
        self.assertEqual(d["caminho"], "~/jornada/" + disciplina_teste.ID)
        self.assertIn("trilha/2/README.md", inicio["progresso"][disciplina_teste.ID]["concluidas"])
        doc = json.loads((dados / "doc" / disciplina_teste.ID / "trilha/2/README.md.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["tipo"], "markdown")
        self.assertTrue((dados / "doc" / disciplina_teste.ID / "trilha.json").is_file())   # a pasta tambem abre
        r = json.loads((dados / "trabalho.json").read_text(encoding="utf-8"))
        self.assertNotIn("email", r["aluno"])
        self.assertTrue(all(i["ganhou"] for i in r["insignias"] if not i.get("em_breve")))   # so a Bilingue (ainda nao aberta) fica de fora
        self.assertIn("mestre_dados", {i["id"] for i in r["insignias"]})
        self.assertEqual(r["nivel_brasao"], 3)
        self.assertTrue(all(n["estado"] == "feito" for i in r["disciplinas"] for n in i["niveis"]))
        # o total do Mestre vem da lista fixa (mestre_cursos.json) e nunca encolhe (>= 62.105): com os 23 da
        # Fase 3 liberados no catalogo, o Mapa nao tem mais "em breve"; com os 3 cursos da Jornada DBRE, o total e 67.940
        em_breve = sum(b["valor"] for b in r["em_breve_mestre"])
        self.assertEqual(em_breve, 0)
        self.assertEqual(r["total"], 67940)
        self.assertGreaterEqual(r["total"], 62105)
        self.assertEqual(r["liga"], {"saldo": 0, "creditos": []})
        self.assertEqual(sorted(r["missoes"]["feitas"]), sorted(trabalho.MISSOES))
        self.assertEqual([f["revelado"] for f in r["pergaminho"]], [False] * 4)   # o Pergaminho e o do Mestre, nada forcado

    def test_site_do_arquivo_publico_do_mestre_nao_leva_email(self):
        from jornada import site
        trabalho.cadastrar("Ana Souza", EMAIL)
        trabalho.colar_brasao(self.cogno.brasao(EMAIL, "regra", 29), DIA)
        mestre = site.exportar_mestre()
        self.assertNotIn(EMAIL, json.dumps(mestre))
        self.assertEqual(mestre["aluno"]["codigo"], trabalho.codigo_heroi(EMAIL))
        # outra maquina, sem cadastro nenhum: so o arquivo publico
        cfg = os.environ["JORNADA_CONFIG"]
        os.environ["JORNADA_CONFIG"] = str(Path(self._tmp.name) / "outra")
        saida = Path(self._tmp.name) / "site"
        site.gerar(saida, Path(os.environ["JORNADA_HOME"]), json.loads(json.dumps(mestre)))
        self.assertEqual(os.environ["JORNADA_CONFIG"], str(Path(self._tmp.name) / "outra"))   # volta como estava
        self.assertFalse((Path(self._tmp.name) / "outra").exists())                          # e nao escreve la
        os.environ["JORNADA_CONFIG"] = cfg
        inicio = json.loads((saida / "dados" / "inicio.json").read_text(encoding="utf-8"))
        self.assertEqual(inicio["aluno"], mestre["aluno"])
        for f in (saida / "dados").glob("*.json"):
            texto = f.read_text(encoding="utf-8")
            self.assertNotIn(site.FICTICIO, texto, f)
            self.assertNotIn(trabalho.codigo_heroi(site.FICTICIO), texto, f)
        r = json.loads((saida / "dados" / "trabalho.json").read_text(encoding="utf-8"))
        self.assertEqual(r["aluno"]["codigo"], trabalho.codigo_heroi(EMAIL))
        self.assertTrue(all(i["ganhou"] for i in r["insignias"] if not i.get("em_breve")))   # so a Bilingue (ainda nao aberta) fica de fora
        self.assertEqual([f["revelado"] for f in r["pergaminho"]], [True, False, False, False])

    def test_jornada_instalada_nunca_esta_em_modo_site(self):
        # quem instala comeca como aluno novo: o modo site so existe na pagina que o gerador escreve
        self.assertNotIn("JORNADA_SITE", (caminhos.WEB / "index.html").read_text(encoding="utf-8"))

    def test_site_sem_cadastro_nao_gera(self):
        with self.assertRaises(SystemExit):
            self.gerar()

if __name__ == "__main__":
    unittest.main()
