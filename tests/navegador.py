"""O aluno de verdade, num navegador de verdade: instala, le, roda um comando, usa o terminal.

    python tests/navegador.py "http://localhost:4747/?t=..."

Usa uma disciplina que nao precisa de Docker. Precisa do Playwright e do Chrome.
"""
import re
import sys

from playwright.sync_api import sync_playwright

ID = "system_design_banco"


def main(url: str) -> int:
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="chrome", headless=True)
        pg = nav.new_page(viewport={"width": 1400, "height": 900})
        pg.set_default_timeout(60000)
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        pg.goto(url, wait_until="domcontentloaded")
        pg.get_by_role("button", name="Pular o tutorial").click()  # abre sozinho na primeira vez
        pg.get_by_role("button", name="A Jornada por perfis").click()  # a home abre no Mapa; as jornadas de carreira ficam na visao por perfis
        pg.get_by_role("tab", name=re.compile("DBRE")).click()  # as jornadas ficam em abas
        cartao = pg.locator(".cartao", has=pg.get_by_text(ID, exact=True))
        cartao.get_by_role("button", name="Instalar").click()
        pg.locator(".cartao.instalada", has=pg.get_by_text(ID, exact=True)).wait_for(timeout=120000)
        print("ok  instalou", ID)
        cartao.get_by_role("link", name="Abrir").click()
        pg.locator(".md h1").first.wait_for()
        print("ok  roteiro:", pg.locator(".md h1").first.inner_text().strip()[:40].encode("ascii", "replace").decode())
        pg.locator(".comando", has=pg.get_by_text("ajuda", exact=True)).first.click()
        pg.locator("#j-abas-saida .aba.ativa.ok").wait_for()  # comando de uma vez: no painel Saida dos comandos
        print("ok  make ajuda")
        pg.locator("#j-novo-terminal").click()
        pg.locator("#j-abas .aba.ativa", has_text="terminal").wait_for()  # o shell: no painel Terminal
        pg.wait_for_timeout(2500)
        pg.keyboard.type("echo jor''nada-$((40+2))")
        pg.keyboard.press("Enter")
        pg.locator("#j-telas .tela.ativa .xterm-rows", has_text="jornada-42").wait_for()
        print("ok  terminal interativo")
        pg.reload()
        pg.locator(".tela .xterm-rows", has_text="jornada-42").first.wait_for(state="attached")
        print("ok  recarregou sem perder o terminal")
        nav.close()
        if erros:
            print("ERROS NA PAGINA:", erros)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
