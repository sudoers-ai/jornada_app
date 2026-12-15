"""O papel do Cogno nos testes: gera os códigos e lê a chave de entrega.

É uma segunda implementação, escrita de propósito sem usar o código do app:
se o app e este Cogno de teste chegam às mesmas moedas, a regra está igual
nos dois lados. Os mesmos casos vão servir para testar o Cogno de verdade.

Também serve para experimentar o app antes de o Cogno existir:

    python3 tests/cogno_teste.py abertura --email ana@email.com --disciplina jornada_dados_modelagem_ds --nivel iniciante --prazo 2027-05-24
    python3 tests/cogno_teste.py bonus --email ana@email.com --disciplina jornada_dados_modelagem_ds --nivel junior
    python3 tests/cogno_teste.py ler "LIGA1-..."
"""
import argparse
import base64
import datetime as dt
import hashlib
import json
import random
import re
import sys
import zlib
from decimal import ROUND_HALF_UP, Decimal

ALFABETO = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
NIVEIS = ["iniciante", "junior", "pleno", "senior"]
# moedas por hora, tempo previsto em minutos (0: nao conta), desconto por dica paga em %
TABELA = {"iniciante": (20, 0, 0), "junior": (40, 60, 10), "pleno": (70, 120, 20), "senior": (120, 180, 30)}
BONUS = {"iniciante": 10, "junior": 20, "pleno": 35, "senior": 60}  # meia hora do nivel
EPOCA = dt.date(2026, 1, 1)


def email_id(email):
    return int.from_bytes(hashlib.sha256(("liga1:email:" + email.strip().lower()).encode()).digest()[:4], "big") >> 2


def disciplina_id(disciplina):
    return int.from_bytes(hashlib.sha256(("liga1:disciplina:" + disciplina).encode()).digest()[:3], "big") >> 4


def _codigo(tipo, campos):
    n = bits = 0
    for valor, tam in campos:
        assert 0 <= valor < (1 << tam), (valor, tam)
        n, bits = (n << tam) | valor, bits + tam
    crc = zlib.crc32(tipo.encode() + n.to_bytes((bits + 7) // 8, "big")) & 0xFFFF
    total, bits = (n << 16) | crc, bits + 16
    sobra = -bits % 5
    total <<= sobra
    k = (bits + sobra) // 5
    return tipo + "-" + "".join(ALFABETO[(total >> 5 * (k - 1 - i)) & 31] for i in range(k))


def conta(hora, minutos, dica, dicas, segundos, atraso):
    """A regra das moedas, escrita de novo, com Decimal."""
    pagas = max(0, min(dicas, 3) - 1)
    base = Decimal(hora) * (Decimal(minutos) / 60 if minutos else 1)
    f_dica = Decimal(100 - dica * pagas) / 100
    if minutos:
        f_tempo = Decimal(1) if segundos <= minutos * 60 else Decimal("0.8") if segundos <= 2 * minutos * 60 else Decimal("0.6")
    else:
        f_tempo = Decimal(1)
    f_prazo = Decimal(1) if atraso <= 0 else Decimal("0.75") if atraso <= 7 else Decimal("0.5")
    return max(1, int((base * f_dica * f_tempo * f_prazo).quantize(Decimal("1"), ROUND_HALF_UP)))


def atraso(prazo, quando):
    return (dt.date.fromisoformat(quando[:10]) - prazo).days


def codigo_heroi(email):
    """O codigo do aluno nas missoes (comentario no YouTube, indicacao): refeito a partir do e-mail."""
    import hashlib
    n = int.from_bytes(hashlib.sha256(("liga1:email:" + email.strip().lower()).encode("utf-8")).digest()[:4], "big") >> 2
    abc = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
    return "LIGA-" + "".join(abc[(n >> (5 * i)) & 31] for i in range(5, -1, -1))


def ler_chave(chave):
    t = re.sub(r"\s", "", chave)
    if not t.startswith("LIGA1-"):
        raise ValueError("não é uma chave de entrega")
    corpo, _, crc = t[6:].rpartition(".")
    z = base64.urlsafe_b64decode(corpo + "=" * (-len(corpo) % 4))
    if "%08X" % zlib.crc32(z) != crc:
        raise ValueError("chave cortada ou alterada")
    return json.loads(zlib.decompress(z))


class Cogno:
    """Guarda o que emitiu, como o Cogno de verdade vai guardar."""

    def __init__(self, semente=1):
        self.emitidos = {}
        self._rnd = random.Random(semente)

    def _numero(self):
        while True:
            n = self._rnd.randrange(1, 1 << 24)
            if n not in self.emitidos:
                return n

    def abertura(self, email, disciplina, nivel, prazo, abertura=None, hora=None, minutos=None, dica=None, numero=None):
        h, m, d = TABELA[nivel]
        hora, minutos, dica = (h if hora is None else hora), (m if minutos is None else minutos), (d if dica is None else dica)
        abertura = abertura or dt.date.today()
        numero = numero or self._numero()
        self.emitidos[numero] = {"tipo": "abertura", "email": email.strip().lower(), "disciplina": disciplina, "nivel": nivel,
                                 "prazo": prazo, "hora": hora, "minutos": minutos, "dica": dica}
        return _codigo("OS", [(1, 4), (email_id(email), 30), (disciplina_id(disciplina), 20), (NIVEIS.index(nivel), 2),
                              ((abertura - EPOCA).days, 15), ((prazo - EPOCA).days, 15), (hora, 10), (minutos, 10),
                              (dica, 7), (numero, 24)])

    def bonus(self, email, disciplina, nivel, valor=None, numero=None):
        valor = BONUS[nivel] if valor is None else valor
        numero = numero or self._numero()
        self.emitidos[numero] = {"tipo": "bonus", "email": email.strip().lower(), "disciplina": disciplina, "nivel": nivel, "valor": valor}
        return _codigo("BONUS", [(1, 4), (email_id(email), 30), (disciplina_id(disciplina), 20), (NIVEIS.index(nivel), 2),
                                 (valor, 10), (numero, 24)])

    def avaliar(self, chave, email):
        """Confere o dono e refaz as contas só com as regras que ESTE Cogno emitiu para esse e-mail."""
        carga = ler_chave(chave)
        email = email.strip().lower()
        if carga["m"].strip().lower() != email:
            return {"ok": False, "motivo": "a chave é de outro aluno (%s)" % carga["m"]}
        meu = lambda n, tipo: (self.emitidos.get(n) or {}).get("tipo") == tipo and self.emitidos[n]["email"] == email \
            and self.emitidos[n]["disciplina"] == carga["d"]  # noqa: E731
        regras = {self.emitidos[n]["nivel"]: self.emitidos[n] for _, n in carga["a"] if meu(n, "abertura")}
        extrato, total = [], 0
        r = regras.get("iniciante")
        for e, certo, _ in carga["e"]:
            if certo and r:
                v = conta(r["hora"], 0, 0, 0, 0, atraso(r["prazo"], certo))
                extrato.append(("etapa", e, v))
                total += v
        for c, _, resolvido, segundos, dicas, _ in carga["c"]:
            r = regras.get({"j": "junior", "p": "pleno", "s": "senior"}[c[0]])
            if resolvido and r:
                v = conta(r["hora"], r["minutos"], r["dica"], dicas, segundos, atraso(r["prazo"], resolvido))
                extrato.append(("chamado", c, v))
                total += v
        por_nivel = {}
        for n in carga["b"]:
            if meu(n, "bonus"):
                b = self.emitidos[n]
                por_nivel[b["nivel"]] = por_nivel.get(b["nivel"], 0) + 1
                if por_nivel[b["nivel"]] <= 3:
                    extrato.append(("bonus", n, b["valor"]))
                    total += b["valor"]
        return {"ok": True, "nome": carga["n"], "disciplina": carga["d"], "moedas": total, "extrato": extrato,
                "previa_do_app": carga["s"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description="O papel do Cogno, para testar o app sem o Cogno.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nome in ("abertura", "bonus"):
        p = sub.add_parser(nome)
        p.add_argument("--email", required=True)
        p.add_argument("--disciplina", required=True)
        p.add_argument("--nivel", required=True, choices=NIVEIS)
        if nome == "abertura":
            p.add_argument("--prazo", required=True, type=dt.date.fromisoformat, help="AAAA-MM-DD")
        else:
            p.add_argument("--valor", type=int)
    p = sub.add_parser("ler")
    p.add_argument("chave")
    a = ap.parse_args(argv)
    c = Cogno(semente=None)
    if a.cmd == "abertura":
        print(c.abertura(a.email, a.disciplina, a.nivel, a.prazo))
    elif a.cmd == "bonus":
        print(c.bonus(a.email, a.disciplina, a.nivel, a.valor))
    else:
        print(json.dumps(ler_chave(a.chave), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
