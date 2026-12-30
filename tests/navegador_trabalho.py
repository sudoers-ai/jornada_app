"""O aluno do MBA, num navegador de verdade: cadastro com brasão, código, etapas, chamado com dicas, a chave e os créditos.

    python tests/navegador_trabalho.py [pasta para as fotos]

Sobe a Jornada aqui mesmo, com pastas temporárias e a disciplina de mentira
(tests/disciplina_teste.py), que não precisa de Docker. No fim, o Cogno de
teste lê a chave, chega às mesmas moedas que a tela calculou e devolve os créditos.
Precisa do Playwright e do Chrome.
"""
import re
import datetime as dt
import difflib
import http.server
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import quote, quote_plus

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))

from playwright.sync_api import expect, sync_playwright  # noqa: E402

import cogno_teste  # noqa: E402
import disciplina_teste  # noqa: E402

EMAIL = "ana.souza@email.com"
SHORT = {"id": "CurtoEtapa02", "titulo": "Por que a primeira consulta devolve tudo?", "curto": True}
APOIO = {"id": "CurtoJoin001", "titulo": "Por que o JOIN duplica linhas?", "curto": True}
ARTIGO = {"id": "0123456789ab", "titulo": "Chaves e junções, sem mistério", "url": "https://medium.com/@alguem/chaves-0123456789ab"}
VIDEOS = {"versao": 1, "ramo": "teste", "canal": "@Canal", "cursos": {
    "liga_teste": {"etapas": {"2": {"videos": [SHORT, {"id": "LongoEtapa02", "titulo": "Aula longa que não aparece", "curto": False}]}},
                   "chamados": {"j1": {"videos": [APOIO], "artigos": [ARTIGO]}}},
    "jornada_dados_modelagem": {"chamados": {"j1": {"videos": [APOIO]}}},
    "jornada_dados_ingestao": {"chamados": {"j1": {"videos": [APOIO], "artigos": [ARTIGO]}}}}}


def main(fotos=None):
    tmp = Path(tempfile.mkdtemp(prefix="jornada-trabalho-"))
    os.environ["JORNADA_HOME"] = str(tmp / "casa")
    os.environ["JORNADA_CONFIG"] = str(tmp / "cfg")
    from jornada import caminhos, servidor, trabalho
    os.environ["JORNADA_CATALOGO"] = str(disciplina_teste.catalogo(caminhos.CATALOGO, tmp / "catalogo.json"))
    raiz = disciplina_teste.criar(tmp / "casa")
    # os videos do roteiro e a dica de apoio: um videos.json inventado (os titulos fingem vir do catalogo do canal)
    os.environ["JORNADA_VIDEOS"] = str(tmp / "videos.json")
    (tmp / "videos.json").write_text(json.dumps(VIDEOS, ensure_ascii=False), encoding="utf-8")
    srv = servidor.criar(0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/?t=%s" % (srv.server_address[1], srv.token)
    cogno = cogno_teste.Cogno()
    prazo = dt.date.today() + dt.timedelta(days=30)
    pasta = Path(fotos) if fotos else None
    if pasta:
        pasta.mkdir(parents=True, exist_ok=True)
    n = [0]

    def foto(pg, nome, full=False):
        n[0] += 1
        if pasta:
            pg.screenshot(path=str(pasta / ("%02d-%s.png" % (n[0], nome))), full_page=full)
        print("ok ", nome)

    def recorte(pg, sel, nome, celular=False):
        """A foto so do pedaco da tela (o do app rola por dentro); celular=True estreita a janela para 390 de largura."""
        aberta = False
        if celular:
            pg.set_viewport_size({"width": 390, "height": 844})
            aberta = pg.locator("#j-alternar-bancada").get_attribute("aria-pressed") == "true"
            if aberta:
                pg.locator("#j-alternar-bancada").click()   # no celular a bancada cobre a tela: fecha so para a foto
        pg.evaluate("document.getElementById('j-recados').replaceChildren()")   # sem os avisos por cima da foto
        pg.wait_for_timeout(300)
        n[0] += 1
        if pasta:
            pg.locator(sel).first.screenshot(path=str(pasta / ("%02d-%s.png" % (n[0], nome))))
        print("ok ", nome)
        if celular:
            pg.set_viewport_size({"width": 1440, "height": 900})
            if aberta:
                pg.locator("#j-alternar-bancada").click()
            pg.wait_for_timeout(200)

    def criar(rel):
        (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
        (raiz / rel).write_text("ok")

    import shutil

    def instalar_vazio(cid):   # instala um curso do catalogo so com a pasta (sem cenarios): niveis de carreira com 0 chamados
        (raiz.parent / cid).mkdir(parents=True, exist_ok=True)

    def remover_curso(cid):
        shutil.rmtree(raiz.parent / cid, ignore_errors=True)

    with sync_playwright() as p:
        nav = p.chromium.launch(channel="chrome", headless=True)
        pg = nav.new_page(viewport={"width": 1440, "height": 900})
        pg.set_default_timeout(20000)
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        pg.goto(url, wait_until="domcontentloaded")
        # o tutorial abre sozinho na primeira vez
        expect(pg.locator(".apresentacao h2")).to_have_text("A Liga Sudoers precisa de você")
        pg.wait_for_timeout(700)
        foto(pg, "tutorial-1")
        pg.get_by_role("button", name="Começar o tutorial ▶").click()
        foto(pg, "tutorial-2")
        for i in range(5):
            pg.get_by_role("button", name="Próximo ▶").click()
            pg.wait_for_timeout(300)
            foto(pg, "tutorial-%d" % (i + 3))

        # quem e da Liga (Os escolhidos) vai direto ao cadastro
        pg.get_by_role("button", name="Sou da Liga (Os escolhidos) ▶").click()
        expect(pg.locator(".apresentacao h2")).to_have_text("Quem é você?")
        pg.fill("#j-nome", "Ana Souza")
        pg.fill("#j-email", "ana@")
        pg.get_by_role("button", name="Salvar e continuar ▶").click()
        expect(pg.locator(".campo-erro:visible")).to_contain_text("não parece completo")
        foto(pg, "cadastro-com-erro")
        pg.fill("#j-email", EMAIL)
        pg.get_by_role("button", name="Camadas").click()
        pg.get_by_role("button", name="Ciano").click()
        expect(pg.get_by_role("button", name="Camadas")).to_have_attribute("aria-pressed", "true")
        foto(pg, "cadastro-brasao")
        pg.get_by_role("button", name="Salvar e continuar ▶").click()
        expect(pg.locator(".apresentacao h2")).to_have_text("O código de abertura")
        pg.get_by_role("button", name="Próximo ▶").click()
        # o Cogno so confere e confirma moedas: a nota nao e dele
        expect(pg.locator(".apresentacao .lista-passos")).to_contain_text(
            "Cole a chave no grupo da Liga ou, se preferir, no privado do Cogno. Ele pode fazer uma pergunta sobre o que você fez, que no grupo "
            "vale o dobro. Depois confere e responde com o crédito dos seus tokens. Com o nível completo, o código do próximo chega no seu privado.")
        pg.get_by_role("button", name="Começar ▶").click()
        # Ajude-nos a evoluir: o convite no fim da tela inicial e o link no rodape levam aos jeitos de ajudar e ao padrao
        expect(pg.locator(".ev-chamada")).to_contain_text("Ajude-nos a evoluir")
        pg.get_by_role("link", name="Ajude-nos a evoluir", exact=True).click()
        expect(pg.locator(".evoluir h1")).to_have_text("Ajude-nos a evoluir")
        expect(pg.locator(".ev-jeitos > li")).to_have_count(6)
        expect(pg.locator(".ev-principios > li")).to_have_count(7)
        expect(pg.locator(".ev-repo-app a", has_text="Abrir issue")).to_have_attribute("href", "https://github.com/sudoers-ai/jornada_app/issues/new")
        pg.get_by_role("button", name="Ver o padrão ▾").click()
        expect(pg.locator("#ev-padrao")).to_be_in_viewport()
        foto(pg, "evoluir")
        pg.locator("#j-voltar").click()
        # so um credito da Liga, sem etapa nenhuma: o 🪙 do fim do caminho soma, mas a etapa Etapas nao acende
        # o Voltar leva ao inicio: so seguir depois que ele se desenhou (um endereco novo antes disso desenha a Liga duas vezes)
        pg.locator(".painel-aluno").wait_for()

        # As salas da Liga pedem o resumo (GET /api/trabalho) ao abrir, e a resposta chega com o aluno ja mexendo na tela.
        # Aqui a ordem e forcada: o primeiro pedido de cada visita e lido na hora e so e entregue quando o teste manda.
        resumo_re = re.compile(r"/api/trabalho$")
        presas = []

        def segurar_resumo(rota):
            if presas:
                rota.continue_()
            else:
                presas.append((rota, rota.fetch()))

        def abrir_segurando(sala):
            pg.goto(url.split("?")[0] + "#/")
            pg.locator(".painel-aluno").wait_for()
            presas.clear()
            pg.route(resumo_re, segurar_resumo)
            pg.goto(url.split("?")[0] + "#/liga/" + sala)
            for _ in range(200):
                if presas:
                    break
                pg.wait_for_timeout(50)
            assert presas, "a sala " + sala + " nao pediu o resumo"

        def entregar(**troca):
            rota, resposta = presas[0]
            if troca:
                rota.fulfill(response=resposta, json=dict(resposta.json(), **troca))
            else:
                rota.fulfill(response=resposta)
            pg.unroute(resumo_re)

        # o resumo chega com o cursor dentro da caixa: a caixa nao pode ser trocada por outra, senao o que o aluno cola
        # se perde e o clique em Colar nao manda nada (no CI, o saldo ficava em 0)
        # sem crédito da Liga, a sala Missões não tem a seção: o primeiro se cola no campo de qualquer curso
        pg.goto(url.split("?")[0] + "#/liga/missoes")
        pg.locator(".missoes-caixa").wait_for()
        expect(pg.locator(".creditos-liga")).to_have_count(0)
        trabalho.colar_codigo(None, cogno.credito(EMAIL, None, "iniciante", "extra", 5))
        # a tela ainda tem o resumo sem o crédito: a seção entra quando o resumo novo chega
        abrir_segurando("missoes")
        expect(pg.locator(".creditos-liga")).to_have_count(0)
        entregar()
        expect(pg.locator(".creditos-liga")).to_contain_text("Já somados: 🪙 5 em 1 crédito.")
        credito = cogno.credito(EMAIL, None, "iniciante", "extra", 10)
        for sala, secao, campo, texto in (("missoes", ".creditos-liga", "#j-codigo", credito),
                                          ("identidade", ".secao-brasao", ".campo-brasao", "BRASAO-colado")):
            abrir_segurando(sala)
            pg.locator(secao + " " + campo).click()
            titulo_velho = pg.locator(secao + " h2").element_handle()
            entregar()
            pg.wait_for_function("el => !el.isConnected", arg=titulo_velho)   # o resto da secao se redesenhou
            pg.keyboard.insert_text(texto)
            expect(pg.locator(secao + " " + campo)).to_have_value(texto)
            pg.locator(secao + " " + campo).fill("")

        # o resumo lido antes do credito chega depois dele: o saldo nao volta para 0
        abrir_segurando("missoes")
        pg.locator(".creditos-liga #j-codigo").fill(credito)
        pg.locator(".creditos-liga").get_by_role("button", name="Colar", exact=True).click()
        expect(pg.locator("#j-moedas")).to_have_text("🪙 15")
        assert presas[0][1].json()["total"] == 5, "o resumo segurado tinha de ser o de antes do credito"
        entregar()
        pg.wait_for_timeout(1000)   # tempo para a tela tratar a resposta atrasada
        expect(pg.locator("#j-moedas")).to_have_text("🪙 15")

        # sem gravacao no meio, a resposta de um pedido velho que chega depois da de um novo tambem nao vale
        abrir_segurando("missoes")
        with pg.expect_response(resumo_re):
            pg.evaluate("location.hash = '#/liga/saga'")   # outra sala: um pedido novo, que responde antes
        entregar(total=999)
        pg.wait_for_timeout(1000)
        expect(pg.locator("#j-moedas")).to_have_text("🪙 15")
        pg.goto(url.split("?")[0] + "#/")
        pg.locator(".painel-aluno").wait_for()
        expect(pg.locator(".caminho-moedas li.final")).to_contain_text("15")
        expect(pg.locator(".caminho-moedas li", has_text="Etapas")).not_to_have_class(re.compile(r"\bfeito\b"))
        # a home abre no Mapa da Jornada: os capítulos viram abas (como os perfis) e mostram os mesmos cartões da trilha
        expect(pg.get_by_role("button", name="Mapa da Jornada")).to_have_attribute("aria-pressed", "true")
        expect(pg.locator(".home-visoes .mapa-jornadas .jornadas-aba")).to_have_count(5)
        expect(pg.locator(".home-visoes .mapa-ordem")).to_contain_text("os cursos abrem um por vez")
        # o capítulo 0 "O mundo comum": os gratuitos de Fundamentos, numerados, o Linux do zero (no ar) e "ver o obstáculo"
        pg.locator(".home-visoes .mapa-aba", has_text="O mundo comum").click()
        cap0 = pg.locator(".home-visoes .mapa-painel:visible")
        expect(cap0.locator(".jornada-texto h2")).to_have_text("O mundo comum")
        expect(cap0.locator(".mapa-cartao-env")).to_have_count(5)   # primeiros, sql, python, liga_teste e o linux (todos no ar)
        expect(cap0.locator(".mapa-cartao-num").first).to_have_text("1")
        expect(cap0.locator(".cartao:not(.em-breve) h3", has_text="Linux do zero")).to_have_count(1)
        expect(cap0.locator(".mapa-cartao-obst").first).to_have_attribute("href", "#/mapa/jornada_primeiros_passos")
        expect(cap0.locator(".mapa-cartao-comece")).to_have_text("▶ Comece aqui")
        # o capítulo 1 "O chamado": os cursos no ar ganham a linha com o nome de jornada
        pg.locator(".home-visoes .mapa-aba", has_text="O chamado").click()
        painel1 = pg.locator(".home-visoes .mapa-painel:visible")
        expect(painel1.locator(".mapa-cartao-jornada", has_text="O faturamento que não bate")).to_have_count(1)
        # a chamada do curso é a MESMA no Mapa e nos perfis: mesmos botões e etiquetas (fora a linha do nome de jornada)
        mcard = painel1.locator(".mapa-cartao-env", has=pg.locator(".id", has_text=re.compile(r"^jornada_dados_modelagem$"))).locator(".cartao")
        mapa_btns = mcard.locator(".pe a, .pe button").all_inner_texts()
        mapa_etqs = mcard.locator(".etiquetas .etiqueta").all_inner_texts()
        # um curso ainda não instalado mostra "até N tokens"
        expect(mcard.locator(".etiqueta.tokens")).to_contain_text("até")
        # trocar para a visao por perfis e conferir que o cartão do mesmo curso é idêntico
        pg.get_by_role("button", name="A Jornada por perfis").click()
        expect(pg.locator(".jornadas-aba")).to_have_count(8)
        pg.locator(".jornadas-aba", has_text="Data Engineer").click()
        pcard = pg.locator(".jornada-painel:visible .cartao", has=pg.locator(".id", has_text=re.compile(r"^jornada_dados_modelagem$"))).first
        assert pcard.locator(".pe a, .pe button").all_inner_texts() == mapa_btns, "botões diferentes entre Mapa e perfis"
        assert pcard.locator(".etiquetas .etiqueta").all_inner_texts() == mapa_etqs, "etiquetas diferentes entre Mapa e perfis"
        # entrar no Meu trabalho pelo cartao do curso
        pg.locator(".jornadas-aba", has_text="Fundamentos").click()
        pg.locator("#jornada-fundamentos .cartao .botao-2", has_text="Meu trabalho").first.click()
        # entrar numa disciplina pela tela inicial: a chuva de codigo, o nome dela se decifrando e o mergulho
        expect(pg.locator(".entrada-matrix")).to_be_attached()
        expect(pg.locator(".entrada-titulo span")).to_have_text("Liga de teste")
        expect(pg.locator(".entrada-carga")).to_contain_text("%")
        foto(pg, "entrada-matrix")
        pg.locator(".entrada-som").click()  # desliga o som e nao pula a entrada; a escolha fica guardada
        expect(pg.locator(".entrada-som")).to_have_attribute("aria-pressed", "true")
        expect(pg.locator(".entrada-matrix")).to_be_attached()
        expect(pg.locator(".entrada-matrix")).to_have_count(0, timeout=8000)  # de 3 a 5 s
        assert pg.evaluate("localStorage.getItem('jornada.som_entrada')") == "false"

        # o codigo de abertura do passo a passo
        expect(pg.locator(".proximo")).to_contain_text("ainda não abre nesta fase da Liga")
        foto(pg, "meu-trabalho-sem-codigo")
        pg.fill("#j-codigo", cogno.abertura("bia@email.com", disciplina_teste.ID, "iniciante", prazo))
        pg.get_by_role("button", name="Colar", exact=True).click()
        expect(pg.locator(".codigo-erro")).to_contain_text("outro e-mail")
        pg.fill("#j-codigo", cogno.abertura(EMAIL, disciplina_teste.ID, "iniciante", prazo))
        pg.get_by_role("button", name="Colar", exact=True).click()
        expect(pg.locator(".proximo")).to_contain_text("Faça a etapa 1")

        # errar nao custa; acertar paga
        pg.locator(".proximo .botao").click()
        expect(pg.locator(".resultado.erro")).to_contain_text("feito/1")
        foto(pg, "etapa-errada")
        criar("feito/1")
        pg.locator(".proximo .botao").click()
        expect(pg.locator(".resultado.ok")).to_contain_text("Etapa 1 certa")
        expect(pg.locator(".saldo strong")).to_have_text("🪙 0")  # so o Cogno confirma
        expect(pg.locator(".saldo-falta")).to_contain_text("20 a confirmar")
        expect(pg.locator(".como-confirmar")).to_contain_text("copie a sua chave")
        foto(pg, "a-confirmar")
        foto(pg, "etapa-certa")
        for e in ("2", "3"):
            criar("feito/" + e)
            pg.locator(".item", has_text="e=" + e).get_by_role("button", name="Conferir").click()
            expect(pg.locator(".resultado.ok")).to_contain_text("Etapa %s certa" % e)
        # a trilha 100%: a comemoracao abre sozinha, uma vez, com a imagem para baixar
        expect(pg.locator("dialog")).to_contain_text("Trilha 100% concluída")
        expect(pg.locator("dialog .trilha-imagem")).to_be_visible()
        expect(pg.locator("dialog").get_by_role("link", name="Baixar a imagem")).to_have_attribute("href", re.compile("^data:image/png"))
        foto(pg, "trilha-100")
        pg.locator("dialog").get_by_role("button", name="Continuar").click()
        expect(pg.locator(".trilha-100-faixa")).to_contain_text("Trilha 100% concluída")
        expect(pg.locator(".proximo")).to_contain_text("código de abertura do Júnior")

        # o Junior e o primeiro chamado
        pg.fill("#j-codigo", cogno.abertura(EMAIL, disciplina_teste.ID, "junior", prazo))
        pg.get_by_role("button", name="Colar", exact=True).click()
        expect(pg.locator(".proximo .botao")).to_have_text("Abrir o chamado j1 ▶")
        foto(pg, "junior-liberado")
        pg.locator(".proximo .botao").click()
        expect(pg.locator(".de")).to_contain_text("Marta, do antifraude")
        foto(pg, "chamado-novo")
        pg.get_by_role("button", name="Abrir o chamado ▶").click()
        expect(pg.locator(".etiqueta-estado")).to_have_text("relógio andando")
        # a Dica de apoio (gratis): o short e o artigo do chamado, ao lado das 3 dicas de codigo; nao e dica vista
        pg.route("https://www.youtube-nocookie.com/**", lambda r: r.fulfill(content_type="text/html", body="<p>video de mentira</p>"))
        apoio = pg.locator(".dica-apoio")
        expect(apoio.locator("h3")).to_have_text("💡 Dica de apoio (grátis)")
        expect(apoio).to_contain_text("Esta dica é grátis: o material explica o conceito por trás do chamado, não a resposta.")
        expect(apoio).to_contain_text("Por que o JOIN duplica linhas?")
        expect(apoio.locator(".artigo-apoio a")).to_have_attribute("href", ARTIGO["url"])
        expect(apoio.locator("iframe")).to_have_count(0)   # o YouTube so carrega quando o aluno clica
        expect(pg.locator(".dica-vista")).to_have_count(0)
        recorte(pg, ".paineis-chamado", "chamado-dica-de-apoio")
        recorte(pg, ".paineis-chamado", "chamado-dica-de-apoio-celular", celular=True)
        apoio.locator(".video-cartao-abrir").click()
        expect(apoio.locator("iframe")).to_have_attribute("src", re.compile(r"^https://www\.youtube-nocookie\.com/embed/CurtoJoin001\?"))
        expect(pg.locator(".precos")).to_contain_text("1ª grátis")   # a lista de precos das dicas de codigo nao muda
        pg.get_by_role("button", name="Pedir a dica 1").click()
        expect(pg.locator(".dica-vista")).to_contain_text("arquivo inteiro")
        pg.get_by_role("button", name="Pedir a dica 2").click()
        expect(pg.locator("dialog")).to_contain_text("Esta dica custa 🪙 4 tokens de conhecimento.")
        foto(pg, "dica-paga")
        pg.get_by_role("button", name="Mostrar a dica").click()
        expect(pg.locator(".dica-vista").nth(1)).to_contain_text("uniq -d")
        expect(pg.locator(".dica-vista")).to_have_count(2)   # a dica de apoio nao entrou na conta
        expect(pg.locator(".dica-apoio")).to_be_visible()
        pg.locator(".acoes-chamado .botao").click()
        expect(pg.locator(".resultado.erro")).to_contain_text("solucao/j1")
        foto(pg, "chamado-aberto")
        criar("solucao/j1")
        pg.locator(".acoes-chamado .botao").click()
        expect(pg.locator(".resultado.ok")).to_contain_text("Rendeu 🪙 36")
        foto(pg, "chamado-resolvido")

        # um extra do chat, a entrega e os creditos
        pg.goto(url.split("?")[0] + "#/t/" + disciplina_teste.ID)
        expect(pg.locator(".saldo-falta")).to_contain_text("96 a confirmar")  # o painel ja carregou: o campo nao some mais
        # um painel pedido antes da colagem, que chega depois dela, nao pode apagar o credito
        pg.evaluate("""(id) => { const f = window.fetch; window.fetch = (u, o) => { const p = f(u, o);
            return String(u).endsWith('/api/trabalho/' + id) && !(o && o.method && o.method !== 'GET')
              ? p.then((r) => new Promise((ok) => setTimeout(() => ok(r), 1500))) : p; }; }""", disciplina_teste.ID)
        pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")  # o app pede o painel de novo
        pg.fill("#j-codigo", cogno.credito(EMAIL, disciplina_teste.ID, "junior", "pergunta", 20))
        pg.get_by_role("button", name="Colar", exact=True).click()
        expect(pg.locator(".saldo strong")).to_have_text("🪙 20")
        pg.wait_for_timeout(2000)  # o pedido atrasado chegou
        expect(pg.locator(".saldo strong")).to_have_text("🪙 20")
        pg.locator(".rodape-trabalho").get_by_role("link", name="Entregar").click()
        expect(pg.locator("textarea.chave")).to_have_value(re.compile(r"^LIGA2-[0-9A-Z-]+$"))
        chave = pg.locator("textarea.chave").input_value()
        foto(pg, "entregar")
        avaliado = cogno.creditar(chave, EMAIL)
        assert avaliado["ok"] and avaliado["total"] == 96 and len(chave) < 110, (avaliado, chave)
        assert avaliado["brasao"] == {"emblema": 7, "cor": 1}, avaliado
        print("ok  o Cogno de teste leu a chave (%d caracteres) e chegou a 🪙 %d" % (len(chave), avaliado["total"]))
        # o credito se cola ali mesmo, na tela de Entregar
        expect(pg.locator(".passos-entrega")).to_contain_text("aqui embaixo")
        expect(pg.locator(".passos-entrega")).to_contain_text("O Cogno pode fazer uma pergunta. Se fizer, segure a mensagem dele, toque em Responder e mande só a letra.")
        expect(pg.locator(".passos-entrega")).to_contain_text("O Cogno confere e responde com um crédito (CREDITO-). Cole o crédito no "
                                                              "campo Código do Cogno, aqui embaixo: os tokens entram no saldo.")
        for cred in avaliado["creditos"]:
            pg.fill("#j-codigo", cred)
            pg.get_by_role("button", name="Colar", exact=True).click()
            pg.wait_for_timeout(400)
        expect(pg.locator(".notas")).to_contain_text("Confirmadas: 🪙 116.")
        pg.goto(url.split("?")[0] + "#/t/" + disciplina_teste.ID)
        expect(pg.locator(".como-confirmar")).to_have_count(0)
        expect(pg.locator(".saldo strong")).to_have_text("🪙 116")
        expect(pg.locator(".saldo-falta")).to_have_count(0)
        # revisao PR 48, item 6: o Meu trabalho real mostra o MESMO teto do cartão (🪙 116 de 1.805) e do obstáculo
        # (regra B: painel/resumo incluem as perguntas do Cogno). Antes aqui dava 1.680, e o cartão 1.805.
        expect(pg.locator(".saldo-max")).to_contain_text("o máximo é 1.805")
        foto(pg, "meu-trabalho-com-creditos")
        pg.goto(url.split("?")[0] + "#/moedas")
        expect(pg.locator(".saldo strong")).to_have_text("🪙 131")  # 116 da disciplina e 15 da Liga
        foto(pg, "moedas")
        # o rotulo e sempre "tokens de conhecimento": a palavra "moeda" nao aparece em nenhuma tela do modo site
        expect(pg.locator("#j-principal")).not_to_contain_text(re.compile("moeda", re.I))
        # a rota nova #/tokens leva a mesma tela; a antiga #/moedas continua valendo (links do README e do Cogno)
        pg.goto(url.split("?")[0] + "#/tokens")
        expect(pg.locator(".saldo strong")).to_have_text("🪙 131")
        # o guia Como a Jornada funciona: so fala em tokens de conhecimento, com a secao e a tabela da economia
        pg.goto(url.split("?")[0] + "#/como")
        expect(pg.locator(".como-corpo")).to_contain_text("tokens de conhecimento não são dinheiro")
        expect(pg.locator(".como-corpo")).to_contain_text("A economia do conhecimento")
        expect(pg.locator(".como-corpo .md-tabela")).to_have_count(1)
        expect(pg.locator("#j-principal")).not_to_contain_text(re.compile("moeda", re.I))
        # marcar a pagina como concluida segue para a proxima do roteiro ("➡️ Comece em"); sem proxima, volta para a tela anterior
        pg.emulate_media(reduced_motion="reduce")
        doc = url.split("?")[0] + "#/d/" + disciplina_teste.ID + "/"
        titulo = pg.locator(".md h1").first
        pg.goto(doc + "README.md")
        expect(titulo).to_have_text("Liga de treino")
        # a trilha da disciplina no topo do roteiro: as mesmas pecas do cartao (tokens, os 4 niveis, "Ver os cenarios" fechado)
        rt = pg.locator(".roteiro-trilha")
        expect(rt).to_be_visible()
        expect(rt.locator(".tokens-caixa")).to_be_visible()
        expect(rt.locator(".vitrine-trilha .caminho .no")).to_have_count(4)
        # o circulo e um anel de progresso: o Iniciante completo leva o ✓; o Júnior com 1 de 3 fica parcial, sem ✓
        ini = rt.locator(".vitrine-trilha .caminho .no").nth(0)
        jun = rt.locator(".vitrine-trilha .caminho .no").nth(1)
        expect(ini).to_have_class(re.compile(r"\bfeito\b"))
        expect(ini.locator(".no-icone")).to_have_text("✓")
        expect(jun.locator(".no-sub")).to_contain_text("1 de 3")
        expect(jun).to_have_class(re.compile(r"\bparcial\b"))
        expect(jun.locator(".no-icone")).not_to_have_text("✓")
        assert 0 < float(jun.evaluate("el => el.style.getPropertyValue('--frac')")) < 1, "o anel do Júnior nao esta parcial"
        expect(rt.locator(".cenarios-corpo")).to_be_hidden()           # "Ver os cenarios" fechado por padrao
        expect(rt.locator(".vitrine-trilha")).not_to_have_class(re.compile(r"\binerte\b"))   # fechado: fileira normal
        rt.get_by_role("button", name=re.compile("cenários")).click()
        expect(rt.locator(".cenarios-corpo .secao-trabalho")).to_have_count(3)   # Junior, Pleno e Senior
        # lista aberta: a fileira dos niveis de cima fica desativada (apagada, sem reagir), com aria-disabled para o leitor de tela
        expect(rt.locator(".vitrine-trilha")).to_have_class(re.compile(r"\binerte\b"))
        expect(rt.locator(".vitrine-trilha")).to_have_attribute("aria-disabled", "true")
        assert pg.locator("#j-principal").evaluate("el => el.scrollWidth <= el.clientWidth + 1"), "a trilha do roteiro estoura a largura"
        rt.get_by_role("button", name=re.compile("cenários")).click()   # fecha de novo: o estado "aberto" e global (nao vaza para o cartao)
        expect(rt.locator(".cenarios-corpo")).to_be_hidden()
        expect(rt.locator(".vitrine-trilha")).not_to_have_class(re.compile(r"\binerte\b"))   # fechou: fileira volta ao normal
        expect(rt.locator(".vitrine-trilha")).to_have_attribute("aria-disabled", "false")
        # recarregar o inicio do roteiro direto: navegar() pinta a trilha ANTES de carregarResumo() chegar (GET /api/trabalho).
        # Atrasando so o resumo, a trilha nasce zerada; quando o resumo chega, tem de trocar pelos tokens e niveis reais.
        def atrasar_resumo(rota):
            time.sleep(2)
            rota.continue_()
        pg.route(re.compile(r"/api/trabalho$"), atrasar_resumo)
        pg.reload()
        expect(titulo).to_have_text("Liga de treino")
        rt = pg.locator(".roteiro-trilha")
        expect(rt).to_be_visible()
        # o resumo chega atrasado: a trilha nasce zerada (0) e, quando ele chega, troca pelos tokens reais. Sem a
        # correcao, carregarResumo so redesenha a home e o roteiro fica preso no 0 (este expect estoura na base).
        expect(rt.locator(".tokens-caixa strong")).to_have_text("🪙 116")
        expect(rt.locator(".vitrine-trilha .caminho .no.feito")).to_have_count(1)   # o Iniciante, com as etapas confirmadas
        pg.unroute(re.compile(r"/api/trabalho$"))
        # o reload zerou E.transmitiu (so na memoria): passar pela home reacende a transmissao para nao atrapalhar os checks adiante
        pg.emulate_media(reduced_motion="no-preference")
        pg.goto(url.split("?")[0] + "#/")
        pg.locator(".transmissao").wait_for()
        pg.emulate_media(reduced_motion="reduce")
        pg.goto(doc + "README.md")   # recomeca a pagina para o fluxo seguinte (marcar como concluida)
        expect(pg.locator("#j-pe")).to_contain_text("você segue para a próxima página")
        pg.get_by_role("button", name="Marcar esta página como concluída").click()
        expect(pg).to_have_url(re.compile(re.escape("/trilha/1/README.md") + "$"))
        expect(titulo).to_contain_text("Etapa 1")
        # o short da etapa (videos.json), logo abaixo do titulo; so o short aparece, nao a aula longa; sem short, sem bloco
        pg.goto(doc + "trilha/2/README.md")
        expect(titulo).to_contain_text("Etapa 2")
        etapa = pg.locator(".videos-etapa")
        expect(etapa.locator(".videos-etapa-titulo")).to_have_text("🎬 Short desta etapa")
        expect(etapa).to_contain_text("Por que a primeira consulta devolve tudo?")
        expect(etapa).not_to_contain_text("Aula longa")
        expect(pg.locator(".md > :nth-child(2)")).to_have_class(re.compile("videos-etapa"))   # logo depois do h1
        expect(etapa.locator("iframe")).to_have_count(0)
        recorte(pg, ".roteiro .md", "roteiro-short-da-etapa")
        recorte(pg, ".roteiro .md", "roteiro-short-da-etapa-celular", celular=True)
        etapa.locator(".video-cartao-abrir").click()
        expect(etapa.locator("iframe")).to_have_attribute("src", re.compile(r"^https://www\.youtube-nocookie\.com/embed/CurtoEtapa02\?"))
        expect(pg.locator("#j-video")).to_be_hidden()   # nao abre a bancada: o video toca ali mesmo
        pg.goto(doc + "trilha/1/README.md")
        expect(titulo).to_contain_text("Etapa 1")
        expect(pg.locator(".videos-etapa")).to_have_count(0)
        pg.goto(doc + "trilha/3/README.md")
        expect(titulo).to_contain_text("Etapa 3")
        expect(pg.locator(".roteiro-trilha")).to_have_count(0)   # a trilha so vem no inicio do roteiro, nao nas paginas internas
        expect(pg.locator("#j-pe")).to_contain_text("você volta para a tela anterior")
        pg.get_by_role("button", name="Marcar esta página como concluída").click()
        expect(pg).to_have_url(re.compile(re.escape("/trilha/1/README.md") + "$"))
        expect(titulo).to_contain_text("Etapa 1")
        pg.goto(doc + "trilha/3/README.md")
        expect(titulo).to_contain_text("Etapa 3")
        pg.get_by_role("button", name="Desmarcar").click()  # desmarcar nao sai da pagina
        expect(pg.get_by_role("button", name="Marcar esta página como concluída")).to_be_visible()
        expect(pg).to_have_url(re.compile(re.escape("/trilha/3/README.md") + "$"))
        pg.emulate_media(reduced_motion="no-preference")
        pg.goto(url.split("?")[0] + "#/")
        pg.locator(".painel-aluno").wait_for()
        pg.wait_for_timeout(600)
        expect(pg.locator(".caminho-moedas li.final")).to_contain_text("131")
        expect(pg.locator(".linha-brasao")).to_contain_text("1 de 26 insígnias")
        expect(pg.locator("#j-brasao")).to_have_attribute("href", "#/liga")
        # a identidade logo no inicio: o brasao leva o numero do Guardiao (o codigo de heroi sem o LIGA-)
        numero = cogno_teste.codigo_heroi(EMAIL)[len("LIGA-"):]
        expect(pg.locator(".transmissao .carteira")).to_contain_text("Nº " + numero)
        expect(pg.locator(".transmissao .carteira svg text")).to_have_text(numero)
        expect(pg.locator(".transmissao-texto p").last).to_have_text("A Liga procura o novo Mestre dos Dados. Você foi convocado.")
        foto(pg, "inicio-aluno")
        # a home lembrou a escolha anterior: abre na Jornada por perfis
        expect(pg.locator(".home-visoes")).to_be_visible()
        expect(pg.get_by_role("button", name="A Jornada por perfis")).to_have_attribute("aria-pressed", "true")
        expect(pg.locator(".jornadas-aba")).to_have_count(8)
        # o seletor volta ao Mapa: os capítulos em abas, os mesmos cartões da trilha
        pg.get_by_role("button", name="Mapa da Jornada").click()
        expect(pg.get_by_role("button", name="Mapa da Jornada")).to_have_attribute("aria-pressed", "true")
        expect(pg.locator(".home-visoes .mapa-jornadas .jornadas-aba")).to_have_count(5)
        pg.locator(".home-visoes .mapa-aba", has_text="O chamado").click()
        cap1 = pg.locator(".home-visoes .mapa-painel:visible")
        # os 23 cursos da Fase 3 foram liberados: o capitulo "O chamado" agora tem 10 cursos no ar (nenhum em breve)
        expect(cap1.locator(".jornada-numeros")).to_contain_text("10 no ar")
        expect(cap1.locator(".jornada-numeros")).not_to_contain_text("em breve")
        foto(pg, "home-mapa-recolhido")
        # os cartões do capítulo são os mesmos da trilha, com a linha "ver o obstáculo" e a numeração
        expect(cap1.locator(".mapa-cartao-env")).to_have_count(10)
        expect(cap1.locator(".mapa-cartao-obst").first).to_be_visible()
        foto(pg, "home-mapa-aberto")
        # o liga_teste (trilha cheia) mostra os tokens já confirmados: "X de N". O teto N é sempre a fórmula
        # do catálogo (20×3 etapas + 1.620 chamados + 125 perguntas = 1.805), não o máximo do painel (1.680,
        # sem as perguntas): por isso o teto não cai ao instalar e o X não passa de N.
        pg.get_by_role("button", name="A Jornada por perfis").click()
        pg.locator(".jornadas-aba", has_text="Fundamentos").click()
        expect(pg.locator("#jornada-fundamentos .cartao", has=pg.locator(".id", has_text="liga_teste")).locator(".etiqueta.tokens")).to_have_text("🪙 116 de 1.805")
        pg.get_by_role("button", name="Mapa da Jornada").click()
        # voltar para a visao por perfis: as jornadas em abas proprias (Fundamentos, as 6 de carreira e os laboratorios)
        pg.get_by_role("button", name="A Jornada por perfis").click()
        expect(pg.get_by_role("button", name="A Jornada por perfis")).to_have_attribute("aria-pressed", "true")
        expect(pg.locator(".home-visoes .mapa-jornadas")).to_have_count(0)
        expect(pg.locator(".jornadas-aba")).to_have_count(8)
        expect(pg.locator("#jornada-fundamentos .cartao .trilha-cheia")).to_have_text("🏁 trilha 100%")
        expect(pg.get_by_role("tab", name=re.compile("Fundamentos"))).to_have_attribute("aria-selected", "true")
        expect(pg.locator(".jornada-painel:visible")).to_have_count(1)
        expect(pg.locator(".jornada-badge")).to_have_count(6)
        pg.get_by_role("tab", name=re.compile("Machine Learning")).click()
        expect(pg.locator("#jornada-machine_learning h2")).to_have_text("Jornada Machine Learning")
        expect(pg.locator("#jornada-machine_learning .jornada-badge")).to_contain_text("Badge Machine Learning")
        dl = pg.locator("#jornada-machine_learning .cartao:not(.em-breve)", has_text="Deep learning")
        expect(dl).to_be_visible()                                 # liberado como os 15: cartão normal, não "em breve"
        expect(dl.get_by_role("button", name="Instalar")).to_have_count(1)   # instalável
        foto(pg, "jornadas")
        pg.get_by_role("tab", name=re.compile("DBRE")).click()
        expect(pg.locator("#jornada-dbre .cartao")).to_have_count(5)
        expect(pg.locator("#jornada-dbre .cartao.em-breve")).to_have_count(0)
        # a escolha da visao fica lembrada no navegador: recarregar a home mantem a Jornada por perfis
        pg.goto(url.split("?")[0] + "#/")
        pg.locator(".painel-aluno").wait_for()
        expect(pg.get_by_role("button", name="A Jornada por perfis")).to_have_attribute("aria-pressed", "true")
        expect(pg.locator(".jornadas-aba")).to_have_count(8)
        pg.get_by_role("tab", name=re.compile("Fundamentos")).click()
        # entrar no Meu trabalho pelo cartao da visao por perfis, com menos movimento: sem a chuva da matrix
        pg.emulate_media(reduced_motion="reduce")
        pg.locator("#jornada-fundamentos .cartao .botao-2", has_text="Meu trabalho").first.click()
        expect(pg.locator(".saldo strong")).to_have_text("🪙 116")
        expect(pg.locator(".entrada-matrix")).to_have_count(0)
        pg.emulate_media(reduced_motion="no-preference")
        pg.goto(url.split("?")[0] + "#/")
        pg.locator(".painel-aluno").wait_for()
        pg.get_by_role("link", name="Conhecer a Liga ▶").click()
        expect(pg.locator(".liga h1")).to_have_text("Procuram-se novos Guardiões")
        # a central: o HUD e as salas em abas; quem tem cadastro comeca pela Identidade
        expect(pg.locator(".liga-hud")).to_contain_text("Aspirante · Iniciante")
        expect(pg.get_by_role("tab", name=re.compile("Identidade"))).to_have_attribute("aria-selected", "true")
        expect(pg.locator(".secao-brasao")).to_contain_text("Ana Souza")
        expect(pg.locator(".brasao-niveis li.atual")).to_contain_text("Iniciante")  # o Junior ainda nao fechou
        # so o que o Cogno ja confirmou: Recruta e Treino completo; um chamado e uma pergunta ainda nao bastam
        expect(pg.locator(".insignias li.ganhou")).to_have_count(1)
        expect(pg.locator(".insignias li.ganhou", has_text="Treino completo")).to_have_count(1)
        with pg.expect_download() as baixou:
            pg.get_by_role("button", name="Baixar meu cartão").click()
        assert baixou.value.suggested_filename == "cartao-guardiao.png"
        if pasta:
            baixou.value.save_as(str(pasta / "cartao-guardiao.png"))
        expect(pg.locator("#sala-identidade .secao-brasao")).to_be_visible()
        foto(pg, "brasao-e-insignias")
        # as insignias em sub-grupos: uma aba por grupo, com quantas ja foram ganhas
        expect(pg.locator(".insignias-aba")).to_have_count(4)
        expect(pg.get_by_role("tab", name=re.compile("Resiliência"))).to_contain_text("1 de")
        expect(pg.locator(".grupo-insignias:visible")).to_have_count(1)
        pg.get_by_role("tab", name=re.compile("Jornadas")).click()
        expect(pg.locator("#insignias-jornadas")).to_contain_text("Data Engineer")
        expect(pg.locator("#insignias-resiliencia")).to_contain_text("Disciplina dominada")
        # a Bilingue (provisoria): so a insignia, sem tokens; a tarefa e ler um artigo em ingles e conversar com o Cogno, em ingles
        pg.locator("#aba-insignias-missoes").click()
        pg.locator(".insignia-botao", has_text="Bilíngue").click()
        expect(pg.locator(".dialogo-insignia h2")).to_have_text("🇬🇧 Bilíngue")
        expect(pg.locator(".dialogo-insignia")).to_contain_text("Leu um artigo em inglês e conversou sobre ele com o Cogno, em inglês. Só a insígnia: ela não rende tokens de conhecimento.")
        expect(pg.locator(".dialogo-insignia .insignia-em-breve")).to_have_text("Em breve: o Cogno avisa quando o desafio começar.")
        expect(pg.locator(".dialogo-insignia .campo-brasao")).to_have_count(0)   # ainda nao se pede codigo
        expect(pg.locator("#insignias-missoes .insignia-botao", has_text="Bilíngue")).to_contain_text("Em breve")
        foto(pg, "insignia-bilingue")
        pg.get_by_role("button", name="Fechar", exact=True).click()
        recorte(pg, "#insignias-missoes", "brasao-bilingue")
        recorte(pg, "#insignias-missoes", "brasao-bilingue-celular", celular=True)
        # a Recrutador aparece apagada, com o caminho e a caixa do codigo; o BRASAO- 8 acende
        pg.locator("#aba-insignias-resiliencia").click()
        pg.locator(".insignia-botao", has_text="Recrutador").click()
        expect(pg.locator(".dialogo-insignia")).to_contain_text("Passe o seu # de herói a um colega")
        expect(pg.locator(".dialogo-insignia .campo-brasao")).to_have_count(1)
        foto(pg, "insignia-recrutador")
        pg.get_by_role("button", name="Fechar", exact=True).click()
        pg.get_by_role("tab", name=re.compile("Redes")).click()
        # clicar na insignia mostra a tarefa, com o # do aluno; o Cogno confere e manda o BRASAO-
        pg.locator(".insignia-botao", has_text="YouTube").click()
        expect(pg.locator(".dialogo-insignia")).to_contain_text("comente num episódio")
        tag = pg.locator(".dialogo-insignia .chip-heroi").inner_text()
        assert tag.startswith("#LIGA") and "-" not in tag, tag
        foto(pg, "insignia-tarefa")
        expect(pg.locator(".dialogo-insignia a.externo")).to_have_attribute("href", "https://www.youtube.com/@TalkSudoers")
        pg.get_by_role("button", name="Fechar", exact=True).click()
        for rede, url_rede in (("Facebook", "https://www.facebook.com/profile.php?id=61598304747876"), ("X", "https://x.com/sudoers_ai"),
                               ("Instagram", "https://www.instagram.com/sudoers_ai/"),
                               ("LinkedIn", "https://www.linkedin.com/company/sudoers-ai/")):
            pg.locator("#insignias-redes .insignia-botao").filter(has=pg.locator("b", has_text=re.compile("^" + rede + "$"))).click()
            links = pg.locator(".dialogo-insignia a.externo")
            expect(links.first).to_have_attribute("href", url_rede)
            school = {"Facebook": "https://www.facebook.com/profile.php?id=61597852487599",
                      "Instagram": "https://www.instagram.com/sudoers_school/",
                      "LinkedIn": "https://www.linkedin.com/company/sudoers-school/"}.get(rede)  # tambem vale
            expect(links).to_have_count(2 if school else 1)
            if school:
                expect(links.nth(1)).to_have_attribute("href", school)
            if rede == "LinkedIn":  # o Cogno so reconhece o link copiado do proprio comentario
                expect(pg.locator(".dialogo-insignia")).to_contain_text("Copiar link do comentário")
                foto(pg, "insignia-linkedin")
            expect(pg.locator(".dialogo-insignia")).to_contain_text("A equipe da Liga confere, e o Cogno manda no seu privado um código")
            pg.get_by_role("button", name="Fechar", exact=True).click()
        pg.locator(".insignia-botao", has_text="TikTok").click()  # cada rede leva ao endereco da Liga nela
        expect(pg.locator(".dialogo-insignia a.externo")).to_have_attribute("href", "https://www.tiktok.com/@sudoers_ai")
        pg.get_by_role("button", name="Fechar", exact=True).click()
        pg.locator(".insignia-botao", has_text="YouTube").click()
        pg.fill(".dialogo-insignia .campo-brasao", cogno.brasao(EMAIL, "regra", 11, frase="Comentário certeiro, Guardiã!"))
        pg.locator(".dialogo-insignia .caixa-brasao .botao").click()
        expect(pg.locator(".insignias li.ganhou")).to_have_count(2)
        pg.locator(".insignia-botao", has_text="YouTube").click()
        expect(pg.locator(".insignia-frase")).to_contain_text("Comentário certeiro")
        foto(pg, "insignia-ganha")
        pg.get_by_role("button", name="Fechar", exact=True).click()
        # os mandamentos: cada um pede uma insignia, obrigatorias para Mestre dos Dados; o 1 e selado
        pg.get_by_role("tab", name=re.compile("Mandamentos")).click()
        expect(pg).to_have_url(re.compile("#/liga/mandamentos$"))
        expect(pg.locator(".liga-hud")).to_contain_text("0 / 8")
        expect(pg.locator(".liga-mandamentos > li")).to_have_count(8)
        expect(pg.locator(".liga-mandamentos > li.selado")).to_contain_text("segredo")
        # o 4 pede as 7 redes: so o YouTube ainda nao cumpre
        expect(pg.locator(".mestre-progresso")).to_have_text("Rumo a Mestre dos Dados: 0 de 8")
        expect(pg.locator(".liga-mandamentos > li", has_text="Sempre revelar nossos ensinamentos")).to_contain_text("1 de 7 redes")
        expect(pg.locator(".liga-mandamentos > li.cumprido")).to_have_count(0)
        pg.locator(".chip-insignia", has_text="Honra e dignidade").click()
        expect(pg.locator(".dialogo-insignia")).to_contain_text("duas disciplinas diferentes")
        expect(pg.locator(".insignia-mandamento")).to_contain_text("Mandamento 5")
        foto(pg, "mandamento-insignia")
        pg.get_by_role("button", name="Fechar", exact=True).click()
        pg.locator(".secao-mandamentos").scroll_into_view_if_needed()
        foto(pg, "mandamentos")
        # o complemento do mandamento selado leva a forja da Liga (Evoluir), sem contar o segredo
        pg.get_by_role("button", name="Ajudar a Liga a evoluir ▶").click()
        expect(pg.get_by_role("tab", name=re.compile("Evoluir"))).to_have_attribute("aria-selected", "true")
        expect(pg.locator("#sala-evoluir .ev-forja")).to_contain_text("complemento")
        expect(pg.locator("#sala-evoluir .ev-jeitos > li")).to_have_count(6)
        # os certificados: a trilha confirmada pelo Cogno, com o codigo do aluno e um token unico
        expect(pg.locator(".liga-hud")).to_contain_text("📜 1")
        pg.get_by_role("tab", name=re.compile("Certificados")).click()
        expect(pg.locator(".cert")).to_have_count(1)
        heroi = cogno_teste.codigo_heroi(EMAIL)
        token = pg.locator(".cert-token").inner_text()
        assert re.match(r"^CERT-[0-9A-Z]{6}-[0-9A-Z]{4}-[0-9A-Z]{4}-[0-9A-Z]{3}$", token) and token[5:11] == heroi[5:], token
        assert cogno_teste.ler_certificado(token, [disciplina_teste.ID])["disciplina"] == disciplina_teste.ID
        expect(pg.locator(".cert")).to_contain_text(heroi)
        pg.get_by_role("button", name="Ver e baixar").click()
        expect(pg.locator(".certificado-imagem")).to_be_visible()
        expect(pg.get_by_role("link", name="Baixar o certificado")).to_have_attribute("href", re.compile("^data:image/png"))
        pg.wait_for_timeout(300)
        foto(pg, "certificado")
        pg.get_by_role("button", name="Fechar", exact=True).click()
        pg.get_by_role("tab", name=re.compile("A lenda")).click()
        expect(pg.locator(".versus")).to_contain_text("Capitão Manza")
        expect(pg.locator(".lado-sombra")).to_contain_text("Pai da Mentira")
        # o mural do Pergaminho: 4 fragmentos, o 1 com nome, nenhum revelado ainda
        mural = pg.locator(".pergaminho-mural")
        expect(mural.locator("h2")).to_have_text("O Pergaminho Sagrado")
        expect(mural).to_contain_text("Quatro fragmentos, ainda selados.")
        expect(mural.locator(".fragmento")).to_have_count(4)
        expect(mural.locator(".fragmento.selado .fragmento-estado")).to_have_text(["Selado"] * 4)
        expect(mural.locator(".fragmento").first).to_contain_text("Os Sete Selos")
        foto(pg, "liga-lenda")
        # o Oraculo: quem e o Cogno, a mente em cinco etapas e as partes com codigo aberto
        pg.get_by_role("tab", name=re.compile("O Oráculo")).click()
        expect(pg).to_have_url(re.compile("#/liga/oraculo$"))
        expect(pg.locator(".oraculo")).to_contain_text("inteligência artificial")
        expect(pg.locator(".oraculo-mente > li")).to_have_count(5)
        expect(pg.locator(".oraculo-faz")).to_contain_text("Ele confere tudo e confirma os tokens do trabalho.")
        expect(pg.locator(".oraculo-nao")).to_contain_text("Não recebe os seus arquivos: só a chave que você cola.")
        expect(pg.locator(".oraculo")).not_to_contain_text("dá a nota")
        expect(pg.locator(".oraculo-corpo a.externo").first).to_have_attribute("href", "https://github.com/sudoers-ai/cogno-anima")
        expect(pg.locator(".oraculo-fale a.whatsapp")).to_have_attribute("href", re.compile("^https://chat.whatsapp.com/"))
        # o primeiro exemplo e entrar na Liga, com o certificado de aluno, que sai no site da Jornada
        expect(pg.locator(".oraculo-fale dt").first).to_have_text("Entrar na Liga")
        expect(pg.locator(".oraculo-fale dd").first).to_have_text("Sou Ana Souza e entrei na Liga Sudoers como Recruta. Meu certificado de aluno: CERT-…")
        expect(pg.locator(".oraculo-fale .fale-cadastro a")).to_have_attribute("href", "https://sudoers-ai.github.io/#/entrar")
        foto(pg, "liga-oraculo")
        pg.get_by_role("tab", name=re.compile("A saga")).click()
        pg.locator(".liga-episodios .episodio-capa").first.click()  # assistir conta a missao
        pg.locator(".liga-episodios iframe").first.wait_for()
        expect(pg.locator(".liga-hud")).to_contain_text("⭐ 10 / 430")
        pg.get_by_role("tab", name=re.compile("Missões")).click()
        expect(pg.locator(".missoes-topo .pontos-total")).to_have_text("⭐ 10 de 430 pontos de herói")
        expect(pg.locator('.missoes li[data-missao="ep0"]')).to_have_class("feita")
        expect(pg.locator(".codigo-heroi code")).to_have_text(re.compile(r"^LIGA-[0-9A-Z]{6}$"))
        pg.wait_for_timeout(500)
        foto(pg, "liga")
        pg.locator(".missoes-caixa > .missoes").scroll_into_view_if_needed()
        foto(pg, "missoes")
        # o credito de uma tarefa da Liga: na sala Missoes, no mesmo campo Codigo do Cogno; soma no total, em nenhuma disciplina
        expect(pg.locator("#j-moedas")).to_have_text("🪙 131")
        caixa = pg.locator(".creditos-liga")
        caixa.scroll_into_view_if_needed()
        caixa.locator("#j-codigo").fill(cogno.credito(EMAIL, disciplina_teste.ID, "junior", "extra", 10))
        caixa.get_by_role("button", name="Colar", exact=True).click()
        expect(caixa.locator(".codigo-erro")).to_contain_text("Abra o Meu trabalho dessa disciplina")
        liga = cogno.credito(EMAIL, None, "iniciante", "extra", 10)
        caixa.locator("#j-codigo").fill(liga)
        caixa.get_by_role("button", name="Colar", exact=True).click()
        expect(pg.locator(".recado", has_text="Crédito da Liga de 🪙 10 tokens de conhecimento somado.")).to_be_visible()
        expect(pg.locator("#j-moedas")).to_have_text("🪙 141")
        expect(caixa).to_contain_text("Já somados: 🪙 25 em 3 créditos.")
        caixa.locator("#j-codigo").fill(liga)
        caixa.get_by_role("button", name="Colar", exact=True).click()
        expect(caixa.locator(".codigo-erro")).to_have_text("Este código já foi usado.")
        foto(pg, "credito-da-liga")
        pg.locator("#j-voltar").click()  # volta para a tela anterior
        expect(pg.locator("#j-voltar")).to_be_hidden()
        # Suas moedas: o credito da Liga entra no total, numa linha propria, e a disciplina continua com o que era dela
        pg.goto(url.split("?")[0] + "#/moedas")
        expect(pg.locator(".saldo strong")).to_have_text("🪙 141")
        expect(pg.locator(".saldo-rotulo")).to_have_text("nas disciplinas e na Liga")
        expect(pg.locator(".item", has_text="Créditos da Liga").locator(".valor")).to_have_text("🪙 25")
        expect(pg.locator(".item", has_text="Liga de teste").locator(".valor")).to_have_text("🪙 116")
        foto(pg, "moedas-com-a-liga")
        # a Cronologia da Jornada no app: a foto do comeco carrega e os marcos vem da lista
        pg.goto(url.split("?")[0] + "#/cronologia")
        expect(pg.locator(".cronologia h1")).to_have_text("A Cronologia da Jornada")
        # espera a foto com evaluate em laco: wait_for_function com texto cai no CSP da pagina (sem unsafe-eval)
        for _ in range(150):
            if pg.evaluate("() => { const i = document.querySelector('.crono-foto img'); return !!(i && i.naturalWidth > 0); }"):
                break
            time.sleep(0.1)
        else:
            raise AssertionError("a foto da cronologia nao carregou")
        n_marcos = int(pg.locator(".cronologia").get_attribute("data-marcos"))
        expect(pg.locator(".crono-capitulo")).to_have_count(5)
        expect(pg.locator(".crono-marco")).to_have_count(n_marcos)
        expect(pg.locator(".crono-marco").first.locator(".crono-titulo")).to_have_text("O primeiro artigo")
        expect(pg.locator(".crono-marco").last.locator(".crono-titulo")).to_have_text("A Jornada ganha casa")
        expect(pg.locator(".crono-fecho a")).to_have_attribute("href", "#/liga/oraculo")
        foto(pg, "cronologia")
        # o capítulo 6 (trabalho.CAPITULO5_ABERTO desligado): o cartão, no topo da Cronologia (antes do Capítulo 1), aparece bloqueado e sem link
        cartao_c5 = pg.locator(".cronologia .c5-linhagem")
        expect(cartao_c5.locator(".c5-titulo")).to_have_text("⛔ A Linhagem")
        expect(cartao_c5.locator(".c5-saida")).to_have_text("sem permissão — somente Guardiões")
        expect(pg.locator("a.c5-cartao")).to_have_count(0)
        expect(cartao_c5).to_have_attribute("aria-disabled", "true")
        assert "em breve" not in cartao_c5.inner_text().lower() and "🔒" not in cartao_c5.inner_text()
        expect(pg.locator(".crono-capitulo")).to_have_count(5)   # a Cronologia do dono segue igual
        assert pg.evaluate("() => { const c = document.querySelector('.cronologia'); const f = [...c.children].map((e) => e.className.split(' ')[0]); return f.indexOf('c5-cartao') > 0 && f.indexOf('c5-cartao') < f.indexOf('crono-marcos'); }"), "o cartao nao esta antes do Capitulo 1"
        expect(pg.locator(".crono-cap-rotulo").first).to_have_text("CAPÍTULO 1")
        foto(pg, "cronologia-cartao-linhagem")
        pg.goto(url.split("?")[0] + "#/capitulo6")             # fechada: nem o endereço abre a página
        pg.wait_for_timeout(500)
        expect(pg.locator(".linhagem")).to_have_count(0)
        # O Mapa da Jornada: os capítulos em abas, com os mesmos cartões da trilha (nunca o visual antigo de obstáculo)
        pg.goto(url.split("?")[0] + "#/mapa")
        expect(pg.locator(".mapa .c5-mapa .c5-titulo")).to_have_text("⛔ Capítulo 6 — O final — e agora?")
        # o Mapa numera como a Cronologia: abas de 1 a 5 (O mundo comum … O retorno com o elixir)
        expect(pg.locator(".mapa .mapa-aba-num")).to_have_text(["1", "2", "3", "4", "5"])
        expect(pg.locator(".mapa .mapa-aba b")).to_have_text(["O mundo comum", "O chamado", "As provações", "O caminho de volta", "O retorno com o elixir"])
        pg.locator(".mapa .mapa-aba").first.click()
        expect(pg.locator(".mapa .mapa-painel:visible .jornada-rotulo")).to_have_text("Capítulo 1 do Mapa")
        pg.locator(".mapa .mapa-aba").nth(1).click()
        expect(pg.locator(".mapa .mapa-painel:visible .jornada-rotulo")).to_have_text("Capítulo 2 do Mapa")   # O chamado (modulo 1 do catalogo)
        expect(pg.locator(".mapa .c5-mapa .c5-saida")).to_have_text("sem permissão — somente Guardiões")
        expect(pg.locator("a.c5-cartao")).to_have_count(0)
        expect(pg.locator(".mapa h1")).to_have_text("O Mapa da Jornada")
        expect(pg.locator(".mapa-ordem")).to_contain_text("os cursos abrem um por vez")
        assert int(pg.locator(".mapa").get_attribute("data-cursos")) == 34   # 11 + os 23 cursos da Fase 3 liberados no catalogo
        assert int(pg.locator(".mapa").get_attribute("data-breve")) == 0     # nenhum curso em breve: os 23 foram liberados
        expect(pg.locator(".mapa .mapa-jornadas .jornadas-aba")).to_have_count(5)
        # o capítulo 0 "O mundo comum": os gratuitos, o Linux do zero (no ar) e cada cartão com "ver o obstáculo"
        pg.locator(".mapa-aba", has_text="O mundo comum").click()
        mundo = pg.locator(".mapa-painel:visible")
        expect(mundo.locator(".mapa-cartao-env")).to_have_count(5)
        expect(mundo.locator(".cartao:not(.em-breve) h3", has_text="Linux do zero")).to_have_count(1)
        expect(mundo.locator(".cartao h3", has_text="SQL do zero")).to_have_count(1)
        # o capítulo 1 "O chamado": os cursos no ar com a linha do nome de jornada
        pg.locator(".mapa-aba", has_text="O chamado").click()
        cap = pg.locator(".mapa-painel:visible")
        expect(cap.locator(".mapa-cartao-env")).to_have_count(10)
        expect(cap.locator(".mapa-cartao-jornada", has_text="O faturamento que não bate")).to_have_count(1)
        foto(pg, "mapa-pc")
        # os cursos da Fase 3 foram liberados no catalogo: cartao de verdade, com o nome de jornada e o obstaculo
        gov = cap.locator(".mapa-cartao-env", has=pg.locator(".id", has_text=re.compile(r"^jornada_dados_governanca$")))
        expect(gov.locator(".mapa-cartao-jornada")).to_have_text("O dado que ninguém assume")
        gov.locator(".mapa-cartao-obst").click()
        expect(pg.locator(".mapa-curso h1")).to_have_text("O dado que ninguém assume")
        expect(pg.locator(".mapa-curso .crono-sub")).to_contain_text("Dois relatórios mostram números diferentes")
        expect(pg.locator(".mapa-curso-chamada .cartao")).to_have_count(1)
        pg.goto(url.split("?")[0] + "#/mapa")
        pg.locator(".mapa-aba", has_text="O chamado").click()
        cap = pg.locator(".mapa-painel:visible")
        # o cartao de cada curso: a caixa de tokens e a trilha SEMPRE visiveis; "Ver os 9 cenarios" (fechado por padrao)
        # abre a lista por nivel. Num curso instalado, os cenarios vem do estado real do aluno (um pedido so, ao abrir).
        pg.goto(url.split("?")[0] + "#/")
        pg.locator(".painel-aluno").wait_for()
        pg.wait_for_timeout(700)   # o resumo chega e redesenha a home; so depois mexer no cartao
        pg.get_by_role("button", name="A Jornada por perfis").click()
        pg.locator(".jornadas-aba", has_text="Fundamentos").first.click()
        card = pg.locator(".cartao", has=pg.locator(".id", has_text=re.compile(r"^liga_teste$"))).first
        expect(card.locator(".tokens-caixa")).to_be_visible()
        expect(card.locator(".vitrine-trilha .caminho .no")).to_have_count(4)
        expect(card.locator(".cenarios-corpo")).to_be_hidden()   # fechado por padrao
        card.get_by_role("button", name="Ver os 9 cenários").click()
        expect(card.locator(".cenarios-corpo .secao-trabalho")).to_have_count(3)   # Junior, Pleno e Senior
        expect(card.locator(".vitrine-trilha")).to_have_class(re.compile(r"\binerte\b"))   # aberto: fileira desativada no cartao tambem
        expect(card.locator(".cenarios-corpo .item")).to_have_count(9)
        expect(card.locator(".cenarios-corpo .acoes-item")).to_have_count(0)   # modo vitrine: sem botoes
        expect(card.locator(".cenarios-corpo .titulo-item", has_text="Quantos clientes compraram 3 vezes")).to_have_count(1)
        foto(pg, "inicial-perfis-cenarios")
        # a MESMA home na visao Mapa: o cartao e o mesmo e o painel segue aberto ao trocar de visao
        pg.get_by_role("button", name="Mapa da Jornada").click()
        pg.locator(".mapa-aba", has_text="O mundo comum").click()
        cardx = pg.locator(".cartao", has=pg.locator(".id", has_text=re.compile(r"^liga_teste$"))).first
        expect(cardx.locator(".cenarios-corpo .item")).to_have_count(9)
        foto(pg, "inicial-mapa-cenarios")
        # o mesmo cartao no celular: a trilha pode quebrar em duas linhas, sem estourar a largura do cartao
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(300)
        cardm = pg.locator(".cartao", has=pg.locator(".id", has_text=re.compile(r"^liga_teste$"))).first
        cardm.locator(".vitrine-trilha").scroll_into_view_if_needed()
        expect(cardm.locator(".cenarios-corpo .item").first).to_be_visible()
        assert cardm.locator(".vitrine-trilha .caminho").evaluate("el => el.scrollWidth <= el.clientWidth + 1"), "a trilha do cartao estoura no celular"
        foto(pg, "inicial-cenarios-celular")
        pg.set_viewport_size({"width": 1440, "height": 900})
        pg.goto(url.split("?")[0] + "#/mapa")
        pg.locator(".mapa-aba", has_text="O chamado").click()
        cap = pg.locator(".mapa-painel:visible")
        # a página do obstáculo: a promessa, o cartão da trilha (os mesmos botões), as duas listas e o passo a passo
        cap.locator(".mapa-cartao-env", has=pg.locator(".id", has_text=re.compile(r"^jornada_dados_modelagem$"))).locator(".mapa-cartao-obst").click()
        expect(pg.locator(".mapa-curso h1")).to_have_text("O faturamento que não bate")
        expect(pg.locator(".mapa-curso .mapa-promessa")).to_be_visible()
        expect(pg.locator(".mapa-curso-chamada .cartao")).to_have_count(1)
        expect(pg.locator(".mapa-aprende li").first).to_be_visible()
        # a vitrine do obstaculo: as MESMAS pecas do Meu trabalho, em modo so-olhar (sem botoes). A caixa de tokens, a
        # trilha dos 4 niveis, o passo a passo e os 9 chamados por nivel, em linguagem de negocio (catalogo: jornada.problemas)
        vit = pg.locator(".mapa-vitrine")
        expect(vit.locator(".tokens-caixa")).to_be_visible()
        expect(vit.locator(".tokens-max")).to_contain_text("o máximo é")
        expect(vit.locator(".caminho .no")).to_have_count(4)
        expect(vit.locator(".secao-trabalho")).to_have_count(4)   # Passo a passo + Junior, Pleno e Senior
        expect(vit.locator(".secao-trabalho", has=pg.locator("h2", has_text="Júnior")).locator(".itens .item")).to_have_count(3)
        expect(vit.locator(".secao-trabalho", has=pg.locator("h2", has_text="Sênior")).locator(".itens .item")).to_have_count(3)
        # a dica de apoio como vitrine: so o chamado j1 tem short no videos.json de teste
        expect(vit.locator(".dica-apoio-vitrine:visible")).to_have_count(1)
        expect(vit.locator(".dica-apoio-vitrine:visible summary")).to_have_text("💡 Dica de apoio (grátis)")
        expect(vit.locator(".titulo-item", has_text="mostra mais de três vezes o que o financeiro fechou")).to_have_count(1)
        expect(vit.locator(".acoes-item")).to_have_count(0)   # modo vitrine: sem botao de acao em cada chamado
        expect(pg.locator("a.mapa-botao")).to_have_attribute("href", "#/d/jornada_dados_modelagem")
        foto(pg, "mapa-curso-pc")
        # revisao PR 48, item 4: no obstáculo de um curso INSTALADO o painel real chega depois, com o máximo SEM as
        # perguntas do Cogno (1.680). A caixa da vitrine mostra sempre o teto do catálogo (d.tokens = 1.805), não cai.
        pg.goto(url.split("?")[0] + "#/mapa/liga_teste")
        vit_lt = pg.locator(".mapa-vitrine")
        expect(vit_lt.locator(".titulo-item", has_text="Quantos clientes compraram 3 vezes")).to_be_visible()   # o painel real chegou
        expect(vit_lt.locator(".tokens-max")).to_contain_text("o máximo é 1.805")
        expect(vit_lt.locator(".tokens-max")).not_to_contain_text("1.680")
        # um gratuito do capítulo 0 também abre a página do obstáculo (nome de jornada, nome oficial e o mesmo cartão)
        pg.goto(url.split("?")[0] + "#/mapa/jornada_sql_do_zero")
        expect(pg.locator(".mapa-curso h1")).to_have_text("A contagem que levava a manhã inteira")
        expect(pg.locator(".mapa-curso .mapa-cartao-oficial")).to_have_text("SQL do zero")
        expect(pg.locator(".mapa-curso-chamada .cartao")).to_have_count(1)
        # a pagina Como a Jornada funciona monta a partir do markdown publicado
        pg.goto(url.split("?")[0] + "#/como")
        expect(pg.locator(".como-pagina h1")).to_have_text("Como a Jornada funciona")
        pg.wait_for_selector(".como-corpo h2")
        expect(pg.locator(".como-corpo h2", has_text="A nota fica com a sua turma")).to_be_visible()
        expect(pg.locator(".como-corpo h3", has_text="Dos professores")).to_be_visible()
        foto(pg, "como-funciona-pc")
        # as mesmas telas no celular
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.goto(url.split("?")[0] + "#/mapa")
        expect(pg.locator(".mapa .mapa-jornadas .jornadas-aba")).to_have_count(5)
        pg.locator(".mapa-aba", has_text="O chamado").click()
        foto(pg, "mapa-celular", full=True)
        pg.goto(url.split("?")[0] + "#/mapa/jornada_dados_modelagem")
        expect(pg.locator(".mapa-curso h1")).to_have_text("O faturamento que não bate")
        expect(pg.locator(".mapa-curso-chamada .cartao")).to_have_count(1)
        # no celular a vitrine aparece inteira e a trilha nao estoura a largura
        expect(pg.locator(".mapa-vitrine .caminho .no")).to_have_count(4)
        expect(pg.locator(".mapa-vitrine .secao-trabalho", has=pg.locator("h2", has_text="Júnior")).locator(".itens .item")).to_have_count(3)
        assert pg.locator(".mapa-vitrine").evaluate("el => el.scrollWidth <= el.clientWidth + 1"), "a vitrine do obstaculo estoura a largura"
        assert pg.locator(".mapa-vitrine .caminho").evaluate("el => el.scrollWidth <= el.clientWidth + 1"), "a trilha do obstaculo estoura a largura"
        foto(pg, "mapa-curso-celular", full=True)
        pg.goto(url.split("?")[0] + "#/como")
        pg.wait_for_selector(".como-corpo h2")
        foto(pg, "como-funciona-celular", full=True)
        pg.set_viewport_size({"width": 1440, "height": 900})
        # revisao PR 48, item 1: o mesmo curso aparece em varios paineis (Modelagem em DE, AE e DBRE). Abrir
        # "Ver os cenarios" num painel abre em TODOS, e os paineis compartilham um unico GET trabalho/<id> (cache).
        instalar_vazio("jornada_dados_modelagem")
        pg.goto(url.split("?")[0] + "#/")
        pg.reload()
        pg.locator(".painel-aluno").wait_for()
        pg.wait_for_timeout(700)
        pg.get_by_role("button", name="A Jornada por perfis").click()
        pg.get_by_role("tab", name=re.compile("Data Engineer")).click()
        mod = pg.locator(".cartao", has=pg.locator(".id", has_text=re.compile(r"^jornada_dados_modelagem$")))
        expect(mod).to_have_count(3)   # as 3 jornadas de carreira com Modelagem, todas montadas
        pg.locator("#jornada-data_engineer .cartao", has=pg.locator(".id", has_text=re.compile(r"^jornada_dados_modelagem$"))).get_by_role("button", name=re.compile("cenários")).click()
        pg.wait_for_timeout(500)
        # abriu nas 3 instancias (mesmo nas abas escondidas), nao so na clicada
        expect(mod.locator(".cenarios-corpo:not([hidden])")).to_have_count(3)
        # um so pedido por curso: redesenhar o inicio reabre as 3 instancias sem repetir o GET
        reqs = []
        pg.on("request", lambda r: reqs.append(r.url))
        pg.evaluate("location.hash = '#/liga'")
        pg.wait_for_timeout(200)
        pg.evaluate("location.hash = '#/'")
        pg.locator(".painel-aluno").wait_for()
        pg.wait_for_timeout(900)
        n_get = len([u for u in reqs if "/api/trabalho/jornada_dados_modelagem" in u])
        assert n_get <= 1, "o inicio pediu trabalho/<id> %d vezes (um por painel; deveria ser 1, em cache)" % n_get
        foto(pg, "cenarios-multipainel")
        remover_curso("jornada_dados_modelagem")
        pg.goto(url.split("?")[0] + "#/")
        pg.reload()
        pg.locator(".painel-aluno").wait_for()
        pg.wait_for_timeout(400)
        # revisao PR 48, item 5: com o painel REAL, um nível sem chamados (nv.total 0) diz "chegam em breve",
        # não "3 chamados" (só o sintético do site mostra 3); e o botão do cartão não promete "9 cenários".
        instalar_vazio("jornada_dados_modelagem")   # instalado, mas sem cenarios: níveis de carreira com 0 chamados
        pg.goto(url.split("?")[0] + "#/mapa/jornada_dados_modelagem")
        pg.reload()
        jr5 = pg.locator(".mapa-vitrine .secao-trabalho", has=pg.locator("h2", has_text="Júnior"))
        expect(jr5.locator(".vazio-nivel")).to_contain_text("chegam em breve")   # painel real: nível vazio
        expect(jr5.locator(".vazio-nivel")).not_to_contain_text("3 chamados")
        pg.goto(url.split("?")[0] + "#/")
        pg.reload()
        pg.locator(".painel-aluno").wait_for()
        pg.wait_for_timeout(700)
        pg.get_by_role("button", name="A Jornada por perfis").click()
        pg.get_by_role("tab", name=re.compile("Data Engineer")).click()
        btn5 = pg.locator("#jornada-data_engineer .cartao", has=pg.locator(".id", has_text=re.compile(r"^jornada_dados_modelagem$"))).get_by_role("button", name=re.compile("cenários"))
        expect(btn5).to_contain_text("Ver os cenários")   # 0 cenários reais: não promete 9
        expect(btn5).not_to_contain_text("9 cenários")
        remover_curso("jornada_dados_modelagem")
        pg.goto(url.split("?")[0] + "#/")
        pg.reload()
        pg.locator(".painel-aluno").wait_for()
        pg.wait_for_timeout(400)
        # fix 1: um extra leva o saldo da disciplina além do teto (1.805). Como o teto é a fórmula, e não o
        # máximo do painel (1.680), o cartão mostra só o X, sem o "de N" (nunca "X de N" com X maior que N).
        pg.goto(url.split("?")[0] + "#/t/" + disciplina_teste.ID)
        pg.fill("#j-codigo", cogno.credito(EMAIL, disciplina_teste.ID, "junior", "extra", 1800))
        pg.get_by_role("button", name="Colar", exact=True).click()
        pg.wait_for_timeout(400)
        pg.goto(url.split("?")[0] + "#/")
        pg.locator(".painel-aluno").wait_for()
        pg.get_by_role("button", name="A Jornada por perfis").click()
        pg.locator(".jornadas-aba", has_text="Fundamentos").click()
        etq_over = pg.locator("#jornada-fundamentos .cartao", has=pg.locator(".id", has_text="liga_teste")).locator(".etiqueta.tokens")
        expect(etq_over).to_contain_text("🪙 1.916")
        expect(etq_over).not_to_contain_text(" de ")
        # os 23 cursos da Fase 3 são instaláveis como os 15 de hoje: cartão normal, com botão Instalar, sem trava
        pg.goto(url.split("?")[0] + "#/")
        pg.locator(".painel-aluno").wait_for()
        pg.get_by_role("button", name="A Jornada por perfis").click()
        pg.get_by_role("tab", name=re.compile("Data Engineer")).click()
        gov = pg.locator("#jornada-data_engineer .cartao", has=pg.locator(".id", has_text=re.compile(r"^jornada_dados_governanca$")))
        expect(gov.get_by_role("button", name="Instalar")).to_have_count(1)
        foto(pg, "app-curso-liberado")
        # a página da disciplina também oferece instalar, como os demais cursos
        pg.goto(url.split("?")[0] + "#/d/jornada_dados_governanca")
        expect(pg.get_by_role("button", name="Instalar esta disciplina")).to_have_count(1)
        erros += site_aluno(nav, foto, tmp)
        erros += site_heroi(nav, foto, tmp)
        erros += site_heroi_cert(nav, foto, tmp)
        erros += codigo_primeiros_passos(nav, foto, tmp)
        erros += instalar_atualiza_o_inicio(nav, foto, tmp)
        erros += cabe_na_tela(nav, foto, tmp)
        erros += atualizar_o_curso(nav, foto, tmp)
        nav.close()
    srv.central.fechar_todas()
    srv.shutdown()
    if erros:
        print("ERROS NA PAGINA:", erros)
        return 1
    return 0


def codigo_primeiros_passos(nav, foto, tmp):
    """Na Jornada instalada, Primeiros passos manda colar o certificado de aluno (pedir por texto não gera o código);
    as outras disciplinas continuam mandando pedir. Devolve os erros da página."""
    import shutil
    from jornada import disciplinas, servidor, trabalho
    pp = "jornada_primeiros_passos"
    casa = tmp / "pp" / "casa"
    antes = {n: os.environ[n] for n in ("JORNADA_HOME", "JORNADA_CONFIG")}
    os.environ.update(JORNADA_HOME=str(casa), JORNADA_CONFIG=str(tmp / "pp" / "cfg"))
    casa.mkdir(parents=True)   # primeiro, nenhum curso com entrega instalado: só um sem entrega, que não conta
    (casa / "jornada_dados_sql").mkdir()
    srv = servidor.criar(0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ctx = nav.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    ctx.add_init_script("localStorage.setItem('jornada.tutorial', '1')")
    pg = ctx.new_page()
    pg.set_default_timeout(20000)
    erros = []
    pg.on("pageerror", lambda e: erros.append(str(e)))
    passos = pg.locator(".apresentacao .lista-passos li")
    onde = "Ainda não tem o certificado? Faça o cadastro em Entrar na Liga (https://sudoers-ai.github.io/#/entrar)."
    chega = ("O código de abertura (começa com OS-) chega no seu privado. Se o Cogno responder no grupo com um link, toque nele e envie a mensagem pronta. Junto com o código vem o convite do seu grupo ou o aviso de que você entrou na lista de espera. O convite é só para você: não repasse.")
    no_oraculo = "a mensagem do seu certificado, inteira, no grupo da Liga ou no privado do Oráculo. "
    cole = "Cole " + no_oraculo + chega + " " + onde                    # com Primeiros passos aberto
    cole_inicio = "Em Primeiros passos, cole " + no_oraculo + chega + " " + onde   # sem curso aberto
    peca = "Este curso ainda não abre nesta fase da Liga. Comece por Primeiros Passos, SQL do zero, Python do zero e Linux do zero, nesta ordem."
    copie = ["Copie o código. Ele começa assim: OS-3T8H…", "No app, abra Meu trabalho na disciplina e cole no campo Código do Cogno."]

    def ate_o_codigo(salvar=False):
        pg.get_by_role("button", name="Próximo ▶").click()
        if salvar:
            pg.fill("#j-nome", "Ana Souza")
            pg.fill("#j-email", EMAIL)
        pg.get_by_role("button", name="Salvar e continuar ▶").click()
        expect(pg.locator(".apresentacao h2")).to_have_text("O código de abertura")

    def fechar():
        pg.get_by_role("button", name="Próximo ▶").click()
        pg.get_by_role("button", name="Começar ▶").click()
        expect(pg.locator(".apresentacao")).to_be_hidden()

    estado = tmp / "pp" / "cfg" / "trabalho.json"

    def da_tela_inicial():
        """Sem cadastro, o «Entrar na Liga» da tela inicial abre a apresentação sem curso aberto."""
        pg.evaluate("location.hash = '#/'")
        pg.reload()
        pg.get_by_role("button", name="Entrar na Liga (Os escolhidos)").click()
        ate_o_codigo(salvar=True)

    def sem_cadastro():
        dados = json.loads(estado.read_text(encoding="utf-8"))
        del dados["aluno"]
        estado.write_text(json.dumps(dados), encoding="utf-8")

    caminho = pg.locator(".caminho-caixa .proximo p")

    def na_tela_inicial():
        pg.evaluate("location.hash = '#/'")
        pg.reload()

    pg.goto("http://127.0.0.1:%d/?t=%s#/" % (srv.server_address[1], srv.token))
    da_tela_inicial()   # nenhum curso com entrega: vale Primeiros passos, e a tela inicial diz o mesmo
    expect(passos).to_have_text([cole_inicio] + copie)
    expect(passos.first.locator("a.externo")).to_have_attribute("href", "https://sudoers-ai.github.io/#/entrar")
    fechar()
    expect(caminho).to_contain_text("Comece por Primeiros passos na Jornada.")
    sem_cadastro()
    disciplina_teste.criar(casa)   # só a outra disciplina instalada: nada de certificado
    da_tela_inicial()
    expect(passos).to_have_text([peca] + copie)
    fechar()
    expect(caminho).to_contain_text(peca)
    sem_cadastro()
    (casa / disciplina_teste.ID).rename(casa / pp)   # agora, só Primeiros passos
    da_tela_inicial()
    expect(passos).to_have_text([cole_inicio] + copie)
    fechar()
    sem_cadastro()
    pg.evaluate("location.hash = '#/t/%s'" % pp)
    pg.reload()
    pg.get_by_role("button", name="Entrar como aluno").click()
    ate_o_codigo(salvar=True)
    expect(passos).to_have_text([cole] + copie)
    foto(pg, "pp-apresentacao")
    fechar()
    expect(pg.locator(".proximo p")).to_have_text(
        "Em Primeiros passos na Jornada, cole " + no_oraculo + chega + " " + onde)
    expect(pg.locator(".proximo p a")).to_have_attribute("href", "https://sudoers-ai.github.io/#/entrar")
    expect(pg.locator(".situacao-linha")).to_have_text(
        "Para começar, cole " + no_oraculo + "Depois cole o código de abertura (começa com OS-) no campo Código do Cogno. " + onde)
    na_tela_inicial()
    expect(caminho).to_have_text(
        "Cole " + no_oraculo + chega + " Depois cole o código em Meu trabalho. Sem ele, as etapas ficam guardadas, "
        "mas ainda não valem tokens. " + onde)
    expect(caminho.locator("a.externo")).to_have_attribute("href", "https://sudoers-ai.github.io/#/entrar")
    expect(pg.locator(".caminho-caixa li.atual small")).to_have_text("envie a mensagem e cole")
    foto(pg, "pp-inicio")
    # as duas instaladas: a tela inicial continua em Primeiros passos, mesmo com a outra primeiro no catalogo
    disciplina_teste.criar(casa)
    na_tela_inicial()
    expect(pg.locator(".caminho-caixa li.atual small")).to_have_text("envie a mensagem e cole")
    # a outra disciplina nao muda
    pg.evaluate("location.hash = '#/t/%s'" % disciplina_teste.ID)
    expect(pg.locator(".proximo p")).to_have_text(peca)
    expect(pg.locator(".situacao-linha")).to_have_text(peca)
    pg.get_by_role("button", name="Como funciona").click()
    ate_o_codigo()
    expect(passos).to_have_text([peca] + copie)
    fechar()
    # com algum codigo ja colado, a apresentacao sem curso aberto volta ao texto de sempre
    d = disciplinas.buscar(disciplinas.carregar_catalogo(), disciplina_teste.ID)
    trabalho.colar_codigo(d, cogno_teste.Cogno().abertura(EMAIL, disciplina_teste.ID, "iniciante",
                                                          dt.date.today() + dt.timedelta(days=30)))
    neutro = "O código do próximo nível chega no seu privado, depois que você entrega a chave com o nível completo."
    na_tela_inicial()
    expect(pg.locator(".caminho-caixa li", has_text="Código do Cogno").locator("small")).to_have_text("código colado")
    pg.evaluate("location.hash = '#/t/%s'" % disciplina_teste.ID)
    pg.get_by_role("button", name="Como funciona").click()
    ate_o_codigo()
    expect(passos).to_have_text([neutro] + copie)
    fechar()
    sem_cadastro()
    da_tela_inicial()
    expect(passos).to_have_text([neutro] + copie)
    fechar()
    # um curso da ordem: o link Certificados fecha a apresentação e mostra a sala
    (casa / disciplina_teste.ID).rename(casa / "jornada_sql_do_zero")
    na_tela_inicial()   # recarrega: a tela precisa saber que o curso foi instalado
    expect(pg.locator(".caminho-caixa")).to_be_visible()
    pg.evaluate("location.hash = '#/t/jornada_sql_do_zero'")
    expect(pg.locator(".proximo p")).to_contain_text("Este curso abre com o certificado de conclusão de Primeiros Passos.")
    pg.get_by_role("button", name="Como funciona").click()
    ate_o_codigo()
    expect(passos.first).to_contain_text("Este curso abre com o certificado de conclusão de Primeiros Passos.")
    foto(pg, "sql-apresentacao")
    passos.first.get_by_role("link", name="Certificados").click()
    expect(pg.locator(".apresentacao")).to_be_hidden()
    expect(pg.locator(".certificados")).to_be_visible()
    foto(pg, "sql-certificados")
    # Primeiros passos concluido e com o credito colado: a tela inicial e o Meu trabalho mandam abrir o SQL com o certificado
    dpp = disciplinas.buscar(disciplinas.carregar_catalogo(), pp)
    lado = cogno_teste.Cogno()
    trabalho.colar_codigo(dpp, lado.abertura(EMAIL, pp, "iniciante", dt.date.today() + dt.timedelta(days=30)))
    for etapa in dpp["avaliacao"]["etapas"]:
        trabalho.registrar_conferencia(dpp, casa / pp, e=str(etapa["e"]), certo=True, mensagem="ok")
    pg.evaluate("location.hash = '#/t/%s'" % pp)
    pg.reload()
    expect(pg.locator(".proximo p")).to_contain_text("Depois de colar o crédito, o seu certificado abre o próximo curso: SQL do zero.")
    trabalho.colar_codigo(dpp, lado.credito(EMAIL, pp, "iniciante", "trabalho", 100))
    pg.reload()
    expect(pg.locator(".proximo p")).to_contain_text("Para abrir o próximo, SQL do zero: em Certificados, clique em Copiar token")
    expect(pg.locator(".proximo").get_by_role("link", name="Ver o certificado")).to_have_attribute("href", "#/liga/certificados")
    foto(pg, "pp-concluido")
    na_tela_inicial()
    expect(caminho).to_contain_text("Agora abra o SQL do zero. Este curso abre com o certificado de conclusão de Primeiros Passos.")
    foto(pg, "inicio-proximo-curso")
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.locator(".caminho-caixa").scroll_into_view_if_needed()
    foto(pg, "inicio-proximo-curso-390")
    ctx.close()
    srv.shutdown()
    srv.central.fechar_todas()
    os.environ.update(antes)
    print("ok  Primeiros passos manda colar o certificado; a outra disciplina não mudou")
    return erros


def _pagina_da_entrada(nav, tmp, pasta, **viewport):
    """Um servidor com casa e configuracao proprias em tmp/pasta (Liga de teste instalada) e uma página nova. Devolve
    (url, casa, contexto, página, erros, desfazer)."""
    from jornada import servidor
    casa = tmp / pasta / "casa"
    antes = {n: os.environ[n] for n in ("JORNADA_HOME", "JORNADA_CONFIG")}
    os.environ.update(JORNADA_HOME=str(casa), JORNADA_CONFIG=str(tmp / pasta / "cfg"))
    disciplina_teste.criar(casa)
    srv = servidor.criar(0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ctx = nav.new_context(reduced_motion="reduce", **viewport)
    pg = ctx.new_page()
    pg.set_default_timeout(20000)
    erros = []
    pg.on("pageerror", lambda e: erros.append(str(e)))

    def desfazer():
        ctx.close()
        srv.shutdown()
        srv.central.fechar_todas()
        os.environ.update(antes)

    return "http://127.0.0.1:%d/?t=%s" % (srv.server_address[1], srv.token), casa, ctx, pg, erros, desfazer


def instalar_atualiza_o_inicio(nav, foto, tmp):
    """Depois de instalar Primeiros passos pelo botão, a tela inicial avança sem recarregar. Devolve os erros da página."""
    import subprocess
    from jornada import trabalho
    pp = "jornada_primeiros_passos"
    repo = tmp / "inst" / "repo"
    repo.mkdir(parents=True)
    (repo / "README.md").write_text("# Primeiros passos de teste\n", encoding="utf-8")
    for args in (["init", "-q"], ["add", "README.md"], ["-c", "user.name=Teste", "-c", "user.email=teste@jornada.invalid", "commit", "-qm", "inicio"]):
        subprocess.run(["git", "-C", str(repo)] + args, check=True)
    catalogo = Path(os.environ["JORNADA_CATALOGO"])
    original = catalogo.read_text(encoding="utf-8")
    cat = json.loads(original)
    next(d for d in cat["disciplinas"] if d["id"] == pp)["repo"] = str(repo)   # clona daqui, sem rede
    catalogo.write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")
    url, casa, ctx, pg, erros, desfazer = _pagina_da_entrada(nav, tmp, "inst", viewport={"width": 1440, "height": 900})
    try:
        import shutil
        shutil.rmtree(casa / disciplina_teste.ID)   # aluno sem nenhum curso instalado
        ctx.add_init_script("localStorage.setItem('jornada.tutorial', '1')")
        trabalho.cadastrar("Ana Souza", EMAIL)
        pg.goto(url)
        agora = pg.locator(".caminho-caixa .rotulo-proximo")
        expect(agora).to_have_text("Agora: Instalar a disciplina")
        pg.get_by_role("button", name="Ver as disciplinas ▾").click()
        cartao = pg.locator(".cartao", has=pg.get_by_text(pp, exact=True)).locator("visible=true").first
        cartao.get_by_role("button", name="Instalar").click()
        pg.locator(".cartao.instalada", has=pg.get_by_text(pp, exact=True)).first.wait_for()
        expect(agora).to_have_text("Agora: Código do Cogno")
        foto(pg, "inicio-depois-de-instalar")
    finally:
        desfazer()
        catalogo.write_text(original, encoding="utf-8")
    return erros


def cabe_na_tela(nav, foto, tmp):
    """Em telas estreitas a página não passa da largura, antes e depois do cadastro e com a saída de um «Conferir»
    aberta, que rola por dentro sem esconder texto (no computador também). Devolve os erros da página."""
    from jornada import trabalho
    cogno = cogno_teste.Cogno()
    passou, erros = [], []
    for largura in (360, 390, 768, 1440):
        url, casa, ctx, pg, erros_da_pagina, desfazer = _pagina_da_entrada(
            nav, tmp, "w%d" % largura, viewport={"width": largura, "height": 844}, is_mobile=largura < 1000, has_touch=largura < 1000)
        makefile = casa / disciplina_teste.ID / "Makefile"   # um Conferir com saída comprida e uma linha que passa de 80 colunas
        makefile.write_text(makefile.read_text(encoding="utf-8").replace(
            "\t@if [ -n \"$(c)\" ]; then", "\t@seq -f 'linha-%03g' 1 60; printf 'x%.0s' $$(seq 1 150); echo FIM-DA-LINHA\n\t@if [ -n \"$(c)\" ]; then", 1),
            encoding="utf-8")

        def agora_no_ar(rota):   # o nome mais longo que o botão «no ar» mostra
            resposta = rota.fetch()
            corpo = resposta.json()
            corpo.update(docker=True, outros=[], disciplinas=[{"id": "jornada_web_crawling", "titulo": "Web Crawling e Ingestão de Dados",
                                                               "no_ar": 3, "subindo": 0, "caidos": 0, "aqui": False, "containers": []}])
            rota.fulfill(response=resposta, json=corpo)

        def medir(onde):
            pg.wait_for_timeout(350)
            x = pg.evaluate("w => ({pagina: document.documentElement.scrollWidth, fora: [...document.querySelectorAll('body *')]"
                            ".filter(e => e.getBoundingClientRect().right > w + 1 && ![...e.children].some(f => f.getBoundingClientRect().right > w + 1))"
                            ".slice(0, 4).map(e => e.tagName + '.' + e.className + ' ' + Math.round(e.getBoundingClientRect().right))})", largura)
            if x["pagina"] > largura:
                passou.append("%d %s: %d %s" % (largura, onde, x["pagina"], x["fora"]))

        def visitar(quando):
            for rota in ("#/", "#/liga", "#/liga/certificados", "#/moedas", "#/como", "#/t/liga_teste", "#/t/liga_teste/entregar"):
                pg.evaluate("h => { location.hash = h; }", rota)
                medir(quando + " " + rota)

        try:
            ctx.route("**/api/agora", agora_no_ar)
            pg.goto(url)
            expect(pg.locator(".apresentacao h2")).to_be_visible()
            medir("tutorial")
            pular = pg.get_by_role("button", name="Pular o tutorial")
            try:
                pular.click(timeout=4000)
            except Exception:   # com a página larga demais, o toque não acerta o botão
                passou.append("%d tutorial: não dá para tocar em «Pular o tutorial»" % largura)
                pular.evaluate("b => b.click()")
            expect(pg.locator("#j-noar")).to_contain_text("Web Crawling")
            visitar("sem cadastro")
            trabalho.cadastrar("Ana Souza", EMAIL)
            trabalho.colar_codigo(disciplinas_do_teste(), cogno.credito(EMAIL, disciplina_teste.ID, "iniciante", "extra", 12345))
            pg.goto(url.replace("/?", "/?w=1&"))
            expect(pg.locator("#j-moedas")).to_contain_text("12")
            visitar("com cadastro")
            foto(pg, "largura-%d" % largura)
            pg.evaluate("location.hash = '#/t/liga_teste'")
            pg.locator(".item", has_text="e=1").get_by_role("button", name="Conferir").click()
            linhas = pg.locator("#j-telas-saida .tela.ativa .xterm-rows")
            expect(linhas).to_contain_text("conferência terminou")   # o fim da saída aparece
            medir("saída de um Conferir")
            s = pg.evaluate("() => { const t = document.querySelector('#j-telas-saida .tela.ativa'), c = document.getElementById('j-telas-saida')"
                            ".getBoundingClientRect(), s = t.querySelector('.xterm-screen').getBoundingClientRect();"
                            " return {direita: s.right - c.right, baixo: s.bottom - c.bottom, altura: c.height, fora: c.bottom - innerHeight}; }")
            if s["direita"] > 1 or s["baixo"] > 1 or s["altura"] < 60 or s["fora"] > 1:
                passou.append("%d saída de um Conferir: texto escondido ou fora da tela %s" % (largura, s))
            foto(pg, "saida-%d" % largura)
            expect(pg.locator("#j-recados .recado")).to_have_count(0, timeout=15000)   # o aviso passageiro sai da frente
            try:                                                # e rola por dentro até o começo
                pg.locator("#j-telas-saida .tela.ativa .xterm-screen").hover(timeout=4000)
                for _ in range(80):
                    pg.mouse.wheel(0, -400)
                    pg.wait_for_timeout(30)
                    if "linha-001" in linhas.text_content():
                        break
                expect(linhas).to_contain_text("linha-001", timeout=1000)
            except Exception:
                passou.append("%d saída de um Conferir: não rola até a primeira linha" % largura)
        finally:
            desfazer()
        erros += erros_da_pagina
    assert not passou, "a página passa da largura:\n" + "\n".join(passou)
    return erros


def atualizar_o_curso(nav, foto, tmp):
    """O diálogo do Atualizar, com um curso de mentira que ganhou versão nova: os arquivos que mudam, os que voltam, o
    aviso de salvar antes e o servidor antigo, que não manda `voltam`. Em 1440 e em 390 de largura o diálogo cabe na
    tela e nome comprido não o alarga. No fim atualiza de verdade. Devolve os erros da página."""
    import shutil
    import subprocess
    comprido = "analise_das_vendas_por_regiao_e_canal_" * 4   # sem espaço nem hífen: o navegador não acha onde quebrar
    muda, volta = "dados/%s.csv" % comprido, "dados/apagado_%s.csv" % comprido
    salve = "Salve e feche os arquivos do curso antes de atualizar."
    ficam = "Você alterou arquivos que também mudaram no curso; ao atualizar, ficam os seus, com uma cópia guardada: "
    recusa = "Você alterou arquivos que também mudaram, e o git vai recusar a atualização até você guardá-los: "
    voltam = "Estes arquivos do curso, que você apagou, voltam: "
    passou, erros = [], []

    def git(pasta, *args):
        subprocess.run(["git", "-C", str(pasta), "-c", "user.name=Teste", "-c", "user.email=teste@jornada.invalid"] + list(args),
                       check=True, stdout=subprocess.DEVNULL)

    def publicar(repo, textos, mensagem):
        for nome, texto in textos.items():
            (repo / nome).write_text(texto, encoding="utf-8")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", mensagem)

    def sem_voltam(rota):   # a resposta do servidor aberto desde antes de atualizar o app
        resposta = rota.fetch()
        corpo = resposta.json()
        del corpo["voltam"]
        rota.fulfill(response=resposta, json=corpo)

    for largura in (1440, 390):
        url, casa, ctx, pg, erros_da_pagina, desfazer = _pagina_da_entrada(
            nav, tmp, "atualizar%d" % largura, viewport={"width": 1440, "height": 900})
        dlg = pg.locator("#j-dialogo")
        botao = pg.locator("#j-lateral button", has_text="Atualizar (git pull)")

        def abrir():   # abaixo de 1100 a coluna do botão some: abre na janela larga e depois a estreita
            pg.set_viewport_size({"width": 1440, "height": 900})
            botao.click()
            expect(dlg).to_be_visible(timeout=20000)
            pg.set_viewport_size({"width": largura, "height": 844})
            expect(dlg.locator("p", has_text=salve)).to_have_text(salve)

        def medir(onde):
            pg.wait_for_timeout(300)
            foto(pg, "atualizar-%s-%d" % (onde.replace(" ", "-"), largura))
            x = pg.evaluate("""() => {
                const d = document.getElementById('j-dialogo'), r = d.getBoundingClientRect(), ruim = [];
                if (document.documentElement.scrollWidth > innerWidth) ruim.push('a página rola para o lado: ' + document.documentElement.scrollWidth);
                if (r.left < 0 || r.top < 0 || r.right > innerWidth || r.bottom > innerHeight) ruim.push('o diálogo sai da tela');
                for (const e of [d, ...d.querySelectorAll('.leia')])
                  if (e.scrollWidth > e.clientWidth) ruim.push((e.className || e.tagName) + ' rola para o lado: ' + e.scrollWidth + ' em ' + e.clientWidth);
                for (const b of d.querySelectorAll('.acoes button')) {
                  b.scrollIntoView({ block: 'nearest' });
                  const q = b.getBoundingClientRect();
                  if (q.left < r.left || q.right > r.right || q.top < r.top || q.bottom > r.bottom) ruim.push('não dá para chegar ao botão ' + b.textContent);
                }
                return ruim; }""")
            passou.extend("%d %s: %s" % (largura, onde, m) for m in x)

        try:
            repo = tmp / ("atualizar%d" % largura) / "repo"
            shutil.move(str(casa / disciplina_teste.ID), str(repo))   # o «GitHub» do curso é esta pasta
            git(repo, "init", "-q")
            publicar(repo, {muda: "curso 1\n", volta: "curso 1\n", "dados/curto.csv": "curso 1\n"}, "inicio")
            meu = casa / disciplina_teste.ID
            git(casa, "clone", "-q", str(repo), str(meu))
            publicar(repo, {muda: "curso 2\n", volta: "curso 2\n", "dados/curto.csv": "curso 2\n"}, "Mudança 1")
            for i in range(2, 11):   # a lista de mudanças mostra 8 e reticências; a última traz o nome comprido
                publicar(repo, {"dados/curto.csv": "curso %d\n" % (i + 1)}, "Mudança %d" % i if i < 10 else "Troca " + comprido)
            (meu / muda).write_text("meu\n", encoding="utf-8")
            (meu / volta).unlink()
            ctx.add_init_script("localStorage.setItem('jornada.tutorial', '1')")
            pg.goto(url + "#/d/" + disciplina_teste.ID)

            # o servidor antigo: a frase de antes, nada de «voltam», e o botão continua a funcionar
            ctx.route("**/novidades", sem_voltam)
            abrir()
            expect(dlg.locator("p", has_text="Você alterou")).to_have_text(recusa + muda)
            expect(dlg).not_to_contain_text("voltam")
            medir("servidor antigo")
            dlg.get_by_role("button", name="Agora não").click()
            expect(dlg).to_be_hidden()
            expect(botao).to_be_enabled()
            ctx.unroute("**/novidades")

            # o servidor de hoje: o que fica, o que volta, e atualiza
            abrir()
            expect(dlg.locator("h2")).to_have_text("O que vai mudar em Liga de teste")
            expect(dlg.locator("p", has_text="Você alterou")).to_have_text(ficam + muda)
            expect(dlg.locator("p", has_text="que você apagou")).to_have_text(voltam + volta)
            expect(dlg.locator("li")).to_have_count(9)
            medir("o que muda")
            dlg.get_by_role("button", name="Atualizar", exact=True).click()
            expect(pg.locator("#j-recados .recado", has_text="Liga de teste atualizada.")).to_be_visible(timeout=30000)
            assert (meu / muda).read_text(encoding="utf-8") == "meu\n", "o arquivo do aluno não ficou"
            assert (meu / volta).read_text(encoding="utf-8") == "curso 2\n", "o arquivo apagado não voltou na versão nova"
            assert (meu / "dados/curto.csv").read_text(encoding="utf-8") == "curso 11\n", "o curso novo não chegou"
            copias = [c.read_text(encoding="utf-8") for c in (casa / "copias_dos_seus_arquivos").rglob("*.csv")]
            assert copias == ["meu\n"], "a cópia do arquivo do aluno: %s" % copias

            # a versão nova que pede leitura antes: o aviso do README também cabe, e só libera o botão depois de lido
            leiame = (repo / "README.md").read_text(encoding="utf-8")
            publicar(repo, {"README.md": leiame + "\n## Leia antes de atualizar\n\nGuarde `%s` e %s.\n" % (muda, muda)}, "Aviso")
            abrir()
            expect(dlg.locator("h2").first).to_have_text("Leia antes de atualizar Liga de teste")
            expect(dlg.locator(".leia")).to_contain_text(muda)
            medir("leia antes")
            expect(dlg.get_by_role("button", name="Atualizar", exact=True)).to_be_disabled()
            dlg.get_by_label("Li o aviso acima").check()
            expect(dlg.get_by_role("button", name="Atualizar", exact=True)).to_be_enabled()
            dlg.get_by_role("button", name="Agora não").click()
            expect(dlg).to_be_hidden()

            # a versão que o curso tirou do GitHub: não abre o diálogo, e a frase não fala em branch
            git(repo, "branch", "-m", "outra")
            pg.set_viewport_size({"width": 1440, "height": 900})
            botao.click()
            expect(pg.locator("#j-recados .recado.erro")).to_contain_text("Esta pasta está numa versão que não existe no GitHub.", timeout=20000)
            expect(dlg).to_be_hidden()
        finally:
            desfazer()
        erros += erros_da_pagina
    assert not passou, "o diálogo do Atualizar não cabe:\n" + "\n".join(passou)
    return erros


def disciplinas_do_teste():
    from jornada import disciplinas
    return disciplinas.buscar(disciplinas.carregar_catalogo(), disciplina_teste.ID)


def site_aluno(nav, foto, tmp):
    """O site da Jornada (a vitrine): o cadastro do aluno gera o certificado de aluno no navegador, no celular, sem
    mandar o e-mail nem o nome a lugar nenhum; a Jornada do Mestre continua igual. Devolve os erros da página."""
    from jornada import site, trabalho
    mestre = {"aluno": {"nome": "Mestre de Teste", "brasao": {"emblema": 2, "cor": 3}, "desde": "2026-02-01T10:00:00",
                        "codigo": cogno_teste.codigo_heroi("mestre.teste@email.com")}, "certificados": [], "resiliencia": 0}
    saida = tmp / "site"
    site.gerar(saida, Path(os.environ["JORNADA_HOME"]), mestre)
    grupo = re.search(r"GRUPO_WHATSAPP = '([^']+)'", (saida / "app.js").read_text(encoding="utf-8")).group(1)

    class Pagina(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(saida), **kw)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pagina)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/" % srv.server_address[1]
    ctx = nav.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")  # um celular
    # o herois.json que o Cogno publica: aqui, um registro falso (dois Heróis, um com o padrinho do outro)
    registro = {"versao": 1, "atualizado_em": "2026-12-17", "herois": [
        {"codigo": "LIGA-AAAAAA", "nome": "Aurora", "titulo": "Aspirante Sênior", "github": "aurora", "padrinho": None, "selo": "SELO0001", "status": "heroi", "desde": "2026-12-16"},
        {"codigo": "LIGA-BBBBBB", "nome": "Breno", "titulo": "Aspirante Pleno", "github": "breno", "padrinho": "LIGA-AAAAAA", "selo": "SELO0002", "status": "heroi", "desde": "2026-12-17"},
        {"codigo": "LIGA-CCCCCC", "nome": "Caio", "status": "saiu", "estado": "aposentado"},
        {"codigo": "LIGA-DDDDDD", "nome": "Dara", "status": "saiu", "estado": "desaparecido"},
        {"codigo": "LIGA-EEEEEE", "nome": "Elis", "status": "saiu", "estado": "memoria"},
        {"codigo": "LIGA-FFFFFF", "nome": "Fausto", "status": "candidato", "estado": "aposentado"}]}
    reg_url = "data:application/json," + quote(json.dumps(registro, ensure_ascii=False))
    ctx.add_init_script("window.JORNADA_HEROIS_URL = %s;" % json.dumps(reg_url))
    ctx.add_init_script("Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: (t) => { window.copiado = t; return Promise.resolve(); }}});")
    pg = ctx.new_page()
    pg.set_default_timeout(20000)
    erros, pedidos = [], []
    pg.on("pageerror", lambda e: erros.append(str(e)))
    pg.on("request", lambda r: pedidos.append(r.method + " " + r.url + " " + (r.post_data or "")))
    principal = pg.locator("#j-principal")

    def tela_do_mestre():
        """A tela inicial com os dados do Mestre ja carregados (a primeira pintura vem antes deles)."""
        pg.wait_for_timeout(800)
        pg.evaluate("location.hash = '#/liga'")
        expect(pg.locator(".liga h1")).to_be_visible()
        pg.evaluate("location.hash = '#/'")
        expect(pg.locator(".painel-aluno h2")).to_have_text("Olá, Mestre")
        expect(pg.locator(".painel-aluno .moedas")).to_be_visible()
        pg.wait_for_timeout(300)
        return principal.inner_text()

    def mesma_tela(antes, depois):
        diferenca = "\n".join(difflib.unified_diff(antes.splitlines(), depois.splitlines(), lineterm="", n=0))
        assert antes == depois, "a tela inicial do Mestre mudou com o cadastro do aluno:\n" + diferenca

    pg.goto(url + "#/")
    inicio = tela_do_mestre()
    # a vitrine do Mestre: o posto mostra o titulo mais alto, nunca «Aspirante · Sênior»
    pg.evaluate("location.hash = '#/liga'")
    expect(pg.locator(".liga-hud .hud-posto")).to_contain_text("Mestre dos Dados · Sênior")
    pg.evaluate("location.hash = '#/'")
    expect(pg.locator(".painel-aluno h2")).to_have_text("Olá, Mestre")
    # a carteira da tela inicial segue a mesma regra do posto: o Mestre não é «Aspirante»
    expect(pg.locator(".carteira").first).to_contain_text("Carteira de Mestre dos Dados")
    entrar = pg.locator(".site-faixa a.site-entrar")
    expect(entrar).to_have_text("Entrar na Liga ▶")
    expect(pg.locator(".site-faixa a.whatsapp")).to_have_attribute("href", grupo)
    entrar.click()
    expect(pg).to_have_url(re.compile("#/entrar$"))
    expect(pg.locator(".entrar h1")).to_have_text("Entre na Liga Sudoers")
    expect(pg.locator(".entrar .abre")).to_have_text("Faça o seu cadastro e receba o seu certificado de aluno. Depois, cole a mensagem do seu certificado, inteira, no grupo da Liga ou no privado do Cogno, o Oráculo da Liga. "
                                                    "O código de abertura (começa com OS-) chega no seu privado. Se o Cogno responder no grupo com um link, toque nele e envie a mensagem pronta. Junto com o código vem o convite do seu grupo ou o aviso de que você entrou na lista de espera. O convite é só para você: não repasse.")
    expect(pg.locator(".entrar .campo-nota").first).to_have_text("Use o mesmo e-mail quando instalar a Jornada: o seu código de herói sai dele. "
                                                                 "O e-mail fica só neste navegador; nada é enviado.")
    # a faixa e obrigatoria, de 1 a 7: a 0 (nao informada) nao aparece
    expect(pg.locator("#j-site-faixa option")).to_have_text(["Escolha"] + list(trabalho.FAIXAS[1:]))
    # as mesmas regras do cadastro da Jornada
    gerar = pg.get_by_role("button", name="Gerar meu certificado")
    pg.get_by_label("Seu nome completo").fill("An")
    gerar.click()
    expect(pg.locator(".campo-erro:visible")).to_have_text("Escreva o seu nome completo, como está na faculdade.")
    pg.get_by_label("Seu nome completo").fill("  Ana   Souza ")
    pg.get_by_label("Seu e-mail").fill("ana@")
    gerar.click()
    expect(pg.locator(".campo-erro:visible")).to_have_text("Este e-mail não parece completo. Exemplo: ana.souza@email.com")
    pg.get_by_label("Seu e-mail").fill(" Ana.Souza@Email.com ")
    gerar.click()
    expect(pg.locator(".campo-erro:visible")).to_have_text("Escolha a sua faixa de idade.")
    pg.get_by_label("Sua faixa de idade").select_option(label="25 a 34 anos")
    # os dois campos opcionais do site: o padrinho (só o AFIL- do Cogno) e o usuário do GitHub
    pg.fill("#j-site-padrinho", "nao-e-um-codigo")
    pg.fill("#j-site-github", "@anasouza")
    gerar.click()
    expect(pg.locator(".campo-erro:visible")).to_contain_text("formato: AFIL-7K2M-9QXA")
    pg.fill("#j-site-padrinho", "liga-aaaaaa")   # o código de herói: o Cogno não o lê
    gerar.click()
    expect(pg.locator(".campo-erro:visible")).to_contain_text("começa com AFIL-")
    pg.fill("#j-site-padrinho", "afil 7k2m 9qxa")
    foto(pg, "site-entrar")
    gerar.click()
    # o navegador chega ao mesmo CERT- que o Python, no dia de hoje
    hoje = dt.date.today()
    token = trabalho.token_aluno(EMAIL, 0, 4, hoje.isoformat())
    expect(pg.locator(".cert-token")).to_have_text(token)
    cartao = pg.locator(".cert.aluno")
    expect(cartao.locator(".cert-rotulo")).to_have_text("Certificado de aluno")
    expect(cartao.locator(".cert-titulo")).to_have_text("Ana Souza")
    expect(cartao).to_contain_text("Recruta da Liga Sudoers")
    expect(cartao).to_contain_text("Código de herói " + cogno_teste.codigo_heroi(EMAIL))
    expect(cartao).to_contain_text("desde " + hoje.strftime("%d/%m/%Y"))
    assert cogno_teste.ler_certificado(token) == {"tipo": "titulo", "heroi": cogno_teste.codigo_heroi(EMAIL), "titulo": 0,
                                                  "nome_titulo": "Recruta", "faixa": 4, "dia": hoje.isoformat()}
    expect(pg.locator(".entrar-passos li")).to_have_text(["Copie a mensagem.", "Entre no grupo da Liga no WhatsApp.",
                                                          "Cole a mensagem no grupo (ou no privado do Oráculo).",
                                                          "O código de abertura (começa com OS-) chega no seu privado. Se o Cogno responder no grupo com um link, toque nele e envie a mensagem pronta. Junto com o código vem o convite do seu grupo ou o aviso de que você entrou na lista de espera. O convite é só para você: não repasse.",
                                                          "Instale a Jornada e faça o cadastro com o mesmo e-mail: é lá que você cola o código de abertura."])
    pg.get_by_role("button", name="Copiar mensagem").click()
    mensagem = ("Sou Ana Souza e entrei na Liga Sudoers como Recruta. Meu certificado de aluno: " + token
                + "\nPadrinho: AFIL-7K2M-9QXA\nGitHub: anasouza")
    assert pg.evaluate("window.copiado") == mensagem, pg.evaluate("window.copiado")
    expect(pg.locator("#j-recados .recado").last).to_have_text("Mensagem copiada.")
    # navegador dentro de outro aplicativo (o do WhatsApp): sem clipboard, negado ou mudo, o jeito antigo copia
    pg.evaluate("""() => { window.velho = document.execCommand.bind(document);
        document.execCommand = (c) => { window.copiado = document.activeElement.value; return window.deixa; }; }""")
    copiar = pg.get_by_role("button", name="Copiar mensagem")
    na_mao = pg.locator("dialog.copiar-na-mao")
    for area in ("undefined", "{writeText: () => Promise.reject(new Error('negado'))}", "{writeText: () => new Promise(() => {})}"):
        pg.evaluate("""() => { window.deixa = true; window.copiado = null; document.getElementById('j-recados').replaceChildren();
            Object.defineProperty(navigator, 'clipboard', {configurable: true, get: () => window.area}); }""")
        pg.evaluate("window.area = %s" % area)
        copiar.click()
        expect(pg.locator("#j-recados .recado")).to_have_text("Mensagem copiada.")
        assert pg.evaluate("window.copiado") == mensagem, area
        expect(na_mao).to_have_count(0)
        # nem o jeito antigo: a mensagem inteira aparece selecionada, para copiar com o dedo
        pg.evaluate("window.deixa = false")
        copiar.click()
        expect(na_mao).to_be_visible()
        expect(na_mao.locator("textarea")).to_have_value(mensagem)
        assert pg.evaluate("(() => { const t = document.querySelector('.copiar-na-mao textarea'); return document.activeElement === t && t.value.slice(t.selectionStart, t.selectionEnd); })()") == mensagem
        caixa = na_mao.bounding_box()
        assert caixa["x"] >= 0 and caixa["x"] + caixa["width"] <= 390, caixa
        if area == "undefined":
            foto(pg, "site-copiar-na-mao")
        na_mao.get_by_role("button", name="Fechar").click()
        expect(na_mao).to_have_count(0)
    # com um diálogo aberto e o botão sem foco (o Safari), a cópia sai de dentro do diálogo; dois toques abrem uma janela só
    pg.evaluate("""() => { window.deixa = true; window.copiado = null; window.area = undefined;
        const d = document.createElement('dialog'); d.id = 'teste-dlg'; document.body.append(d); d.showModal();
        const b = [...document.querySelectorAll('button')].find((x) => x.textContent === 'Copiar mensagem');
        d.append(b.cloneNode(true)); document.activeElement.blur(); b.click(); }""")
    pg.wait_for_function("window.copiado !== null")
    assert pg.evaluate("window.copiado") == mensagem
    pg.evaluate("""() => { document.getElementById('teste-dlg').remove(); window.deixa = false;
        const b = [...document.querySelectorAll('button')].find((x) => x.textContent === 'Copiar mensagem'); b.click(); b.click(); }""")
    expect(na_mao).to_have_count(1)
    na_mao.get_by_role("button", name="Fechar").click()
    pg.evaluate("document.execCommand = window.velho")
    expect(pg.locator(".entrar-aviso")).to_have_count(0)   # com padrinho informado, sem o aviso da indicacao
    expect(pg.locator(".entrar").get_by_role("link", name="💬 Entrar no grupo da Liga")).to_have_attribute("href", grupo)
    expect(entrar).to_have_text("Meu certificado ▶")
    assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "a tela passa da largura do celular"
    assert principal.evaluate("(el) => el.scrollWidth <= el.clientWidth"), "a tela passa da largura do celular"
    foto(pg, "site-certificado")
    # fica só neste navegador, numa chave propria; volta no dia seguinte
    guardado = pg.evaluate("localStorage.getItem('jornada.aluno_site')")
    salvo = json.loads(guardado)
    assert salvo["cert"] == token and "email" not in salvo and EMAIL not in guardado.lower(), salvo   # o e-mail nao fica
    pg.reload()
    expect(pg.locator(".cert-token")).to_have_text(token)
    mesma_tela(inicio, tela_do_mestre())
    # refazer o cadastro apaga a chave e volta ao formulario; ate 12 anos, o certificado sai sem o grupo do WhatsApp
    entrar.click()
    pg.get_by_role("button", name="Refazer o cadastro").click()
    expect(pg.get_by_label("Seu nome completo")).to_have_value("")
    assert pg.evaluate("localStorage.getItem('jornada.aluno_site')") is None
    expect(entrar).to_have_text("Entrar na Liga ▶")
    pg.get_by_label("Seu nome completo").fill("Bruno Lima")
    pg.get_by_label("Seu e-mail").fill("bruno.lima@email.com")
    pg.get_by_label("Sua faixa de idade").select_option(label="até 12 anos")
    gerar.click()
    expect(pg.locator(".cert-token")).to_have_text(trabalho.token_aluno("bruno.lima@email.com", 0, 1, hoje.isoformat()))
    expect(pg.locator(".entrar-kids")).to_have_text("O grupo da Liga é no WhatsApp, que pede 13 anos ou mais. O canal kids da Liga vem aí. "
                                                    "Até lá, guarde o seu certificado e mostre a um responsável.")
    expect(pg.locator(".entrar .whatsapp")).to_have_count(0)
    expect(pg.locator(".entrar-passos")).to_have_count(0)
    expect(pg.get_by_role("button", name="Copiar mensagem")).to_be_visible()
    expect(pg.locator(".entrar-aviso")).to_be_visible()   # sem padrinho, o aviso: os grupos sao so por indicacao
    expect(pg.locator(".entrar-mensagem")).to_contain_text("Padrinho: nenhum")
    expect(pg.locator(".site-faixa a.whatsapp")).to_be_hidden()   # nem o link do grupo na faixa do topo
    foto(pg, "site-certificado-ate-12")
    mesma_tela(inicio, tela_do_mestre())
    # as missoes no site: o codigo de heroi e o do cadastro deste navegador; sem cadastro, nenhum (nunca o do Mestre)
    pg.evaluate("location.hash = '#/liga/missoes'")
    expect(pg.locator(".codigo-heroi code")).to_have_text(trabalho.codigo_heroi("bruno.lima@email.com"))
    guardado = pg.evaluate("localStorage.getItem('jornada.aluno_site')")
    pg.evaluate("localStorage.removeItem('jornada.aluno_site')")
    pg.reload()
    expect(pg.locator(".missoes-caixa .noar-nota").first).to_contain_text("para ter o seu código de herói")
    expect(pg.locator(".codigo-heroi")).to_have_count(0)
    assert not re.search(r"LIGA-[0-9A-Z]{6}", pg.locator(".missoes-caixa").inner_text()), "o site mostra um código que não é do visitante"
    pg.evaluate("(v) => localStorage.setItem('jornada.aluno_site', v)", guardado)
    pg.reload()
    expect(pg.locator(".codigo-heroi code")).to_have_text(trabalho.codigo_heroi("bruno.lima@email.com"))
    pg.evaluate("location.hash = '#/liga/certificados'")   # o texto tambem nao da o codigo do Mestre como "seu"
    expect(pg.locator(".certificados > p").first).to_contain_text("com o seu código de Aspirante e um token único")
    # na Liga do site: o Pergaminho com os dados do Mestre (nada forcado aceso) e o Oraculo leva ao cadastro
    pg.evaluate("location.hash = '#/liga/lenda'")
    expect(pg.locator(".pergaminho-mural .fragmento")).to_have_count(4)
    expect(pg.locator(".pergaminho-mural .fragmento.revelado")).to_have_count(0)
    pg.evaluate("location.hash = '#/liga/oraculo'")
    expect(pg.locator(".oraculo-fale dt").first).to_have_text("Entrar na Liga")
    pg.locator(".oraculo-fale .fale-cadastro a").click()
    expect(pg).to_have_url(re.compile("#/entrar$"))
    # a Cronologia da Jornada no site: a foto carrega, os marcos vem da lista e os links levam a pagina
    pg.evaluate("location.hash = '#/cronologia'")
    expect(pg.locator(".cronologia h1")).to_have_text("A Cronologia da Jornada")
    pg.wait_for_function("document.querySelector('.crono-foto img') && document.querySelector('.crono-foto img').naturalWidth > 0")
    n_marcos = int(pg.locator(".cronologia").get_attribute("data-marcos"))
    expect(pg.locator(".crono-capitulo")).to_have_count(5)
    expect(pg.locator(".crono-marco")).to_have_count(n_marcos)
    expect(pg.locator(".crono-marco").first.locator(".crono-titulo")).to_have_text("O primeiro artigo")
    expect(pg.locator(".crono-marco").last.locator(".crono-titulo")).to_have_text("A Jornada ganha casa")
    expect(pg.locator(".crono-fecho a")).to_have_attribute("href", "#/liga/oraculo")
    foto(pg, "site-cronologia")
    expect(pg.locator(".cronologia .c5-linhagem .c5-saida")).to_have_text("sem permissão — somente Guardiões")
    expect(pg.locator("a.c5-cartao")).to_have_count(0)
    pg.evaluate("location.hash = '#/capitulo6'")
    pg.wait_for_timeout(500)
    expect(pg.locator(".linhagem")).to_have_count(0)
    pg.evaluate("location.hash = '#/mapa'")
    expect(pg.locator(".mapa .c5-mapa .c5-titulo")).to_have_text("⛔ Capítulo 6 — O final — e agora?")
    expect(pg.locator(".mapa .mapa-aba-num")).to_have_text(["1", "2", "3", "4", "5"])
    # o link na pagina inicial do site e na sala A saga da Liga
    pg.evaluate("location.hash = '#/'")
    expect(pg.locator(".inicio-crono a")).to_have_attribute("href", "#/cronologia")
    pg.evaluate("location.hash = '#/liga/saga'")
    expect(pg.locator(".saga-crono a")).to_have_attribute("href", "#/cronologia")
    expect(pg.locator(".saga-podcast a")).to_have_count(2)   # o podcast: o programa e o episodio, sem pontos nem insignia
    foto(pg, "saga-podcast")
    # A Galeria dos Heróis no site: os 5 fundadores da lenda e, do herois.json, os Heróis da Liga com a linhagem
    pg.evaluate("location.hash = '#/herois'")
    expect(pg.locator(".galeria-fundadores .heroi-card")).to_have_count(5)
    expect(pg.locator(".heroi-card.origem")).to_contain_text("Herói de origem")
    expect(pg.locator(".galeria-fundadores .heroi-card.estado-desaparecido")).to_contain_text("Desaparecido · paradeiro desconhecido")
    expect(pg.locator(".galeria-fundadores .heroi-card.estado-memoria")).to_contain_text("Em memória")
    expect(pg.locator(".galeria-herois .heroi-card")).to_have_count(5)   # 2 Heróis ativos e 3 registros reduzidos de quem saiu
    expect(pg.locator(".galeria-herois .heroi-linhagem").last).to_contain_text("Sudoers › Aurora › Breno")
    # os registros reduzidos de quem saiu mostram o estado como os fundadores; "em memória" não leva a página
    expect(pg.locator(".galeria-herois .heroi-card.estado-aposentado")).to_contain_text("Aposentado")
    expect(pg.locator(".galeria-herois .heroi-card.estado-desaparecido")).to_contain_text("Desaparecido · paradeiro desconhecido")
    expect(pg.locator(".galeria-herois .heroi-card.estado-memoria")).to_contain_text("Em memória")
    expect(pg.locator(".galeria-herois .heroi-card.estado-memoria a")).to_have_count(0)
    # os registros completos (sem a chave "estado") ficam como hoje: com a linhagem
    expect(pg.locator(".galeria-herois .heroi-card.heroi-liga:not([class*=estado-])")).to_have_count(2)
    # fix 2: só entram 'heroi' e os reduzidos de quem saiu; um 'candidato' (mesmo com estado) não aparece,
    # e o status interno cru ("saiu") nunca é mostrado ao aluno — só o rótulo amigável (ROTULO_ESTADO)
    expect(pg.locator(".galeria-herois")).not_to_contain_text("Fausto")
    expect(pg.locator(".galeria-herois")).not_to_contain_text("candidato")
    expect(pg.locator(".galeria-herois")).not_to_contain_text("saiu")
    foto(pg, "site-galeria")
    # as 5 páginas dos fundadores (modo Herói), com a classe e o papel na lenda no lugar do progresso.
    # fotos no celular (este contexto) e no computador (um contexto novo), para o dono conferir antes de publicar.
    fundadores = ["sudoers", "capitao-manza", "a-fera", "thalyra", "aelthar"]
    for slug in fundadores:
        pg.evaluate("location.hash = '#/herois/%s'" % slug)
        expect(pg.locator(".heroi-pagina .heroi-faixa b").first).to_be_visible()
        expect(pg.locator(".heroi-pagina .heroi-linhagem")).to_contain_text("Herói de origem")
        expect(pg.locator(".heroi-papel")).to_contain_text("O papel na lenda")
        pg.wait_for_timeout(150)
        foto(pg, "fundador-%s-celular" % slug)
    ctxd = nav.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    pgd = ctxd.new_page()
    pgd.set_default_timeout(20000)
    pgd.on("pageerror", lambda e: erros.append(str(e)))
    pgd.goto(url + "#/herois")
    expect(pgd.locator(".galeria-fundadores .heroi-card")).to_have_count(5)
    pgd.wait_for_timeout(300)
    foto(pgd, "galeria", full=True)
    for slug in fundadores:
        pgd.evaluate("location.hash = '#/herois/%s'" % slug)
        expect(pgd.locator(".heroi-pagina .heroi-faixa b").first).to_be_visible()
        pgd.wait_for_timeout(150)
        foto(pgd, "fundador-%s" % slug)
    ctxd.close()
    # o Meu trabalho no site (#/t/<id>): a MESMA tela em modo vitrine (sem botoes), tudo concluido, com o convite
    # para instalar no fim. O curso de teste nao tem jornada.problemas (gratuito): mostra "3 chamados" por nivel, sem titulos.
    pg.evaluate("location.hash = '#/t/liga_teste'")
    expect(pg.locator(".trabalho.vitrine h1")).to_have_text("Liga de teste")
    expect(pg.locator(".trabalho.vitrine .tokens-caixa")).to_be_visible()
    expect(pg.locator(".trabalho.vitrine .tokens-max")).to_contain_text("o máximo é")
    expect(pg.locator(".trabalho.vitrine .caminho .no")).to_have_count(4)
    expect(pg.locator(".trabalho.vitrine .caminho .no.feito")).to_have_count(4)   # o Mestre: tudo concluido
    expect(pg.locator(".trabalho.vitrine .trilha-100-faixa")).to_contain_text("Trilha 100% concluída")
    # revisao PR 48, item 2: a vitrine do site é sintética (sem data real): não inventa "concluída em DD/MM/AAAA"
    expect(pg.locator(".trabalho.vitrine .trilha-100-faixa")).not_to_contain_text("concluída em")
    expect(pg.locator(".trabalho.vitrine .trilha-100-faixa")).not_to_contain_text(re.compile(r"\d{2}/\d{2}/\d{4}"))
    expect(pg.locator(".trabalho.vitrine .secao-trabalho", has=pg.locator("h2", has_text="Júnior")).locator(".vazio-nivel")).to_have_text("3 chamados")
    expect(pg.locator(".trabalho.vitrine .acoes-item")).to_have_count(0)   # modo vitrine: sem botoes
    expect(pg.locator(".trabalho.vitrine .codigo-caixa")).to_have_count(0)   # nem o campo de codigo nem a entrega
    expect(pg.locator(".vitrine-convite")).to_contain_text("Instale a Jornada")
    expect(pg.locator("#j-principal")).not_to_contain_text(re.compile("moeda", re.I))
    assert pg.locator("#j-principal").evaluate("el => el.scrollWidth <= el.clientWidth + 1"), "o Meu trabalho no site estoura a largura do celular"
    foto(pg, "site-meu-trabalho")
    # a dica de apoio como vitrine: o chamado j1 do curso com titulos de negocio mostra o short e o artigo, grátis
    pg.evaluate("location.hash = '#/t/jornada_dados_ingestao'")
    dica = pg.locator(".trabalho.vitrine .dica-apoio-vitrine:visible")
    expect(dica).to_have_count(1)
    dica.locator("summary").click()
    expect(dica).to_contain_text("Grátis: explica o conceito por trás do chamado, não a resposta.")
    expect(dica).to_contain_text("Por que o JOIN duplica linhas?")
    expect(dica).to_contain_text("Chaves e junções, sem mistério")
    assert pg.locator("#j-principal").evaluate("el => el.scrollWidth <= el.clientWidth + 1"), "a dica de apoio estoura a largura do celular"
    dica.scroll_into_view_if_needed()
    foto(pg, "site-dica-de-apoio")
    # a Bilingue na lista de insignias do site (todas ganhas no nivel do Mestre)
    pg.evaluate("location.hash = '#/liga'")
    expect(pg.locator(".insignias li.falta", has_text="Bilíngue")).to_have_count(1)   # nem o Mestre a tem: o desafio ainda nao comecou
    # a insignia Mestre dos Dados tem o SU de Sudoers dentro, no verde das outras, 25% menor (antes o hexagono ia vazio)
    expect(pg.locator(".insignias li.ganhou", has_text="Mestre dos Dados").locator("svg g[stroke='#3DFF8F'][transform*='scale(.75)']").first).to_be_attached()
    assert pg.locator(".insignias li.ganhou", has_text="Mestre dos Dados").locator("svg g[stroke='#3DFF8F'] path").count() == 2, "o SU tem duas letras"
    # a trilha no topo do roteiro (#/d/liga_teste/) no site: as mesmas pecas da vitrine, tudo concluido, fechado por padrao
    pg.evaluate("location.hash = '#/d/liga_teste/'")
    expect(pg.locator(".roteiro .md h1")).to_be_visible()
    rt = pg.locator(".roteiro-trilha")
    expect(rt).to_be_visible()
    expect(rt.locator(".tokens-caixa")).to_be_visible()
    expect(rt.locator(".vitrine-trilha .caminho .no")).to_have_count(4)
    expect(rt.locator(".vitrine-trilha .caminho .no.feito")).to_have_count(4)   # o Mestre: tudo concluido
    expect(rt.locator(".cenarios-corpo")).to_be_hidden()
    rt.get_by_role("button", name=re.compile("cenários")).click()
    expect(rt.locator(".cenarios-corpo .secao-trabalho")).to_have_count(3)
    expect(rt.locator(".vitrine-trilha")).to_have_class(re.compile(r"\binerte\b"))   # aberto: fileira desativada (site/vitrine)
    expect(pg.locator(".roteiro-trilha .acoes-item")).to_have_count(0)   # modo vitrine: sem botoes de acao
    assert pg.locator("#j-principal").evaluate("el => el.scrollWidth <= el.clientWidth + 1"), "a trilha do roteiro estoura a largura do celular"
    # numa pagina interna do roteiro a trilha nao aparece (so no inicio)
    pg.evaluate("location.hash = '#/d/liga_teste/trilha/1/README.md'")
    expect(pg.locator(".roteiro .md h1")).to_be_visible()
    expect(pg.locator(".roteiro-trilha")).to_have_count(0)
    # o short da etapa tambem no site (o mesmo videos.json, em dados/videos.json): toca ali mesmo
    pg.route("https://www.youtube-nocookie.com/**", lambda r: r.fulfill(content_type="text/html", body="<p>video de mentira</p>"))
    pg.evaluate("location.hash = '#/d/liga_teste/trilha/2/README.md'")
    expect(pg.locator(".roteiro .md h1")).to_contain_text("Etapa 2")
    expect(pg.locator(".videos-etapa")).to_contain_text("Por que a primeira consulta devolve tudo?")
    pg.locator(".videos-etapa .video-cartao-abrir").click()
    expect(pg.locator(".videos-etapa iframe")).to_have_attribute("src", re.compile(r"^https://www\.youtube-nocookie\.com/embed/CurtoEtapa02\?"))
    assert pg.locator("#j-principal").evaluate("el => el.scrollWidth <= el.clientWidth + 1"), "o short da etapa estoura a largura do celular"
    pg.wait_for_timeout(300)
    foto(pg, "site-roteiro-short-da-etapa", full=True)
    pg.evaluate("location.hash = '#/t/liga_teste'")
    # revisao PR 48, item 3: um curso com etapas extra (Modelagem DS: 9 etapas, 3 extra) conta no Iniciante só as
    # 6 que valem token, como o trabalho.py — não 9. O nó Iniciante da trilha mostra "6 de 6", nunca "9 de 9".
    pg.evaluate("location.hash = '#/t/jornada_dados_modelagem_ds'")
    expect(pg.locator(".trabalho.vitrine h1")).to_be_visible()
    ini = pg.locator(".trabalho.vitrine .caminho .no", has=pg.locator(".no-nome", has_text="Iniciante"))
    expect(ini.locator(".no-sub")).to_contain_text("6 de 6")
    expect(ini.locator(".no-sub")).not_to_contain_text("9 de 9")
    # a mesma tela no computador, para o dono conferir antes de publicar
    ctxt = nav.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    pgt = ctxt.new_page()
    pgt.set_default_timeout(20000)
    pgt.goto(url + "#/t/liga_teste")
    expect(pgt.locator(".trabalho.vitrine .tokens-caixa")).to_be_visible()
    expect(pgt.locator(".vitrine-convite")).to_contain_text("Instale a Jornada")
    pgt.wait_for_timeout(200)
    foto(pgt, "site-meu-trabalho-pc", full=True)
    ctxt.close()
    pg.evaluate("location.hash = '#/'")
    pg.wait_for_timeout(200)
    # nada foi para servidor nenhum: nenhuma requisicao levou o e-mail nem o nome
    proibidos = {f(x).lower() for x in (EMAIL, "Ana Souza", "bruno.lima@email.com", "Bruno Lima") for f in (str, quote, quote_plus)}
    vazou = [r for r in pedidos if any(x in r.lower() for x in proibidos)]
    assert not vazou and pedidos, vazou
    assert not [r for r in pedidos if not r.startswith("GET ")], pedidos
    print("ok  o site gerou o certificado de aluno no navegador; %d requisições, nenhuma com o e-mail ou o nome" % len(pedidos))
    ctx.close()
    srv.shutdown()
    return erros


def site_heroi(nav, foto, tmp):
    """O modo Herói: o site de um fork (heroi.json por cima do mestre.json). A página lê o herois.json central e,
    pelo status e github do registro e pelo dono do fork, mostra um de quatro estados: Herói validado, Aluno da Liga
    (com ou sem padrinho) ou Página não reconhecida pela Liga. Só o estado Herói diz «Herói» e mostra título."""
    from jornada import site
    heroi = {"nome": "Capitão Manza", "titulo": "Mestre dos Dados",
             "frase": "Prevê o bug antes de ele acontecer e já cria a contramedida.",
             "brasao": {"emblema": 5, "cor": 1}, "codigo": "LIGA-BBD501", "selo": "ABCD1234"}
    mestre = {"aluno": {"nome": "Capitão Manza", "brasao": {"emblema": 5, "cor": 1}, "desde": "2026-03-01T10:00:00",
                        "codigo": heroi["codigo"]}, "certificados": [], "resiliencia": 0}
    saida = tmp / "site_heroi"
    site.gerar(saida, Path(os.environ["JORNADA_HOME"]), mestre, heroi)

    class Pagina(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(saida), **kw)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pagina)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/" % srv.server_address[1]
    sudoers = {"codigo": "LIGA-SUDOER", "nome": "Sudoers", "status": "heroi", "titulo": "Guardião Supremo", "github": "sudoers-ai", "padrinho": None, "selo": "SUDOERS1", "desde": "2026-12-16"}
    heroi_reg = {"codigo": "LIGA-BBD501", "nome": "Capitão Manza", "status": "heroi", "titulo": "Recruta", "github": "capitaomanza", "padrinho": "LIGA-SUDOER", "selo": "ABCD1234", "desde": "2026-12-17"}
    # o aluno também traz github (o dono do fork); sem github que bata, a página é "não reconhecida"
    aluno_reg = {"codigo": "LIGA-BBD501", "nome": "Capitão Manza", "status": "aluno", "titulo": "Aspirante Júnior", "github": "capitaomanza", "padrinho": "LIGA-SUDOER", "desde": "2026-12-17"}
    aluno_sem = {"codigo": "LIGA-BBD501", "nome": "Capitão Manza", "status": "aluno", "github": "capitaomanza", "padrinho": None, "desde": "2026-12-17"}
    aluno_sem_github = {"codigo": "LIGA-BBD501", "nome": "Capitão Manza", "status": "aluno", "padrinho": "LIGA-SUDOER", "desde": "2026-12-17"}

    def reg_url(manza):
        herois = [sudoers] + ([manza] if manza else [])
        return "data:application/json," + quote(json.dumps({"versao": 1, "atualizado_em": "2026-12-17", "herois": herois}, ensure_ascii=False))

    erros = []

    def abrir(dono, viewport, manza):
        ctx = nav.new_context(viewport=viewport, reduced_motion="reduce")
        ctx.add_init_script("window.JORNADA_HEROIS_URL = %s; window.JORNADA_HEROI_DONO = %s;" % (json.dumps(reg_url(manza)), json.dumps(dono)))
        pg = ctx.new_page()
        pg.set_default_timeout(20000)
        pg.on("pageerror", lambda e: erros.append(str(e)))
        pg.goto(url + "#/")
        pg.wait_for_timeout(900)
        return ctx, pg

    # (a) Herói validado: status heroi e o github do registro (capitaomanza) é o dono do fork
    ctx, pg = abrir("capitaomanza", {"width": 1440, "height": 900}, heroi_reg)
    expect(pg.locator(".heroi-faixa b").first).to_have_text("Capitão Manza")
    expect(pg.locator(".site-faixa")).to_contain_text("Você está vendo a Jornada de Capitão Manza, um Herói da Liga Sudoers")
    expect(pg.locator(".fork-abre")).to_contain_text("um Herói da Liga Sudoers, a sua Jornada no nível máximo")
    expect(pg.locator(".heroi-estado.validado")).to_contain_text("validado pelo Cogno")
    expect(pg.locator(".heroi-faixa small").first).to_have_text("Recruta")   # título do registro, não o do heroi.json
    expect(pg.locator(".carteira-posto")).to_have_text("Recruta")            # a carteira mostra o título do registro
    expect(pg.locator(".heroi-faixa .heroi-linhagem")).to_contain_text("Sudoers")
    expect(pg.locator(".heroi-faixa .heroi-linhagem")).to_contain_text("Capitão Manza")
    expect(pg.locator(".heroi-padrinho")).to_contain_text("Padrinho: Sudoers")
    expect(pg.locator(".heroi-padrinho")).to_contain_text("Guardião Supremo")   # o título do padrinho
    expect(pg.locator(".heroi-selo")).to_contain_text("Selo ABCD1234")   # a linha do selo só aparece no Herói validado
    foto(pg, "heroi-fork-validado")
    ctx.close()
    ctx, pg = abrir("capitaomanza", {"width": 390, "height": 844}, heroi_reg)
    expect(pg.locator(".heroi-estado.validado")).to_contain_text("validado pelo Cogno")
    foto(pg, "heroi-fork-validado-celular")
    ctx.close()
    # (b) Aluno da Liga com padrinho: «aluno da Liga», título do registro, sem a palavra «Herói» na faixa nem na carteira
    ctx, pg = abrir("capitaomanza", {"width": 1440, "height": 900}, aluno_reg)
    expect(pg.locator(".heroi-estado.aluno")).to_contain_text("Aluno da Liga")
    expect(pg.locator(".heroi-estado.aluno")).to_contain_text("afilhado de Sudoers")
    expect(pg.locator(".site-faixa")).to_contain_text("um aluno da Liga Sudoers")
    expect(pg.locator(".site-faixa")).not_to_contain_text("Herói")
    expect(pg.locator(".fork-abre")).not_to_contain_text("Herói")
    expect(pg.locator(".fork-abre")).not_to_contain_text("nível máximo")
    expect(pg.locator(".carteira")).not_to_contain_text("Herói")
    expect(pg.locator(".carteira-posto")).to_have_text("Aspirante Júnior")   # título do registro na carteira
    expect(pg.locator(".heroi-padrinho")).to_contain_text("Padrinho: Sudoers · Guardião Supremo")
    expect(pg.locator(".heroi-selo")).to_be_hidden()   # aluno não mostra a linha do selo
    foto(pg, "heroi-fork-aluno")
    ctx.close()
    ctx, pg = abrir("capitaomanza", {"width": 390, "height": 844}, aluno_reg)
    expect(pg.locator(".heroi-estado.aluno")).to_contain_text("afilhado de Sudoers")
    expect(pg.locator(".site-faixa")).not_to_contain_text("Herói")
    foto(pg, "heroi-fork-aluno-celular")
    ctx.close()
    # (c) Aluno da Liga sem padrinho: a carteira mostra só o nome (registro sem título), sem «Herói»
    ctx, pg = abrir("capitaomanza", {"width": 1440, "height": 900}, aluno_sem)
    expect(pg.locator(".heroi-estado.aluno")).to_contain_text("sem padrinho")
    expect(pg.locator(".site-faixa")).to_contain_text("um aluno da Liga Sudoers")
    expect(pg.locator(".site-faixa")).not_to_contain_text("Herói")
    expect(pg.locator(".carteira")).not_to_contain_text("Herói")
    expect(pg.locator(".carteira-posto")).to_be_hidden()   # registro sem título: a carteira mostra só o nome
    expect(pg.locator(".heroi-selo")).to_be_hidden()   # aluno sem padrinho não mostra a linha do selo
    foto(pg, "heroi-fork-aluno-sem")
    ctx.close()
    # (d) Página não reconhecida: código fora do registro — sem «Herói» nem título
    ctx, pg = abrir("capitaomanza", {"width": 1440, "height": 900}, None)
    expect(pg.locator(".heroi-estado.nao-reconhecida")).to_contain_text("não reconhecida")
    expect(pg.locator(".site-faixa")).not_to_contain_text("Herói")
    expect(pg.locator(".fork-abre")).not_to_contain_text("Herói")
    expect(pg.locator(".carteira")).not_to_contain_text("Herói")
    expect(pg.locator(".carteira-posto")).to_be_hidden()
    expect(pg.locator(".heroi-selo")).to_be_hidden()   # página não reconhecida não mostra a linha do selo
    foto(pg, "heroi-fork-nao-reconhecida")
    ctx.close()
    # (d) não reconhecida quando o github do registro é de outra pessoa
    ctx, pg = abrir("outrapessoa", {"width": 1440, "height": 900}, heroi_reg)
    expect(pg.locator(".heroi-estado.nao-reconhecida")).to_contain_text("não reconhecida")
    ctx.close()
    # (d) não reconhecida quando o registro do aluno não tem github
    ctx, pg = abrir("capitaomanza", {"width": 1440, "height": 900}, aluno_sem_github)
    expect(pg.locator(".heroi-estado.nao-reconhecida")).to_contain_text("não reconhecida")
    expect(pg.locator(".site-faixa")).not_to_contain_text("Herói")
    ctx.close()
    srv.shutdown()
    print("ok  o site do fork mostrou os quatro estados (status + github) e só o Herói diz «Herói» e título")
    return erros


def site_heroi_cert(nav, foto, tmp):
    """O Certificado de Herói no site (#/heroi): o aluno cola o código de Herói (um BRASAO- tipo decisão, valor
    reservado 16383, que o Cogno entrega). O site confere que o código de herói dentro dele é o do cadastro (aqui,
    o do e-mail informado) e mostra o certificado; recusa quando o código é de outro e-mail ou está trocado."""
    from jornada import site, trabalho
    mestre = {"aluno": {"nome": "Mestre de Teste", "brasao": {"emblema": 2, "cor": 3}, "desde": "2026-02-01T10:00:00",
                        "codigo": cogno_teste.codigo_heroi("mestre.teste@email.com")}, "certificados": [], "resiliencia": 0}
    saida = tmp / "site_cert"
    site.gerar(saida, Path(os.environ["JORNADA_HOME"]), mestre)

    class Pagina(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(saida), **kw)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pagina)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/" % srv.server_address[1]
    email = "recruta.teste@liga.test"
    codigo_heroi = cogno_teste.Cogno(semente=7).brasao(email, "decisao", trabalho.VALOR_HEROI)
    liga = trabalho.codigo_heroi(email)   # LIGA-… do mesmo e-mail
    registro = {"versao": 1, "atualizado_em": "2026-12-17", "herois": [
        {"codigo": "LIGA-SUDOER", "nome": "Sudoers", "status": "heroi", "github": "sudoers-ai", "padrinho": None, "selo": "SUDOERS1", "desde": "2026-12-16"},
        {"codigo": liga, "nome": "Nova Heroína", "status": "heroi", "titulo": "Aspirante Júnior", "github": "novaheroina",
         "padrinho": "LIGA-SUDOER", "selo": "NOVA0001", "desde": "2026-12-17"}]}
    reg_url = "data:application/json," + quote(json.dumps(registro, ensure_ascii=False))
    erros = []

    def abrir(viewport):
        ctx = nav.new_context(viewport=viewport, reduced_motion="reduce")
        ctx.add_init_script("window.JORNADA_HEROIS_URL = %s;" % json.dumps(reg_url))
        pg = ctx.new_page()
        pg.set_default_timeout(20000)
        pg.on("pageerror", lambda e: erros.append(str(e)))
        pg.goto(url + "#/heroi")
        pg.wait_for_timeout(500)
        return ctx, pg

    # válido: o código de Herói e o e-mail são do mesmo código de herói
    ctx, pg = abrir({"width": 1440, "height": 900})
    pg.fill("#j-heroi-codigo", codigo_heroi)
    pg.fill("#j-heroi-email", email)
    pg.get_by_role("button", name="Gerar meu Certificado de Herói").click()
    expect(pg.locator(".cert.heroi")).to_be_visible()
    expect(pg.locator(".cert.heroi .cert-titulo")).to_have_text("Nova Heroína")
    expect(pg.locator(".cert.heroi")).to_contain_text(liga)
    expect(pg.locator(".cert.heroi")).to_contain_text("Aspirante Júnior")
    expect(pg.locator(".cert.heroi")).to_contain_text("Apadrinhado por Sudoers")
    foto(pg, "heroi-cert-validado")
    ctx.close()
    ctx, pg = abrir({"width": 390, "height": 844})
    pg.fill("#j-heroi-codigo", codigo_heroi)
    pg.fill("#j-heroi-email", email)
    pg.get_by_role("button", name="Gerar meu Certificado de Herói").click()
    expect(pg.locator(".cert.heroi")).to_be_visible()
    foto(pg, "heroi-cert-validado-celular")
    ctx.close()
    # o padrinho veio num AFIL- (uso único) e o registro ainda não tem o Herói: a mensagem leva o código na forma do Cogno,
    # e o certificado não mostra o código nem diz «Sem padrinho»
    ctx = nav.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
    ctx.add_init_script("window.JORNADA_HEROIS_URL = 'data:application/json,' + encodeURIComponent('{\"versao\": 1, \"herois\": []}');")
    pg = ctx.new_page()
    pg.set_default_timeout(20000)
    pg.on("pageerror", lambda e: erros.append(str(e)))
    pg.goto(url + "#/entrar")
    pg.get_by_label("Seu nome completo").fill("Recruta de Teste")
    pg.get_by_label("Seu e-mail").fill(email)
    pg.get_by_label("Sua faixa de idade").select_option(label="25 a 34 anos")
    pg.fill("#j-site-padrinho", "afil sr5b fwqs")
    pg.locator(".entrar-form button[type=submit], .entrar-form .botao").first.click()
    expect(pg.locator(".entrar-mensagem")).to_contain_text("Padrinho: AFIL-SR5B-FWQS")
    expect(pg.locator(".entrar-aviso")).to_have_count(0)
    pg.evaluate("location.hash = '#/heroi'")
    pg.fill("#j-heroi-codigo", codigo_heroi)
    pg.get_by_role("button", name="Gerar meu Certificado de Herói").click()
    expect(pg.locator(".cert.heroi")).to_be_visible()
    expect(pg.locator(".cert.heroi")).not_to_contain_text("AFIL")
    expect(pg.locator(".cert.heroi")).not_to_contain_text("padrinho")
    ctx.close()
    # inválido: o código é de um código de herói, o e-mail é de outro
    ctx, pg = abrir({"width": 1440, "height": 900})
    pg.fill("#j-heroi-codigo", codigo_heroi)
    pg.fill("#j-heroi-email", "outra.pessoa@liga.test")
    pg.get_by_role("button", name="Gerar meu Certificado de Herói").click()
    pg.wait_for_timeout(300)
    expect(pg.locator(".entrar-form .campo-erro").first).to_be_visible()
    expect(pg.locator(".cert.heroi")).to_have_count(0)
    foto(pg, "heroi-cert-invalido")
    ctx.close()
    # inválido: um texto que não é um código de Herói
    ctx, pg = abrir({"width": 1440, "height": 900})
    pg.fill("#j-heroi-codigo", "isto nao e um codigo de heroi")
    pg.fill("#j-heroi-email", email)
    pg.get_by_role("button", name="Gerar meu Certificado de Herói").click()
    pg.wait_for_timeout(300)
    expect(pg.locator(".entrar-form .campo-erro").first).to_be_visible()
    expect(pg.locator(".cert.heroi")).to_have_count(0)
    ctx.close()
    # inválido: uma insígnia comum de professor (BRASAO- decisão, valor 0) não é código de Herói
    prof = cogno_teste.Cogno(semente=8).brasao(email, "decisao", 0)
    ctx, pg = abrir({"width": 1440, "height": 900})
    pg.fill("#j-heroi-codigo", prof)
    pg.fill("#j-heroi-email", email)
    pg.get_by_role("button", name="Gerar meu Certificado de Herói").click()
    pg.wait_for_timeout(300)
    expect(pg.locator(".entrar-form .campo-erro").first).to_be_visible()
    expect(pg.locator(".cert.heroi")).to_have_count(0)
    ctx.close()
    srv.shutdown()
    print("ok  o Certificado de Herói leu o BRASAO- válido e recusou o inválido")
    return erros


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
