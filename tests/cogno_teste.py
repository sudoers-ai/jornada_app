"""O papel do Cogno nos testes: gera os códigos, lê a chave de entrega e devolve o crédito.

É uma segunda implementação, escrita de propósito sem usar o código do app:
se o app e este Cogno de teste chegam às mesmas moedas, a regra está igual
nos dois lados. Os mesmos casos servem para testar o Cogno de verdade.

Também serve para experimentar o app antes de o Cogno existir:

    python3 tests/cogno_teste.py abertura --email ana@email.com --disciplina jornada_primeiros_passos --nivel iniciante --prazo 2027-05-24
    python3 tests/cogno_teste.py abertura --turma --disciplina jornada_primeiros_passos --nivel junior --prazo 2027-05-24
    python3 tests/cogno_teste.py credito --email ana@email.com --disciplina jornada_primeiros_passos --nivel junior --classe pergunta --valor 20
    python3 tests/cogno_teste.py credito --email ana@email.com --nivel iniciante --classe extra --valor 15   # da Liga
    python3 tests/cogno_teste.py ler "LIGA2-..."
    python3 tests/cogno_teste.py certificado "CERT-..." --disciplina jornada_primeiros_passos   # ou "DUPLA-..."
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import random
import re
import sys
import unicodedata
import zlib
from fractions import Fraction

ALFABETO = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
NIVEIS = ["iniciante", "junior", "pleno", "senior"]
CHAMADOS = [l + str(n) for l in "jps" for n in (1, 2, 3)]
CLASSES = ["trabalho", "pergunta", "extra"]
# moedas por hora, tempo previsto em minutos (0: nao conta), desconto por dica paga em %
TABELA = {"iniciante": (20, 0, 0), "junior": (40, 60, 10), "pleno": (70, 120, 20), "senior": (120, 180, 30)}
EPOCA = dt.date(2026, 1, 1)
TIPOS_BRASAO = ("resiliencia", "regra", "decisao", "borda")


def email_id(email):
    return int.from_bytes(hashlib.sha256(("liga1:email:" + email.strip().lower()).encode()).digest()[:4], "big") >> 2


def disciplina_id(disciplina):
    return int.from_bytes(hashlib.sha256(("liga1:disciplina:" + disciplina).encode()).digest()[:3], "big") >> 4


def _crc(tipo, n, bits):
    return zlib.crc32(tipo.encode() + n.to_bytes((bits + 7) // 8, "big")) & 0xFFFF


def _codigo(tipo, campos):
    n = bits = 0
    for valor, tam in campos:
        assert 0 <= valor < (1 << tam), (valor, tam)
        n, bits = (n << tam) | valor, bits + tam
    total, bits = (n << 16) | _crc(tipo, n, bits), bits + 16
    sobra = -bits % 5
    total <<= sobra
    k = (bits + sobra) // 5
    return tipo + "-" + "".join(ALFABETO[(total >> 5 * (k - 1 - i)) & 31] for i in range(k))


def conta(hora, minutos, dica, dicas, segundos, atraso):
    """A regra das moedas, escrita de novo, com frações exatas (minutos/60 pode ser dízima: com Decimal,
    um empate de meia moeda caía para baixo)."""
    pagas = max(0, min(dicas, 3) - 1)
    base = Fraction(hora) * (Fraction(minutos, 60) if minutos else 1)
    f_dica = Fraction(100 - dica * pagas, 100)
    if minutos:
        f_tempo = Fraction(1) if segundos <= minutos * 60 else Fraction(4, 5) if segundos <= 2 * minutos * 60 else Fraction(3, 5)
    else:
        f_tempo = Fraction(1)
    f_prazo = Fraction(1) if atraso <= 0 else Fraction(3, 4) if atraso <= 7 else Fraction(1, 2)
    return max(1, math.floor(base * f_dica * f_tempo * f_prazo + Fraction(1, 2)))


def atraso(prazo, dia):
    return (dt.date.fromisoformat(dia[:10]) - prazo).days


def _b32(n, bits):
    k = bits // 5
    return "".join(ALFABETO[(n >> (5 * (k - 1 - i))) & 31] for i in range(k))


def codigo_heroi(email):
    """O codigo do aluno: o mesmo hash do e-mail, em 6 letras."""
    return "LIGA-" + _b32(email_id(email), 30)


TITULOS = ("Recruta", "Iniciante", "Júnior", "Pleno", "Sênior", "Mestre da jornada", "Mestre dos Dados")


def certificado_titulo(email, titulo, faixa, dia):
    """O CERT- versao 2: o certificado de aluno (titulo 0, Recruta, que sai do cadastro no site da Jornada) ou um
    titulo da Liga, que so o Cogno sobe. faixa: a faixa de idade do cadastro, de 0 (nao informada) a 7."""
    assert 0 <= titulo < len(TITULOS) and 0 <= faixa < 8, (titulo, faixa)
    # o campo de 20 bits: titulo(5) | faixa(3) | reservado(12, zero)
    return _certificado(email, 2, (titulo << 15) | (faixa << 12), dia)


def certificado_maquina(email, disciplina, dia):
    """O CERT- versao 3: a maquina que acompanhou uma disciplina (laboratorio assistido)."""
    return _certificado(email, 3, disciplina_id(disciplina), dia)


def certificado_ficha(email, disciplina, dia):
    """O CERT- versao 4: a ficha do exercicio numero 1 de uma disciplina."""
    return _certificado(email, 4, disciplina_id(disciplina), dia)


def _certificado(email, versao, campo, dia):
    heroi = email_id(email)
    # versao(3) | campo(20) | dia(14)
    resto = (versao << 34) | (campo << 14) | (dt.date.fromisoformat(dia) - EPOCA).days
    total = ((resto << 16) | _crc("CERT", (heroi << 37) | resto, 67)) << 2
    corpo = "".join(ALFABETO[(total >> 5 * (10 - i)) & 31] for i in range(11))
    return "CERT-%s-%s-%s-%s" % (_b32(heroi, 30), corpo[:4], corpo[4:8], corpo[8:])


def ler_certificado(token, disciplinas=()):
    """O token do certificado: o codigo de heroi, a disciplina (o id, se estiver na lista) e o dia em que
    a trilha fechou; na versao 2, o titulo e a faixa de idade; nas versoes 3 (maquina) e 4 (ficha), o tipo e a
    disciplina. Levanta ValueError se estiver cortado ou trocado. Nao ha segredo: o token e uma ficha de
    reivindicacao, e quem prova e o registro do Cogno."""
    t = re.sub(r"[\s-]", "", token).upper()
    if not t.startswith("CERT"):
        raise ValueError("não é um token de certificado")
    t = t[4:].translate(str.maketrans("OIL", "011"))
    if len(t) != 17:
        raise ValueError("tamanho")
    heroi = total = 0
    for ch in t[:6]:
        heroi = heroi * 32 + ALFABETO.index(ch)
    for ch in t[6:]:
        total = total * 32 + ALFABETO.index(ch)
    if total & 3:
        raise ValueError("sobra")
    total >>= 2
    resto, crc = total >> 16, total & 0xFFFF
    if _crc("CERT", (heroi << 37) | resto, 67) != crc:
        raise ValueError("conferência")
    versao, cod = resto >> 34, (resto >> 14) & 0xFFFFF
    dia = (EPOCA + dt.timedelta(days=resto & 0x3FFF)).isoformat()
    if versao == 2:
        titulo, faixa = cod >> 15, (cod >> 12) & 7
        if titulo >= len(TITULOS) or cod & 0xFFF:
            raise ValueError("versão")
        return {"tipo": "titulo", "heroi": "LIGA-" + _b32(heroi, 30), "titulo": titulo, "nome_titulo": TITULOS[titulo],
                "faixa": faixa, "dia": dia}
    ids = {disciplina_id(d): d for d in disciplinas}
    if versao in (3, 4):
        return {"tipo": "maquina" if versao == 3 else "ficha", "heroi": "LIGA-" + _b32(heroi, 30),
                "disciplina": ids.get(cod, cod), "dia": dia}
    if versao != 1:
        raise ValueError("versão")
    ids[0xFFFFF] = "mestre_dos_dados"  # o titulo de Mestre dos Dados (o BRASAO- regra 25)
    return {"heroi": "LIGA-" + _b32(heroi, 30), "disciplina": ids.get(cod, cod), "dia": dia}


def selo_dupla(cert_aluno, cert_maquina):
    """O DUPLA-: versao(4) | aluno(30) | maquina(30) | disciplina(20) | versao do CERT- do aluno(3) | dia(14). O selo
    so sai de um par coerente; ValueError se nao for."""
    a, m = ler_certificado(cert_aluno), ler_certificado(cert_maquina)
    if m.get("tipo") != "maquina" or a.get("tipo") == "maquina":
        raise ValueError("par")
    if a["heroi"] == m["heroi"] or a["dia"] != m["dia"] or (a.get("tipo") != "titulo" and a["disciplina"] != m["disciplina"]):
        raise ValueError("par")
    heroi = [sum(ALFABETO.index(ch) << 5 * (5 - i) for i, ch in enumerate(x["heroi"][5:])) for x in (a, m)]
    dia = (dt.date.fromisoformat(a["dia"]) - EPOCA).days
    # a versao 1 (disciplina) e lida sem "tipo"; a 2 e o titulo; a 4, a ficha
    versao = {None: 1, "titulo": 2, "ficha": 4}[a.get("tipo")]
    return _codigo("DUPLA", [(1, 4), (heroi[0], 30), (heroi[1], 30), (m["disciplina"], 20), (versao, 3), (dia, 14)])


def ler_dupla(selo, disciplinas=()):
    """O DUPLA- de volta: os dois herois, a disciplina, o tipo do certificado do aluno e o dia. Levanta ValueError
    se estiver cortado ou trocado."""
    t = re.sub(r"[\s-]", "", selo).upper()
    if not t.startswith("DUPLA"):
        raise ValueError("não é um selo de dupla")
    t = t[5:].translate(str.maketrans("OIL", "011"))
    if len(t) != 24:
        raise ValueError("tamanho")
    total = 0
    for ch in t:
        total = total * 32 + ALFABETO.index(ch)
    if total & 7:
        raise ValueError("sobra")
    total >>= 3
    n, crc = total >> 16, total & 0xFFFF
    if _crc("DUPLA", n, 101) != crc:
        raise ValueError("conferência")
    campos, resto = [], 101
    for tam in (4, 30, 30, 20, 3, 14):
        resto -= tam
        campos.append((n >> resto) & ((1 << tam) - 1))
    versao, aluno, maquina, cod, versao_aluno, dia = campos
    tipos = {1: "disciplina", 2: "titulo", 4: "ficha"}
    if versao != 1 or versao_aluno not in tipos:
        raise ValueError("versão")
    ids = {disciplina_id(d): d for d in disciplinas}
    return {"aluno": "LIGA-" + _b32(aluno, 30), "maquina": "LIGA-" + _b32(maquina, 30),
            "disciplina": ids.get(cod, cod), "tipo_aluno": tipos[versao_aluno],
            "dia": (EPOCA + dt.timedelta(days=dia)).isoformat()}


def conferencia(etapas):
    return hashlib.sha256(("liga2:etapas:" + ",".join(etapas)).encode()).digest()[0]


def ler_chave(chave):
    """A chave LIGA2, lida campo a campo. Levanta ValueError se estiver cortada ou trocada."""
    t = re.sub(r"[\s-]", "", chave).upper()
    if not t.startswith("LIGA2"):
        raise ValueError("não é uma chave de entrega")
    corpo = t[5:].translate(str.maketrans("OIL", "011"))
    total = 0
    for ch in corpo:
        total = total * 32 + ALFABETO.index(ch)
    pos = [5 * len(corpo)]

    def ler(bits):
        if bits > pos[0]:
            raise ValueError("chave curta")
        pos[0] -= bits
        return (total >> pos[0]) & ((1 << bits) - 1)

    c = {"versao": ler(4), "heroi": "LIGA-" + _b32(ler(30), 30), "disciplina": ler(20)}
    n = ler(5)
    c["conferencia"], base = ler(8), ler(15)
    dia = lambda k: (EPOCA + dt.timedelta(days=base + k)).isoformat()  # noqa: E731
    c["codigos"] = {}
    for nv in NIVEIS:
        c["codigos"][nv] = ler(24) if ler(1) else None
    c["n"] = n
    c["etapas"] = []
    for _ in range(n):
        c["etapas"].append(dia(ler(9)) if ler(1) else None)
    c["chamados"] = {}
    for ch in CHAMADOS:
        estado = ler(2)
        c["chamados"][ch] = {"estado": estado}
        if estado == 2:
            c["chamados"][ch].update(dia=dia(ler(9)), dicas=ler(2), minutos=ler(12))
    c["indicado"] = "LIGA-" + _b32(ler(30), 30) if ler(1) else None
    c["brasao"] = {"emblema": ler(3), "cor": ler(3)}
    crc = ler(16)
    sobra = pos[0]
    if sobra >= 5 or total & ((1 << sobra) - 1):
        raise ValueError("chave cortada")
    if _crc("LIGA2", total >> (sobra + 16), 5 * len(corpo) - sobra - 16) != crc:
        raise ValueError("chave cortada ou alterada")
    return c


class Cogno:
    """Guarda o que emitiu e o que já creditou, como o Cogno de verdade vai guardar."""

    def __init__(self, semente=1):
        self.emitidos = {}
        self.creditado = {}  # (email, disciplina, nivel) -> total de trabalho ja creditado
        self._rnd = random.Random(semente)

    def _numero(self):
        while True:
            n = self._rnd.randrange(1, 1 << 24)
            if n not in self.emitidos:
                return n

    def abertura(self, email, disciplina, nivel, prazo, abertura=None, hora=None, minutos=None, dica=None, numero=None):
        """email=None: o codigo da turma, o mesmo para todos (e-mail 0). disciplina=None: a disciplina 0, a Liga,
        que nao tem nivel para abrir (o app recusa; serve aos testes)."""
        h, m, d = TABELA[nivel]
        hora, minutos, dica = (h if hora is None else hora), (m if minutos is None else minutos), (d if dica is None else dica)
        abertura = abertura or dt.date.today()
        numero = numero or self._numero()
        self.emitidos[numero] = {"tipo": "abertura", "email": email.strip().lower() if email else None, "disciplina": disciplina,
                                 "nivel": nivel, "prazo": prazo, "hora": hora, "minutos": minutos, "dica": dica}
        return _codigo("OS", [(1, 4), (email_id(email) if email else 0, 30), (disciplina_id(disciplina) if disciplina else 0, 20),
                              (NIVEIS.index(nivel), 2), ((abertura - EPOCA).days, 15), ((prazo - EPOCA).days, 15),
                              (hora, 10), (minutos, 10), (dica, 7), (numero, 24)])

    def credito(self, email, disciplina, nivel, classe, valor, numero=None):
        """disciplina=None: o credito de uma tarefa da Liga, fora das disciplinas (disciplina 0). So a classe extra vale."""
        numero = numero or self._numero()
        self.emitidos[numero] = {"tipo": "credito", "email": email.strip().lower(), "disciplina": disciplina, "nivel": nivel,
                                 "classe": classe, "valor": valor}
        return _codigo("CREDITO", [(1, 4), (email_id(email), 30), (disciplina_id(disciplina) if disciplina else 0, 20), (NIVEIS.index(nivel), 2),
                                   (CLASSES.index(classe), 2), (valor, 14), (numero, 24)])

    def brasao(self, email, tipo, valor, disciplina=None, nivel="iniciante", frase="", numero=None):
        """BRASAO-: tipo resiliencia, regra (valor = numero da insignia), decisao (valor = motivo; valor 16383 = código de Herói) ou borda.
        A frase vai entre « » depois do codigo, como o Cogno responde."""
        numero = numero or self._numero()
        f = " ".join(unicodedata.normalize("NFC", frase).split())
        conf = ((zlib.crc32(b"brasao:frase:" + f.encode("utf-8")) & 0xFFFF) or 1) if f else 0
        cod = _codigo("BRASAO", [(1, 4), (email_id(email), 30), (disciplina_id(disciplina) if disciplina else 0, 20),
                                 (NIVEIS.index(nivel), 2), (TIPOS_BRASAO.index(tipo), 2), (valor, 14), (numero, 24), (conf, 16)])
        return cod + (" «%s»" % f if f else "")

    def avaliar(self, chave, email, etapas=None, extras=()):
        """Confere o dono e refaz as moedas só com os códigos que ESTE Cogno emitiu."""
        c = ler_chave(chave)
        email = email.strip().lower()
        if c["heroi"] != codigo_heroi(email):
            return {"ok": False, "motivo": "a chave é de outro aluno (%s)" % c["heroi"]}
        if etapas is not None and (c["n"] > len(etapas) or conferencia(etapas[:c["n"]]) != c["conferencia"]):
            return {"ok": False, "motivo": "a lista de etapas não confere"}
        regras, disciplina = {}, None
        for nivel, n in c["codigos"].items():
            e = self.emitidos.get(n) if n else None
            if e and e["tipo"] == "abertura" and e["nivel"] == nivel and e["email"] in (None, email) \
                    and disciplina_id(e["disciplina"]) == c["disciplina"]:
                regras[nivel], disciplina = e, e["disciplina"]
        por_nivel, extrato = {n: 0 for n in NIVEIS}, []
        extra = set(extras or ())  # as etapas marcadas extra: true no catalogo nao somam moedas
        r = regras.get("iniciante")
        for i, dia in enumerate(c["etapas"]):
            if dia and r and not (etapas and i < len(etapas) and etapas[i] in extra):
                v = conta(r["hora"], 0, 0, 0, 0, atraso(r["prazo"], dia))
                por_nivel["iniciante"] += v
                extrato.append(("etapa", i + 1, v))
        for ch, item in c["chamados"].items():
            nivel = {"j": "junior", "p": "pleno", "s": "senior"}[ch[0]]
            r = regras.get(nivel)
            if item["estado"] == 2 and r:
                v = conta(r["hora"], r["minutos"], r["dica"], item["dicas"], item["minutos"] * 60, atraso(r["prazo"], item["dia"]))
                por_nivel[nivel] += v
                extrato.append(("chamado", ch, v))
        return {"ok": True, "disciplina": disciplina, "por_nivel": por_nivel, "total": sum(por_nivel.values()),
                "extrato": extrato, "indicado": c["indicado"], "brasao": c["brasao"]}

    def creditar(self, chave, email, etapas=None, extras=()):
        """Os CREDITO- de trabalho que o Cogno devolve: um por nivel que cresceu, com o total acumulado."""
        a = self.avaliar(chave, email, etapas, extras)
        if not a["ok"]:
            return a
        email = email.strip().lower()
        a["creditos"] = []
        for nivel, total in a["por_nivel"].items():
            k = (email, a["disciplina"], nivel)
            if total > self.creditado.get(k, 0):
                self.creditado[k] = total
                a["creditos"].append(self.credito(email, a["disciplina"], nivel, "trabalho", total))
        return a


def main(argv=None):
    ap = argparse.ArgumentParser(description="O papel do Cogno, para testar o app sem o Cogno.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("abertura")
    quem = p.add_mutually_exclusive_group(required=True)
    quem.add_argument("--email")
    quem.add_argument("--turma", action="store_true", help="um código só para a turma inteira")
    p.add_argument("--disciplina", required=True)
    p.add_argument("--nivel", required=True, choices=NIVEIS)
    p.add_argument("--prazo", required=True, type=dt.date.fromisoformat, help="AAAA-MM-DD")
    p = sub.add_parser("credito")
    p.add_argument("--email", required=True)
    p.add_argument("--disciplina", help="vazio = crédito de uma tarefa da Liga (disciplina 0; só a classe extra vale)")
    p.add_argument("--nivel", required=True, choices=NIVEIS)
    p.add_argument("--classe", required=True, choices=CLASSES)
    p.add_argument("--valor", required=True, type=int)
    p = sub.add_parser("brasao", help="insígnia (regra/decisao), pontos de resiliência ou borda")
    p.add_argument("--email", required=True)
    p.add_argument("--tipo", required=True, choices=TIPOS_BRASAO)
    p.add_argument("--valor", type=int, default=0, help="regra: número da insígnia; decisao: motivo; resiliencia: pontos")
    p.add_argument("--disciplina", help="vazio = de mais de uma disciplina")
    p.add_argument("--nivel", default="iniciante", choices=NIVEIS, help="borda: junior, pleno ou senior")
    p.add_argument("--frase", default="", help="a mensagem do Cogno, que vai entre « »")
    p = sub.add_parser("ler")
    p.add_argument("chave")
    p = sub.add_parser("certificado", help="confere o token de um certificado (CERT-) ou um selo de dupla (DUPLA-)")
    p.add_argument("token")
    p.add_argument("--disciplina", action="append", default=[], help="ids para achar a disciplina pelo número")
    a = ap.parse_args(argv)
    c = Cogno(semente=None)
    if a.cmd == "abertura":
        print(c.abertura(None if a.turma else a.email, a.disciplina, a.nivel, a.prazo))
    elif a.cmd == "credito":
        print(c.credito(a.email, a.disciplina, a.nivel, a.classe, a.valor))
    elif a.cmd == "brasao":
        print(c.brasao(a.email, a.tipo, a.valor, a.disciplina, a.nivel, a.frase))
    elif a.cmd == "certificado":
        ler = ler_dupla if a.token.strip().upper().startswith("DUPLA") else ler_certificado
        print(json.dumps(ler(a.token, a.disciplina), ensure_ascii=False, indent=1))
    else:
        print(json.dumps(ler_chave(a.chave), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
