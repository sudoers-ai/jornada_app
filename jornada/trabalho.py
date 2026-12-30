"""Meu trabalho: a entrega do aluno do MBA e as moedas da Liga.

O app so gera os dados. Quem confere e confirma as moedas e o Cogno:

  * o Cogno manda o CODIGO DE ABERTURA de cada nivel (OS-...), com o prazo e
    as regras das moedas daquele nivel; pode ser um so para a turma (e-mail 0);
  * o app registra cada `make conferir` feito pela tela, o relogio e as dicas
    de cada chamado, e calcula as moedas "a confirmar";
  * o aluno gera a CHAVE DE ENTREGA (LIGA2-..., curta) e cola no grupo da
    Liga ou no privado do Cogno. O Cogno confere, refaz a conta e devolve um
    CREDITO (CREDITO-...) com o total confirmado do nivel; perguntas e extras vem em creditos a parte.
    So as moedas dos creditos colados entram no saldo.

As moedas nao sao dinheiro e nao mudam a nota. Tudo fica em
~/.jornada/trabalho.json, fora dos repositorios das disciplinas.

Os codigos nao sao assinados: quem le este arquivo consegue fabricar um. Por
isso o saldo oficial e o do Cogno, que guarda o que emitiu.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import threading
import unicodedata
import zlib
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import caminhos

NIVEIS = ("iniciante", "junior", "pleno", "senior")
NOME = {"iniciante": "Iniciante", "junior": "Júnior", "pleno": "Pleno", "senior": "Sênior"}
LETRA = {"iniciante": "i", "junior": "j", "pleno": "p", "senior": "s"}
DA_LETRA = {v: k for k, v in LETRA.items()}
CHAMADOS = tuple(l + str(n) for l in "jps" for n in (1, 2, 3))
DICAS = 3
# o credito do Cogno: o total do trabalho confirmado no nivel, ou um extra que soma
CLASSES = ("trabalho", "pergunta", "extra")
# o brasao do aluno: so enfeite, vai na chave para o Cogno mostrar
EMBLEMAS = ("Terminal", "Banco de dados", "Gráfico", "Chave", "Raio", "Engrenagem", "Pergaminho", "Camadas")
CORES = ("Verde Liga", "Ciano", "Azul", "Roxo", "Magenta", "Vermelho", "Laranja", "Amarelo")
# a tabela aprovada em 15/12/2026; vale ate o codigo de abertura trazer a regra do nivel.
# pergunta: cada pergunta certa do Cogno paga meia hora do nivel (a regra das perguntas em CENARIOS.md)
PADRAO = {
    "iniciante": {"hora": 20, "minutos": 0, "dica": 0, "pergunta": 10},
    "junior": {"hora": 40, "minutos": 60, "dica": 10, "pergunta": 20},
    "pleno": {"hora": 70, "minutos": 120, "dica": 20, "pergunta": 35},
    "senior": {"hora": 120, "minutos": 180, "dica": 30, "pergunta": 60},
}
# regra B: até 3 pelo documento; o Cogno faz 1 por nível hoje
PERGUNTAS_POR_NIVEL = 1
EPOCA = dt.date(2026, 1, 1)
TIQUE_MAX = 45  # segundos: um buraco maior (app fechado, maquina dormindo) nao conta no relogio
_ALFABETO = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"  # base32 de Crockford: sem I, L, O e U
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[()][A-Za-z0-9]")
_trava = threading.RLock()


class Recusa(Exception):
    """Algo que o aluno precisa resolver. A mensagem sempre diz o que fazer."""

    def __init__(self, mensagem: str, **extra: Any):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.extra = extra


# ------------------------------------------------------------------ codigos
_ABERTURA = (("versao", 4), ("email", 30), ("disciplina", 20), ("nivel", 2), ("abertura", 15),
             ("prazo", 15), ("hora", 10), ("minutos", 10), ("dica", 7), ("numero", 24))
_CREDITO = (("versao", 4), ("email", 30), ("disciplina", 20), ("nivel", 2), ("classe", 2), ("valor", 14), ("numero", 24))
# BRASAO-: o Cogno entrega insignias, pontos de resiliencia e a borda. disciplina 0 = de mais de uma disciplina.
# tipo: 0 pontos de resiliencia (total da disciplina), 1 insignia por regra (valor = numero da insignia),
# 2 insignia dada por um professor (valor = motivo), 3 borda (nivel). frase: conferencia da frase entre « ».
# O codigo de Heroi da Liga e um BRASAO- do tipo decisao (2), sem disciplina, com o valor reservado VALOR_HEROI:
# nao vira insignia de professor nem conta para "Honra e dignidade", borda ou titulo; so o codigo de heroi do campo
# email prova de quem e. O Certificado de Heroi do site le esse codigo.
# Os 6 valores antes dele, de 16377 a 16382, sao o titulo do aluno: valor - VALOR_TITULO = indice em TITULOS (1 a 6).
# Tambem nao sao insignia de professor.
_BRASAO = (("versao", 4), ("email", 30), ("disciplina", 20), ("nivel", 2), ("tipo", 2), ("valor", 14), ("numero", 24),
           ("frase", 16))
TIPOS_BRASAO = ("resiliencia", "regra", "decisao", "borda")
VALOR_HEROI = (1 << 14) - 1   # 16383: o valor reservado do tipo decisao para o codigo de Heroi da Liga
VALOR_TITULO = VALOR_HEROI - 7   # 16376: o titulo n (1 a 6, em TITULOS) vem no valor 16376 + n
MOTIVOS = ("Destaque na apresentação", "Destaque no boletim", "Escolha do Cogno")
MSG_CORTADO = ("O código está incompleto ou tem um caractere trocado. Copie de novo, inteiro, do chat do Cogno (os códigos "
               "de abertura chegam no seu privado) e cole aqui.")
# A Liga, fora das disciplinas: contrato com o Cogno. Um CREDITO- com disciplina 0 e classe extra e o credito de uma
# tarefa da Liga (o nivel e ignorado): soma no saldo total sem entrar em nenhuma disciplina. So a classe extra vale; trabalho,
# pergunta e o codigo de abertura (OS-) sao sempre de uma disciplina. Nenhuma disciplina do catalogo pode ter
# codigo_disciplina 0 (um teste confere). No BRASAO-, a mesma disciplina 0 quer dizer "de mais de uma disciplina".
LIGA_ID = 0


def normalizar_email(email: Any) -> str:
    return str(email or "").strip().lower()


def codigo_email(email: str) -> int:
    h = hashlib.sha256(("liga1:email:" + normalizar_email(email)).encode("utf-8")).digest()
    return int.from_bytes(h[:4], "big") >> 2


def codigo_disciplina(id_: str) -> int:
    h = hashlib.sha256(("liga1:disciplina:" + id_).encode("utf-8")).digest()
    return int.from_bytes(h[:3], "big") >> 4


def _b32(valor: int, bits: int) -> str:
    sobra = (-bits) % 5
    valor <<= sobra
    n = (bits + sobra) // 5
    return "".join(_ALFABETO[(valor >> (5 * (n - 1 - i))) & 31] for i in range(n))


def _de_b32(texto: str, bits: int) -> int:
    sobra = (-bits) % 5
    if len(texto) != (bits + sobra) // 5:
        raise ValueError("tamanho")
    valor = 0
    for ch in texto:
        valor = valor * 32 + _ALFABETO.index(ch)
    if valor & ((1 << sobra) - 1):
        raise ValueError("sobra")
    return valor >> sobra


def _crc(tipo: str, n: int, bits: int) -> int:
    return zlib.crc32(tipo.encode("ascii") + n.to_bytes((bits + 7) // 8, "big")) & 0xFFFF


class _Bits:
    """Escreve campos de tamanho fixo, um atras do outro, num inteiro so."""

    def __init__(self) -> None:
        self.n, self.tam = 0, 0

    def por(self, valor: int, bits: int) -> None:
        if not 0 <= valor < (1 << bits):
            raise ValueError("fora da faixa: %r em %d bits" % (valor, bits))
        self.n, self.tam = (self.n << bits) | valor, self.tam + bits


class _Leitor:
    def __init__(self, n: int, tam: int) -> None:
        self.n, self.resto = n, tam

    def tirar(self, bits: int) -> int:
        if bits > self.resto:
            raise ValueError("curto")
        self.resto -= bits
        return (self.n >> self.resto) & ((1 << bits) - 1)


def _texto(tipo: str, b: _Bits) -> str:
    return tipo + "-" + _b32((b.n << 16) | _crc(tipo, b.n, b.tam), b.tam + 16)


def montar_codigo(tipo: str, valores: Dict[str, int]) -> str:
    """tipo OS (abertura) ou CREDITO. Quem monta de verdade e o Cogno; aqui serve aos testes."""
    campos = _ABERTURA if tipo == "OS" else _CREDITO
    n, bits = 0, 0
    for nome, tam in campos:
        v = 1 if nome == "versao" else int(valores[nome])
        if not 0 <= v < (1 << tam):
            raise ValueError("%s fora da faixa: %r" % (nome, v))
        n, bits = (n << tam) | v, bits + tam
    return tipo + "-" + _b32((n << 16) | _crc(tipo, n, bits), bits + 16)


# os tracos que um teclado ou o WhatsApp poem no lugar do hifen, e o que pode vir no meio de um codigo sem ser dele:
# espacos, quebras de linha, a marcacao de negrito, italico, riscado e codigo, e os caracteres invisiveis do copiar
_HIFENS = "-" + "".join(map(chr, (0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2212)))
_SEPARADOR = "[%s]" % ("\\s_.*~`" + re.escape(_HIFENS + "".join(map(chr, (0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0x2060, 0xFEFF)))))
# onde um codigo comeca: o nome e o hifen, grudados ou nao no texto de antes
_INICIO = re.compile("(OS|CREDITO|BRASAO)%s*?[%s]" % (_SEPARADOR, re.escape(_HIFENS)))


def _sem_separadores(texto: str) -> str:
    return re.sub(_SEPARADOR, "", texto.upper())


def _corpo_do_codigo(texto: str, inicio: int, tamanho: int) -> str:
    """As letras e numeros que vem depois do hifen, ate o tamanho do codigo, pulando os separadores."""
    corpo = ""
    for ch in texto[inicio:]:
        if len(corpo) == tamanho:
            break
        if ch in _ALFABETO or ch in "OIL":
            corpo += ch
        elif not re.match(_SEPARADOR, ch):
            break
    return corpo


def _um_de_cada_vez(tipos: List[str]) -> str:
    """OS- com outro codigo, ou mais de um BRASAO-. So CREDITO- (ou com um BRASAO-) entra de uma vez, em _colar_creditos."""
    frase = " No BRASAO-, leve junto a frase entre « »." if "BRASAO" in tipos else ""
    return ("Há %d códigos diferentes no que você colou. Cole um de cada vez: copie só um código, do começo (OS-, CREDITO- ou "
            "BRASAO-) até o fim dele, cole aqui e clique em «Colar». Depois repita com os outros.%s" % (len(tipos), frase))


# um CERT- nao e codigo: sai do texto antes da busca, para «Jornada de Dados - CERT-…» nao virar um OS- cortado
_CERTIFICADO = re.compile(r"CERT\s*-(?:(?!OS-|CREDITO-|BRASAO-)[0-9A-Z]-?){0,17}")
MSG_OUTRO_CORTADO = "Há outro código incompleto nesta mensagem. Copie de novo e cole."


def _avisar(resposta: Dict[str, Any], aviso: str) -> Dict[str, Any]:
    if aviso and not resposta["mensagem"].endswith(aviso):
        resposta["mensagem"] += " " + aviso
    if aviso:
        resposta["fica"] = True   # algo nao entrou: a pagina nao apaga este aviso sozinha
    return resposta


def _varrer(texto: str, tipos: Tuple[str, ...]):
    """Cada código que a mensagem parece trazer, na ordem: (tipo, codigo, recusa ou None, se conta como outro codigo mesmo
    cortado). A busca so acha onde o codigo comeca: quem aceita e o CRC."""
    maiusculo = _CERTIFICADO.sub("|", str(texto or "").upper())
    inicios = list(_INICIO.finditer(maiusculo))
    for i, inicio in enumerate(inicios):
        tipo = inicio.group(1)
        if tipo not in tipos:
            continue
        campos = {"OS": _ABERTURA, "CREDITO": _CREDITO, "BRASAO": _BRASAO}[tipo]
        # o corpo nao passa do começo do CREDITO- ou BRASAO- seguinte: um cortado nao engole o nome do outro
        ate = next((p.start() for p in inicios[i + 1:] if p.group(1) != "OS"), len(maiusculo))
        bruto = _corpo_do_codigo(maiusculo[:ate], inicio.end(), (sum(tam for _, tam in campos) + 16 + 4) // 5)
        codigo = tipo + "-" + bruto.translate(str.maketrans("OIL", "011"))
        erro = None
        # um CREDITO- de verdade comeca com um numero de 2 a 9 (a versao): conta mesmo curto, com espaço ou asterisco
        credito = tipo == "CREDITO" and bruto[:1] != "" and bruto[0] in "23456789"
        try:
            ler_brasao(codigo) if tipo == "BRASAO" else _campos_do_codigo(tipo + bruto)
        except Recusa as e:
            # palavras soltas depois de um «OS-» nao sao um codigo cortado: um codigo tem varios numeros
            if e.mensagem == MSG_CORTADO and not credito and (len(bruto) < 8 or sum(c.isdigit() for c in bruto) < 2):
                continue
            erro = e
        yield tipo, codigo, erro, credito or len(inicio.group(0)) == len(tipo) + 1


def achar_codigo(texto: str, tipos: Tuple[str, ...] = ("OS", "CREDITO", "BRASAO")) -> Tuple[Optional[str], str]:
    """O unico codigo valido dentro de um texto qualquer (no WhatsApp, copiar leva a mensagem inteira), como
    TIPO-CORPO, ou None se nada ali parece um codigo; e o aviso, se ao lado do bom ha um cortado."""
    validos: Dict[str, str] = {}   # codigo -> tipo; o mesmo codigo repetido conta uma vez
    erro, aviso = None, ""
    for tipo, codigo, recusa, conta in _varrer(texto, tipos):
        if recusa is None:
            validos[codigo] = tipo
            continue
        erro = recusa
        # ao lado de um bom, so conta como outro codigo o CREDITO- reconhecivel ou o que tem o nome grudado no hifen
        if recusa.mensagem == MSG_CORTADO and conta:
            aviso = MSG_OUTRO_CORTADO
    if len(validos) > 1:
        raise Recusa(_um_de_cada_vez(list(validos.values())))
    if validos:
        return next(iter(validos)), aviso
    if erro:
        raise erro
    return None, ""


def ler_codigo(texto: str, aqui: str = "o código que começa com OS-") -> Dict[str, Any]:
    """Codigo colado pelo aluno -> campos. Recusa com a mensagem certa para cada engano; `aqui` diz o que o campo recebe."""
    maiusculo = str(texto or "").upper()
    t = _sem_separadores(maiusculo)
    # o engano de quem está começando: colar aqui o certificado (ou a mensagem inteira do site, que o traz)
    if not t.startswith("CERT") and "CERT-" not in maiusculo:
        return _campos_do_codigo(t)
    cert = re.search(r"\bCERT-?(?:[0-9A-Z]-?){17}", maiusculo)
    try:
        lido = ler_certificado(cert.group() if cert else t)
    except Recusa:
        lido = None
    if lido and lido["tipo"] == "titulo" and not lido["titulo"]:
        raise Recusa("Esse é o seu certificado de aluno: cole a mensagem do seu certificado, inteira, no grupo da Liga ou no privado do Oráculo. "
                     "Aqui se cola %s." % aqui)
    raise Recusa("Esse é um certificado, não um código do Cogno. Aqui se cola %s." % aqui)


def _campos_do_codigo(t: str) -> Dict[str, Any]:
    """O OS- ou o CREDITO-, ja sem separadores."""
    if t.startswith("LIGA1") or t.startswith("LIGA2"):
        raise Recusa("Isso é uma chave de entrega: ela vai para o grupo da Liga ou para o privado do Cogno, não para cá.")
    if t.startswith("BONUS"):
        raise Recusa("Este é um código de bônus antigo. Agora o Cogno manda créditos que começam com CREDITO-: "
                     "peça de novo no chat.")
    if t.startswith("CREDITO"):
        tipo, campos, corpo = "CREDITO", _CREDITO, t[7:]
    elif t.startswith("OS"):
        tipo, campos, corpo = "OS", _ABERTURA, t[2:]
    else:
        raise Recusa("Isso não parece um código do Cogno. O código de abertura começa com OS- e o crédito com "
                     "CREDITO-. Copie de novo da conversa com o Cogno.")
    corpo = corpo.translate(str.maketrans("OIL", "011"))
    bits = sum(tam for _, tam in campos)
    try:
        total = _de_b32(corpo, bits + 16)
    except ValueError:
        raise Recusa(MSG_CORTADO)
    n, crc = total >> 16, total & 0xFFFF
    if _crc(tipo, n, bits) != crc:
        raise Recusa(MSG_CORTADO)
    valores: Dict[str, Any] = {}
    resto = bits
    for nome, tam in campos:
        resto -= tam
        valores[nome] = (n >> resto) & ((1 << tam) - 1)
    if valores["versao"] != 1:
        raise Recusa("Este código é de uma versão mais nova do app. Atualize a Jornada (jornada atualizar) e cole de novo.")
    if tipo == "CREDITO":
        if valores["classe"] >= len(CLASSES):
            raise Recusa("Este código é de uma versão mais nova do app. Atualize a Jornada (jornada atualizar) e cole de novo.")
        valores["classe"] = CLASSES[valores["classe"]]
    valores["tipo"] = "abertura" if tipo == "OS" else "credito"
    valores["nivel"] = NIVEIS[valores["nivel"]]
    if tipo == "OS":
        valores["abertura"] = (EPOCA + dt.timedelta(days=valores["abertura"])).isoformat()
        valores["prazo"] = (EPOCA + dt.timedelta(days=valores["prazo"])).isoformat()
    return valores


def dia_numero(dia: str) -> int:
    return (dt.date.fromisoformat(dia) - EPOCA).days


# ------------------------------------------------------------------ moedas
def fator_prazo(atraso: int) -> int:
    return 100 if atraso <= 0 else 75 if atraso <= 7 else 50


def fator_tempo(minutos: int, segundos: float) -> int:
    if minutos <= 0:
        return 100
    previsto = minutos * 60
    return 100 if segundos <= previsto else 80 if segundos <= 2 * previsto else 60


def moedas(hora: int, minutos: int, dica: int, dicas: int, segundos: float, atraso: int) -> int:
    """A conta das moedas, igual a do Cogno. Os fatores se multiplicam; arredonda para a moeda inteira.

    dica: quanto cada dica paga tira, em %. A 1a dica e gratis.
    minutos: o tempo previsto; 0 quer dizer que o tempo nao conta (vale uma hora).
    """
    pagas = max(0, min(dicas, DICAS) - 1)
    base = minutos if minutos > 0 else 60
    num = hora * base * max(0, 100 - dica * pagas) * fator_tempo(minutos, segundos) * fator_prazo(atraso)
    den = 60 * 100 ** 3
    return max(1, (2 * num + den) // (2 * den))


def atraso(prazo: str, quando: str) -> int:
    return (dt.date.fromisoformat(quando[:10]) - dt.date.fromisoformat(prazo)).days


def valor_item(nivel: str) -> int:
    """O maximo de um item do nivel: resolvido no prazo e sem dica (a mesma conta do painel)."""
    r = PADRAO[nivel]
    return moedas(r["hora"], r["minutos"], r["dica"], 0, 0, 0)


CHAMADOS_POR_NIVEL = 3


def maximo_por_etapas(etapas: int) -> int:
    """O teto de um curso, em tokens, pela mesma tabela do painel: cada etapa que conta no prazo e sem
    dica, os chamados de carreira (3 por nivel, de Junior a Senior) e 1 pergunta do Cogno por nivel.
    Sem numero solto: Modelagem (5 etapas) = 1.845, Machine Learning (11) = 1.965."""
    iniciante = etapas * valor_item("iniciante")
    chamados = CHAMADOS_POR_NIVEL * sum(valor_item(n) for n in NIVEIS[1:])
    perguntas = PERGUNTAS_POR_NIVEL * sum(PADRAO[n]["pergunta"] for n in NIVEIS)
    return iniciante + chamados + perguntas


def etapas_que_contam(avaliacao: Dict[str, Any]) -> int:
    """Quantas etapas da entrega contam no teto (as marcadas com "extra" nao contam)."""
    return sum(1 for e in (avaliacao or {}).get("etapas", []) if not e.get("extra"))


# ------------------------------------------------------------------- estado
def _arquivo() -> Path:
    return caminhos.config() / "trabalho.json"


def _vazio() -> Dict[str, Any]:
    return {"versao": 1, "aluno": None, "disciplinas": {}}


def _ler() -> Dict[str, Any]:
    return caminhos.ler_json(_arquivo(), lambda d: isinstance(d.get("disciplinas"), dict), _vazio)


def _gravar(dados: Dict[str, Any]) -> None:
    caminhos.gravar_json(_arquivo(), dados)


def _disc(dados: Dict[str, Any], id_: str) -> Dict[str, Any]:
    x = dados["disciplinas"].setdefault(id_, {})
    for chave, vazio in (("codigos", {}), ("usados", []), ("etapas", {}), ("chamados", {}), ("creditos", [])):
        x.setdefault(chave, vazio)
    return x


def _agora() -> dt.datetime:
    return dt.datetime.now().replace(microsecond=0)


def _iso(quando: dt.datetime) -> str:
    return quando.strftime("%Y-%m-%dT%H:%M:%S")


def data_br(dia: str) -> str:
    d = dt.date.fromisoformat(dia[:10])
    return "%02d/%02d/%d" % (d.day, d.month, d.year)


def aluno() -> Optional[Dict[str, Any]]:
    return _ler().get("aluno")


def aluno_publico(al: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """O cadastro como a pagina ve: com o codigo de heroi, que tambem e o numero do brasao."""
    al = al if al is not None else aluno()
    return dict(al, codigo=codigo_heroi(al["email"])) if al and al.get("email") else al


def codigo_heroi(email: str) -> str:
    """O codigo do aluno nas missoes que o Cogno confere (comentario, indicacao). Sai do e-mail,
    entao o Cogno refaz a conta sem guardar nada."""
    return "LIGA-" + _b32(codigo_email(email), 30)


_HEROI = re.compile(r"^LIGA-[0-9A-HJKMNP-TV-Z]{6}$")


def _ler_indicado(texto: Any) -> str:
    t = re.sub(r"[\s#-]", "", str(texto or "")).upper()  # o aluno passa o codigo como # de heroi
    if t.startswith("LIGA"):
        t = t[4:]
    return "LIGA-" + t.translate(str.maketrans("OIL", "011")) if t else ""


def _ler_brasao(brasao: Any) -> Optional[Dict[str, int]]:
    if brasao is None:
        return None
    try:
        e, c = int(brasao.get("emblema")), int(brasao.get("cor"))
    except (AttributeError, TypeError, ValueError):
        raise Recusa("Escolha um emblema e uma cor para o seu brasão.", campo="brasao")
    if not (0 <= e < len(EMBLEMAS) and 0 <= c < len(CORES)):
        raise Recusa("Escolha um emblema e uma cor para o seu brasão.", campo="brasao")
    return {"emblema": e, "cor": c}


def escolher_brasao(brasao: Any) -> Dict[str, Any]:
    """O brasao muda quando o aluno quiser (o e-mail, nao)."""
    b = _ler_brasao(brasao)
    with _trava:
        dados = _ler()
        if not dados.get("aluno"):
            raise Recusa("Faça o seu cadastro antes de escolher o brasão.")
        dados["aluno"]["brasao"] = b
        _gravar(dados)
        return dados["aluno"]


def _ja_colou(dados: Dict[str, Any]) -> bool:
    """Depois do primeiro codigo feito para o aluno, o e-mail do cadastro nao troca mais. O codigo da turma nao diz de quem
    e, entao nao trava: quem errou o e-mail descobre no codigo seguinte e ainda corrige sozinho. O codigo de abertura
    guardado antes desta regra nao tem a marca "pessoal" e tambem nao trava."""
    return bool(dados.get("brasoes") or any(x.get("creditos") or x.get("bonus") or any(c.get("pessoal") for c in (x.get("codigos") or {}).values())
                    for x in dados["disciplinas"].values()) or (dados.get("liga") or {}).get("usados"))


def cadastrar(nome: Any, email: Any, agora: Optional[dt.datetime] = None, indicado: Any = None,
              brasao: Any = None) -> Dict[str, Any]:
    nome = " ".join(str(nome or "").split())
    email = normalizar_email(email)
    indicado = _ler_indicado(indicado)
    if len(nome) < 3:
        raise Recusa("Escreva o seu nome completo, como está na faculdade.", campo="nome")
    if len(nome) > 80:
        raise Recusa("O nome pode ter até 80 letras.", campo="nome")
    if not _EMAIL.match(email) or len(email) > 120:
        raise Recusa("Este e-mail não parece completo. Exemplo: ana.souza@email.com", campo="email")
    if indicado and not _HEROI.match(indicado):
        raise Recusa("O código de quem indicou tem este formato: LIGA-K7Q2M9. Confira com o colega.", campo="indicado")
    if indicado and indicado == codigo_heroi(email):
        raise Recusa("Esse é o seu próprio código. Aqui vai o código do colega que indicou você.", campo="indicado")
    novo_brasao = _ler_brasao(brasao)
    with _trava:
        dados = _ler()
        antigo = dados.get("aluno") or {}
        if antigo.get("email") and antigo["email"] != email and _ja_colou(dados):
            raise Recusa("Os códigos que você já colou são do e-mail %s. Para trocar o e-mail, fale com a equipe no grupo da Liga: "
                         "os códigos novos precisam ser feitos para o e-mail novo." % antigo["email"], campo="email")
        dados["aluno"] = {"nome": nome, "email": email, "desde": antigo.get("desde") or _iso(agora or _agora())}
        if antigo.get("indicado") or indicado:
            dados["aluno"]["indicado"] = antigo.get("indicado") or indicado  # a primeira indicacao vale
        if novo_brasao or antigo.get("brasao"):
            dados["aluno"]["brasao"] = novo_brasao or antigo["brasao"]
        _gravar(dados)
        return dados["aluno"]


# ------------------------------------------------------------ o repositorio
def chamados_do_repo(raiz: Path) -> Dict[str, Dict[str, Any]]:
    """Os chamados que a disciplina ja tem: cenarios/j1/chamado.md ... cenarios/s3/chamado.md."""
    saida: Dict[str, Dict[str, Any]] = {}
    for c in CHAMADOS:
        rel = "cenarios/%s/chamado.md" % c
        try:
            arq = caminhos.dentro_de(raiz, rel)
            if not arq.is_file():
                continue
            texto = arq.read_text(encoding="utf-8", errors="replace")[:30000]
        except (OSError, PermissionError):
            continue
        titulo = next((l[2:].strip() for l in texto.splitlines() if l.startswith("# ")), "") or "Chamado " + c
        m = re.search(r"^\s*(?:\*\*)?De:?(?:\*\*)?:?\s*(.+?)\s*$", texto, re.MULTILINE | re.IGNORECASE)
        de = m.group(1).replace("**", "").strip() if m else ""
        dicas = sum(1 for n in range(1, DICAS + 1) if (raiz / "cenarios" / c / ("dica%d.md" % n)).is_file())
        saida[c] = {"titulo": titulo, "de": de, "texto": texto, "caminho": rel, "dicas": dicas}
    return saida


def ler_dica(raiz: Path, c: str, n: int) -> Optional[str]:
    try:
        arq = caminhos.dentro_de(raiz, "cenarios/%s/dica%d.md" % (c, n))
        return arq.read_text(encoding="utf-8", errors="replace")[:20000] if arq.is_file() else None
    except (OSError, PermissionError):
        return None


def ultima_linha(historico: bytes) -> str:
    """A ultima linha que a conferencia escreveu: e ela que diz o que falta."""
    texto = _ANSI.sub("", historico[-20000:].decode("utf-8", errors="replace"))
    linhas = [l.strip() for l in re.split(r"[\r\n]+", texto) if l.strip()]
    linhas = [l for l in linhas if not re.match(r"make(\[\d+\])?: \*\*\*|make(\[\d+\])?: (Entering|Leaving)", l)]
    return linhas[-1][:300] if linhas else ""


# ------------------------------------------------------------------- regras
def _regra(x: Dict[str, Any], nivel: str) -> Optional[Dict[str, Any]]:
    return x.get("codigos", {}).get(nivel)


def _segundos(ch: Dict[str, Any], t: float) -> float:
    s = float(ch.get("segundos") or 0)
    ult = ch.get("tique")
    if ch.get("rodando") and ult is not None and 0 <= t - ult <= TIQUE_MAX:
        s += t - ult
    return s


def _valor(r: Dict[str, Any], dicas: int, segundos: float, quando: str) -> int:
    return moedas(r["hora"], r["minutos"], r["dica"], dicas, segundos, atraso(r["prazo"], quando))


def _avancar(ch: Dict[str, Any], t: float, conectado: bool) -> None:
    ult = ch.get("tique")
    if conectado and ult is not None and 0 <= t - ult <= TIQUE_MAX:
        ch["segundos"] = float(ch.get("segundos") or 0) + (t - ult)
    ch["tique"] = t if conectado else None


def _pausar_todos(dados: Dict[str, Any], t: float, menos: Optional[Tuple[str, str]] = None) -> None:
    for id_, x in dados["disciplinas"].items():
        for c, ch in x.get("chamados", {}).items():
            if ch.get("rodando") and (id_, c) != menos:
                _avancar(ch, t, True)
                ch["rodando"] = False
                ch["tique"] = None


# ----------------------------------------------------------------- brasoes
def conferencia_frase(frase: str) -> int:
    """16 bits da frase do Cogno: NFC, sem espacos nas pontas, espacos seguidos viram um so. 0 = sem frase."""
    f = " ".join(unicodedata.normalize("NFC", frase or "").split())
    return ((zlib.crc32(b"brasao:frase:" + f.encode("utf-8")) & 0xFFFF) or 1) if f else 0


def ler_brasao(texto: str) -> Dict[str, Any]:
    """A resposta do Cogno, colada inteira: o codigo BRASAO- e, se houver, a frase entre « »."""
    bruto = str(texto or "")
    achou = bruto.upper().find("BRASAO")
    if achou < 0:
        raise Recusa("Isso não parece um código de insígnia: ele começa com BRASAO-. Copie de novo do Cogno.")
    bits = sum(tam for _, tam in _BRASAO)
    tam = (bits + 16 + 4) // 5
    corpo = _sem_separadores(bruto[achou + 6:].split("«")[0])
    corpo = re.match(r"[0-9A-Z]*", corpo).group(0)[:tam].translate(str.maketrans("OIL", "011"))
    try:
        total = _de_b32(corpo, bits + 16)
    except ValueError:
        raise Recusa(MSG_CORTADO)
    n, crc = total >> 16, total & 0xFFFF
    if _crc("BRASAO", n, bits) != crc:
        raise Recusa(MSG_CORTADO)
    ler = _Leitor(n, bits)
    v: Dict[str, Any] = {nome: ler.tirar(t) for nome, t in _BRASAO}
    if v["versao"] != 1:
        raise Recusa("Este código é de uma versão mais nova do app. Atualize a Jornada (jornada atualizar) e cole de novo.")
    # a mensagem pode ter outras « » alem da do codigo: vale a que confere
    frases = (" ".join(unicodedata.normalize("NFC", f).split()) for f in re.findall(r"«([^»]{1,300})»", bruto))
    frase = next((f for f in frases if v["frase"] and conferencia_frase(f) == v["frase"]), "")
    v["frase_ok"] = bool(frase)
    v["texto_frase"] = frase
    return v


def _outro_email(al: Dict[str, Any], dados: Dict[str, Any], de_novo: str = "peça o código de novo no chat.") -> Recusa:
    if _ja_colou(dados):   # o app recusaria a troca do e-mail
        return Recusa("Este código foi feito para outro e-mail. O do cadastro (%s) não troca mais, porque você já colou um código "
                      "com ele. Se este é o e-mail que você usa no Cogno, %s Se não é, fale com a equipe no grupo da Liga."
                      % (al["email"], de_novo))
    return Recusa("Este código foi feito para outro e-mail. Confira se o e-mail do cadastro (%s) é o mesmo que "
                  "você usa no Cogno; para corrigir, use o botão «Como funciona», no fim do Meu trabalho. "
                  "Se for o mesmo, %s" % (al["email"], de_novo))


def _titulo_da_disciplina(catalogo: Optional[Dict[str, Any]], numero: int) -> str:
    achada = next((o for o in (catalogo or {}).get("disciplinas", []) if codigo_disciplina(o["id"]) == numero), None)
    return achada["titulo"] if achada else "outra disciplina"


def _ja_somado_em(dados: Dict[str, Any], catalogo: Optional[Dict[str, Any]], info: Dict[str, Any]) -> Optional[str]:
    """O titulo do curso onde este credito de outra disciplina ja entrou, ou None."""
    for id_, x in dados.get("disciplinas", {}).items():
        if codigo_disciplina(id_) == info["disciplina"] and info["numero"] in x.get("usados", []):
            return _titulo_da_disciplina(catalogo, info["disciplina"])
    return None


def _outra_disciplina(titulo: str) -> Recusa:
    return Recusa("Este código é de %s. Abra o Meu trabalho dessa disciplina e cole o código lá." % titulo)


def _ja_usado(de_novo: str = "peça no chat do Cogno.") -> Recusa:
    return Recusa("Este código já foi usado. Se você precisa de outro, %s" % de_novo)


def colar_brasao(texto: str, agora: Optional[dt.datetime] = None) -> Dict[str, Any]:
    """Guarda o que o Cogno entregou. Insignia, pontos e borda valem mesmo se a frase nao conferir."""
    agora = agora or _agora()
    codigo, aviso = achar_codigo(texto, ("BRASAO",))
    info = ler_brasao(" ".join([codigo] + re.findall(r"«[^»]{1,300}»", str(texto))) if codigo else texto)
    with _trava:
        dados = _ler()
        al = dados.get("aluno")
        if not al:
            raise Recusa("Faça o seu cadastro antes de colar um código.")
        if info["email"] != codigo_email(al["email"]):
            raise _outro_email(al, dados)
        if _brasao_ja_usado(dados, info):
            raise Recusa("Este código já foi usado.")
        _guardar_brasao(dados, info, agora)
        _gravar(dados)
    tipo = TIPOS_BRASAO[info["tipo"]]
    if tipo == "regra" and info["valor"] in _FRAGMENTO:
        k, nome = _FRAGMENTO[info["valor"]]
        mensagem = "Fragmento %d do Pergaminho%s revelado! O Cogno confirmou." % (k, ", %s," % nome if nome else "")
    elif tipo == "regra":
        nome = _NOME_INSIGNIA.get(info["valor"], ("", "nova"))[1]
        mensagem = "Insígnia %s! O Cogno confirmou." % nome
    elif tipo == "decisao" and info["valor"] == VALOR_HEROI:
        mensagem = "Este é o seu código de Herói: use-o em Certificado de Herói, no site da Liga."
    elif tipo == "decisao" and titulo_do_codigo(info["valor"]):
        titulo = titulo_do_codigo(info["valor"])
        mensagem = "Título %s! O Cogno confirmou." % nome_do_titulo(titulo)
        if TITULOS[titulo] == "Mestre dos Dados":   # so a insignia INSIGNIA_MESTRE da o posto e o certificado
            mensagem += " Aqui no app ele aparece com a insígnia Mestre dos Dados, que tem um código próprio."
    elif tipo == "decisao":
        mensagem = "Insígnia %s! Professores de disciplinas diferentes indicaram você." % (MOTIVOS[info["valor"]] if info["valor"] < len(MOTIVOS) else "nova")
    elif tipo == "resiliencia":
        mensagem = "Pontos de resiliência: agora são %d nesta disciplina." % info["valor"]
    else:
        mensagem = "Borda %s confirmada pelo Cogno." % NOME[NIVEIS[info["nivel"]]]
    if info["frase"] and not info["frase_ok"]:
        mensagem += " A mensagem do Cogno não veio inteira: para vê-la, copie a resposta toda e cole de novo."
    return _avisar({"tipo": "brasao", "brasao": tipo, "mensagem": mensagem}, aviso)


# ------------------------------------------------------------------ acoes
def _brasao_ja_usado(dados: Dict[str, Any], info: Dict[str, Any]) -> bool:
    return any(b["numero"] == info["numero"] for b in dados.get("brasoes", []))


def _guardar_brasao(dados: Dict[str, Any], info: Dict[str, Any], agora: dt.datetime) -> None:
    item = {k: info[k] for k in ("numero", "disciplina", "nivel", "tipo", "valor")}
    item["colado_em"] = _iso(agora)
    if info["frase_ok"]:
        item["frase"] = info["texto_frase"]
    dados.setdefault("brasoes", []).append(item)


def _nome_do_brasao(info: Dict[str, Any]) -> str:
    """O que o BRASAO- entregou, em poucas palavras, para a mensagem de quem colou junto com creditos."""
    tipo, valor = TIPOS_BRASAO[info["tipo"]], info["valor"]
    if tipo == "regra" and valor in _FRAGMENTO:
        return "fragmento %d do Pergaminho" % _FRAGMENTO[valor][0]
    if tipo == "regra":
        return "insígnia %s" % _NOME_INSIGNIA.get(valor, ("", "nova"))[1]
    if tipo == "decisao" and valor == VALOR_HEROI:
        return "código de Herói (use em Certificado de Herói, no site da Liga)"
    if tipo == "decisao" and titulo_do_codigo(valor):
        return "título %s" % nome_do_titulo(titulo_do_codigo(valor))
    if tipo == "decisao":
        return "insígnia %s" % (MOTIVOS[valor] if valor < len(MOTIVOS) else "nova")
    if tipo == "resiliencia":
        return "pontos de resiliência (agora %d nesta disciplina)" % valor
    return "borda %s" % NOME[NIVEIS[info["nivel"]]]


def _somar_um(dados: Dict[str, Any], al: Dict[str, Any], d: Optional[Dict[str, Any]], catalogo: Optional[Dict[str, Any]],
              info: Dict[str, Any], agora: dt.datetime) -> Tuple[Any, str]:
    """Um dos varios creditos, com as mesmas conferencias do credito sozinho: (o que entrou, onde); (None, "") se ja tinha
    entrado; (titulo, "outro curso") se ja estava somado em outro. O de trabalho devolve (nivel, total de antes): a frase
    sai no fim, com o total que vale. Quando nao pode entrar, levanta a recusa de sempre, com .curto."""
    def falha(recusa: Recusa, curto: str) -> Recusa:
        recusa.curto = curto
        return recusa

    if info["email"] != codigo_email(al["email"]):
        raise falha(_outro_email(al, dados), "de outro e-mail")
    liga = info["disciplina"] == LIGA_ID
    if liga:
        if info["numero"] in (dados.get("liga") or {}).get("usados", []):
            return None, ""
        try:
            _somar_liga(dados, info, agora)
        except Recusa as e:
            raise falha(e, "de %s, sem dizer a disciplina" % info["classe"])
        return "crédito da Liga (🪙 %d)" % info["valor"], "liga"
    if d is None or info["disciplina"] != codigo_disciplina(d["id"]):
        somado = _ja_somado_em(dados, catalogo, info)
        if somado:
            return somado, "outro curso"
        titulo = _titulo_da_disciplina(catalogo, info["disciplina"])
        raise falha(_outra_disciplina(titulo), "de %s (cole no Meu trabalho dessa disciplina)" % titulo)
    x = _disc(dados, d["id"])
    if info["numero"] in x["usados"]:
        return None, ""
    nivel = info["nivel"]
    antes = _confirmado(x, nivel)["trabalho"]
    x["creditos"].append({"numero": info["numero"], "nivel": nivel, "classe": info["classe"], "valor": info["valor"],
                          "colado_em": _iso(agora)})
    x["usados"].append(info["numero"])
    if info["classe"] != "trabalho":
        return "%s do %s (🪙 %d)" % (info["classe"], NOME[nivel], info["valor"]), "disciplina"
    return (nivel, antes), "disciplina"


def _colar_creditos(d: Optional[Dict[str, Any]], texto: str, achados: List[Tuple[str, str, Optional[Recusa], bool]],
                    catalogo: Optional[Dict[str, Any]], agora: dt.datetime) -> Dict[str, Any]:
    """Varios CREDITO- na mesma mensagem (com ou sem um BRASAO-): entram todos os que valem, numa gravacao so."""
    creditos: Dict[str, Optional[Recusa]] = {}
    brasoes: Dict[str, Optional[Recusa]] = {}
    for tipo, codigo, recusa, grudado in achados:
        if recusa is None or grudado:
            (creditos if tipo == "CREDITO" else brasoes if tipo == "BRASAO" else {}).setdefault(codigo, recusa)
    outro_cortado = any(tipo == "OS" and recusa is not None and grudado for tipo, _, recusa, grudado in achados)
    with _trava:
        dados = _ler()
        al = dados.get("aluno")
        if not al:
            raise Recusa("Faça o seu cadastro antes de colar um código.")
        entrou: List[Any] = []
        onde, falhas, recusas, usados = [], [], [], 0
        trabalho_antes: Dict[str, int] = {}   # nivel -> o total confirmado antes desta mensagem
        somados: Dict[str, int] = {}          # curso -> quantos creditos desta mensagem ja estavam somados nele
        nivel, pede_brasao, brasao = None, False, None
        for k, (codigo, recusa) in enumerate(creditos.items(), 1):
            try:
                if recusa is not None:
                    recusa.curto = ("incompleto ou com um caractere trocado" if recusa.mensagem == MSG_CORTADO
                                    else "de uma versão mais nova do app (atualize a Jornada)")
                    recusa.cortado = recusa.mensagem == MSG_CORTADO   # o fim de um cortado nao diz qual e
                    raise recusa
                info = ler_codigo(codigo)
                item, lugar = _somar_um(dados, al, d, catalogo, info, agora)
            except Recusa as e:
                falhas.append("%dº crédito%s, %s" % (k, "" if getattr(e, "cortado", False) else " (final %s)" % codigo[-5:], e.curto))
                recusas.append(e)
                continue
            if item is None:
                usados += 1
                continue
            if lugar == "outro curso":
                somados[item] = somados.get(item, 0) + 1
                continue
            if isinstance(item, tuple):   # trabalho: uma frase por nivel, na posicao do primeiro
                if item[0] in trabalho_antes:
                    onde.append(lugar)
                    continue
                trabalho_antes[item[0]] = item[1]
            entrou.append(item)
            onde.append(lugar)
            if lugar == "disciplina" and nivel is None:
                nivel = info["nivel"]
        if brasoes:
            codigo, recusa = next(iter(brasoes.items()))
            # so entra com seguranca um BRASAO- so, inteiro e com a frase que ele pede
            info = None if len(brasoes) > 1 or recusa is not None else \
                ler_brasao(" ".join([codigo] + re.findall(r"«[^»]{1,300}»", str(texto))))
            if info is None or (info["frase"] and not info["frase_ok"]):
                pede_brasao = True
            elif info["email"] != codigo_email(al["email"]):
                falhas.append("a insígnia, de outro e-mail")
                recusas.append(_outro_email(al, dados))
            elif not _brasao_ja_usado(dados, info):
                _guardar_brasao(dados, info, agora)
                brasao = TIPOS_BRASAO[info["tipo"]]
                entrou.append(_nome_do_brasao(info))
        pedido = "para a insígnia, cole só o BRASAO-, com a frase entre « »"
        if not entrou:
            ja = Recusa("Este crédito já estava somado em %s." % next(iter(somados))) if somados else None
            recusa = recusas[0] if recusas else ja or (_ja_usado() if usados else Recusa(MSG_CORTADO))
            if pede_brasao:
                raise Recusa("%s %s." % (recusa.mensagem, pedido[0].upper() + pedido[1:]))
            raise recusa
        _gravar(dados)
        na_disciplina = "disciplina" in onde or (d is not None and not onde)
        na_liga = "liga" in onde or d is None
        total = 0
        if na_disciplina:
            x = _disc(dados, d["id"])
            total = sum(sum(_confirmado(x, n).values()) for n in NIVEIS)
        da_liga = _liga_publica(dados)["saldo"]
    if na_disciplina and na_liga:
        saldo = ": 🪙 %d tokens de conhecimento em %s e 🪙 %d na Liga" % (total, d.get("titulo", d["id"]), da_liga)
    elif na_disciplina:
        saldo = " de %s: 🪙 %d tokens de conhecimento" % (d.get("titulo", d["id"]), total)
    else:
        saldo = " na Liga: 🪙 %d tokens de conhecimento" % da_liga
    for i, item in enumerate(entrou):
        if isinstance(item, tuple):
            nv, antes = item
            vale = _confirmado(_disc(dados, d["id"]), nv)["trabalho"]
            entrou[i] = "trabalho do %s (%s)" % (NOME[nv], "🪙 %d" % vale if vale > antes else "já estava somado")
    entrou += ["%s que já %s em %s" % ("um crédito" if n == 1 else "%d créditos" % n, "estava somado" if n == 1 else "estavam somados", curso)
               for curso, n in somados.items()]
    lista = entrou[0] if len(entrou) == 1 else "%s e %s" % (", ".join(entrou[:-1]), entrou[-1])
    mensagem = "Confirmado: %s; saldo confirmado%s." % (lista, saldo)
    if outro_cortado:
        falhas.append("outro código, incompleto")
    if falhas:
        mensagem += " Não entrou: %s%s." % ("; ".join(falhas), "; " + pedido if pede_brasao else "")
    elif pede_brasao:
        mensagem += " %s." % (pedido[0].upper() + pedido[1:])
    if onde:
        resposta = {"tipo": "credito", "liga": "disciplina" not in onde, "nivel": nivel, "mensagem": mensagem}
    else:
        resposta = {"tipo": "brasao", "brasao": brasao, "nivel": None, "mensagem": mensagem}
    if falhas or pede_brasao:
        resposta["fica"] = True
    return resposta
def tem_codigo() -> bool:
    """O aluno já colou algum código de abertura, de qualquer disciplina."""
    return any(x.get("codigos") for x in (_ler().get("disciplinas") or {}).values())


def colar_codigo(d: Optional[Dict[str, Any]], texto: str, catalogo: Optional[Dict[str, Any]] = None,
                 agora: Optional[dt.datetime] = None) -> Dict[str, Any]:
    """O campo Código do Cogno. Sem disciplina (d None), e o campo da pagina da Liga: so o credito da Liga (e o BRASAO-)."""
    agora = agora or _agora()
    achados = list(_varrer(texto, ("OS", "CREDITO", "BRASAO")))
    validos = {codigo: tipo for tipo, codigo, recusa, _ in achados if recusa is None}
    cortado = any(tipo == "CREDITO" and recusa is not None and grudado for tipo, _, recusa, grudado in achados)
    # a mensagem do acerto traz um CREDITO- do trabalho e outro da pergunta: entram de uma vez. Com OS-, um de cada vez
    if "CREDITO" in validos.values() and "OS" not in validos.values() and (len(validos) > 1 or cortado):
        return _colar_creditos(d, texto, achados, catalogo, agora)
    codigo, aviso = achar_codigo(texto)
    if codigo.startswith("BRASAO") if codigo else "BRASAO" in str(texto or "").upper():
        return _avisar(colar_brasao(texto, agora), aviso)
    info = ler_codigo(codigo or texto, "o código que começa com OS-" if d else "o crédito, que começa com CREDITO-")
    with _trava:
        dados = _ler()
        al = dados.get("aluno")
        if not al:
            raise Recusa("Faça o seu cadastro antes de colar um código.")
        # o código do passo a passo de Primeiros passos sai do certificado de aluno, e não de um pedido por texto
        certificado = (info["tipo"] == "abertura" and info["nivel"] == "iniciante"
                       and info["disciplina"] == codigo_disciplina("jornada_primeiros_passos"))
        de_novo = "cole de novo a mensagem do seu certificado, inteira, no privado do Oráculo."
        # nos cursos seguintes, o código do passo a passo sai do certificado de conclusão do curso anterior
        antes_dele = next((ORDEM_CURSOS[n - 1][1] for n, (c, _) in enumerate(ORDEM_CURSOS) if n and codigo_disciplina(c) == info["disciplina"]),
                          None) if info["tipo"] == "abertura" and info["nivel"] == "iniciante" else None
        pedir = {"de_novo": "cole de novo o token do certificado de %s no privado do Cogno." % antes_dele} if antes_dele else {}
        # o codigo de abertura pode ser da turma inteira (e-mail 0); o credito e sempre de um aluno
        turma = info["tipo"] == "abertura" and info["email"] == 0
        if not turma and info["email"] != codigo_email(al["email"]):
            if certificado and _ja_colou(dados):   # o app não troca mais o e-mail: só a equipe resolve
                raise Recusa("Este código foi feito para outro e-mail. O e-mail do cadastro aqui no app é %s, e não dá mais para "
                             "trocar aqui, porque você já colou um código com ele. Fale com a equipe no grupo da Liga." % al["email"])
            if certificado:   # colar o mesmo certificado daria o mesmo e-mail: o conserto é no app ou no site
                raise Recusa("Este código foi feito para outro e-mail. O Cogno guarda o primeiro certificado que você colou. "
                             "Deixe o e-mail daqui (%s) igual ao que você usou em Entrar na Liga: é no botão «Como funciona», "
                             "no fim do Meu trabalho." % al["email"])
            raise _outro_email(al, dados, **pedir)
        # o credito da Liga vale no campo de qualquer disciplina e no da pagina da Liga
        if info["disciplina"] == LIGA_ID:
            mensagem = _somar_liga(dados, info, agora)
            _gravar(dados)
            return _avisar({"tipo": "credito", "liga": True, "nivel": None, "mensagem": mensagem}, aviso)
        if d is None or info["disciplina"] != codigo_disciplina(d["id"]):
            somado = info["tipo"] == "credito" and _ja_somado_em(dados, catalogo, info)
            if somado:
                raise Recusa("Este crédito já estava somado em %s." % somado)
            raise _outra_disciplina(_titulo_da_disciplina(catalogo, info["disciplina"]))
        x = _disc(dados, d["id"])
        if info["numero"] in x["usados"]:
            raise _ja_usado(de_novo) if certificado else _ja_usado(**pedir)
        nivel = info["nivel"]
        if info["tipo"] == "abertura":
            antes = x["codigos"].get(nivel)
            x["codigos"][nivel] = {k: info[k] for k in ("numero", "abertura", "prazo", "hora", "minutos", "dica")}
            x["codigos"][nivel]["colado_em"] = _iso(agora)
            if not turma or (antes or {}).get("pessoal"):   # o da turma, colado depois, não destrava
                x["codigos"][nivel]["pessoal"] = True
            mensagem = ("%s atualizado. O prazo agora é %s." if antes else "%s liberado! O prazo é %s.") % (NOME[nivel], data_br(info["prazo"]))
        else:
            # o credito vem do Cogno: entra mesmo com o nivel trancado; o limite de extras e ele quem aplica
            antes = _confirmado(x, nivel)["trabalho"]
            x["creditos"].append({"numero": info["numero"], "nivel": nivel, "classe": info["classe"], "valor": info["valor"],
                                  "colado_em": _iso(agora)})
            if info["classe"] == "trabalho":
                total = _confirmado(x, nivel)["trabalho"]
                mensagem = ("Crédito confirmado: o %s tem agora 🪙 %d tokens de conhecimento confirmados." % (NOME[nivel], total) if total > antes
                            else "Este crédito já estava somado: o %s continua com 🪙 %d tokens de conhecimento confirmados." % (NOME[nivel], total))
            elif info["classe"] == "pergunta":
                mensagem = "Crédito de 🪙 %d tokens de conhecimento somado. Boa resposta no chat!" % info["valor"]
            else:
                mensagem = "Crédito extra de 🪙 %d tokens de conhecimento somado." % info["valor"]
        x["usados"].append(info["numero"])
        _gravar(dados)
    return _avisar({"tipo": info["tipo"], "nivel": nivel, "mensagem": mensagem}, aviso)


def _somar_liga(dados: Dict[str, Any], info: Dict[str, Any], agora: dt.datetime) -> str:
    """Guarda o credito da Liga (disciplina LIGA_ID) em dados["liga"], fora das disciplinas."""
    if info["tipo"] == "abertura":
        raise Recusa("Este código de abertura não é de nenhuma disciplina, e a Liga não tem nível para abrir. "
                     "Peça de novo no chat do Cogno, dizendo a disciplina.")
    if info["classe"] != "extra":
        raise Recusa("Crédito de %s é sempre de uma disciplina, e este não diz qual. Na Liga só vale o crédito extra. "
                     "Peça de novo no chat do Cogno." % info["classe"])
    liga = dados.setdefault("liga", {})
    for chave, vazio in (("creditos", []), ("usados", [])):
        liga.setdefault(chave, vazio)
    if info["numero"] in liga["usados"]:
        raise Recusa("Este código já foi usado.")
    liga["creditos"].append({"numero": info["numero"], "valor": info["valor"], "colado_em": _iso(agora)})
    liga["usados"].append(info["numero"])
    return "Crédito da Liga de 🪙 %d tokens de conhecimento somado." % info["valor"]


def _liga_publica(dados: Dict[str, Any]) -> Dict[str, Any]:
    """Os creditos da Liga como a pagina ve: o saldo (entra no total, em nenhuma disciplina) e cada credito."""
    cs = (dados.get("liga") or {}).get("creditos") or []
    return {"saldo": sum(c["valor"] for c in cs), "creditos": [{"valor": c["valor"], "colado_em": c["colado_em"]} for c in cs]}


def _confirmado(x: Dict[str, Any], nivel: str) -> Dict[str, int]:
    """O que o Cogno ja confirmou no nivel: o maior total de trabalho colado e a soma dos extras.

    O credito de trabalho leva o total acumulado, entao colar duas vezes, fora de ordem ou
    perder um credito nao muda nada: vale o maior. Os BONUS- de antes contam como extra.
    """
    cs = [c for c in x.get("creditos", []) if c["nivel"] == nivel]
    trab = max([c["valor"] for c in cs if c["classe"] == "trabalho"], default=0)
    extras = sum(c["valor"] for c in cs if c["classe"] != "trabalho")
    extras += sum(b["valor"] for b in x.get("bonus", []) if b["nivel"] == nivel)
    return {"trabalho": trab, "extras": extras}


def pode_abrir(d: Dict[str, Any], raiz: Path, c: str) -> Optional[str]:
    """None se o chamado pode abrir; senao, a mensagem que explica o porque."""
    if c == "0":
        return None
    if c not in CHAMADOS or c not in chamados_do_repo(raiz):
        return "Este chamado não existe nesta disciplina."
    nivel = DA_LETRA[c[0]]
    x = _ler()["disciplinas"].get(d["id"]) or {}
    if not _regra(x, nivel):
        return ("🔒 O %s ainda está trancado. Cole o código de abertura do %s, que o Cogno manda no seu privado."
                % (NOME[nivel], NOME[nivel]))
    return None


def abrir_chamado(d: Dict[str, Any], raiz: Path, c: str, agora: Optional[dt.datetime] = None) -> Optional[Dict[str, Any]]:
    """Depois que `make cenario c=j1` terminou sem erro: o relogio comeca."""
    agora = agora or _agora()
    t = agora.timestamp()
    with _trava:
        dados = _ler()
        if not dados.get("aluno"):
            return None
        x = _disc(dados, d["id"])
        if c == "0":
            _pausar_todos(dados, t)
            _gravar(dados)
            return {"disciplina": d["id"], "tipo": "desfeito", "mensagem": "Chamado desfeito. O relógio parou."}
        if pode_abrir(d, raiz, c):
            return None
        ch = x["chamados"].setdefault(c, {"aberto_em": None, "segundos": 0.0, "rodando": False, "tique": None,
                                           "dicas": 0, "tentativas": 0, "resolvido_em": None})
        _pausar_todos(dados, t, (d["id"], c))
        if not ch.get("aberto_em"):
            ch["aberto_em"] = _iso(agora)
        if not ch.get("resolvido_em") and not ch.get("rodando"):
            ch["rodando"] = True
            ch["tique"] = t
        _gravar(dados)
    return {"disciplina": d["id"], "tipo": "aberto", "id": c, "mensagem": "Chamado %s aberto. O relógio começou." % c}


def relogio(d: Dict[str, Any], c: str, acao: str, agora: Optional[dt.datetime] = None) -> None:
    agora = agora or _agora()
    t = agora.timestamp()
    with _trava:
        dados = _ler()
        ch = (dados["disciplinas"].get(d["id"]) or {}).get("chamados", {}).get(c)
        if not ch or not ch.get("aberto_em"):
            raise Recusa("Abra o chamado antes.")
        if ch.get("resolvido_em"):
            raise Recusa("Este chamado já está resolvido: o relógio não anda mais.")
        if acao == "pausar":
            _avancar(ch, t, True)
            ch["rodando"], ch["tique"] = False, None
        elif acao == "continuar":
            _pausar_todos(dados, t, (d["id"], c))
            ch["rodando"], ch["tique"] = True, t
        else:
            raise Recusa("Ação desconhecida.")
        _gravar(dados)


def tique(conectado: bool, agora: Optional[dt.datetime] = None) -> None:
    """Chamado a cada poucos segundos: o relogio so anda com a pagina da Jornada aberta."""
    t = (agora or _agora()).timestamp()
    with _trava:
        dados = _ler()
        mudou = False
        for x in dados["disciplinas"].values():
            for ch in x.get("chamados", {}).values():
                if ch.get("rodando"):
                    _avancar(ch, t, conectado)
                    mudou = True
        if mudou:
            _gravar(dados)


def registrar_conferencia(d: Dict[str, Any], raiz: Path, e: Optional[str] = None, c: Optional[str] = None,
                          certo: bool = False, mensagem: str = "",
                          agora: Optional[dt.datetime] = None) -> Optional[Dict[str, Any]]:
    """Cada `make conferir` feito pela tela. Devolve o que a pagina precisa mostrar."""
    agora = agora or _agora()
    t = agora.timestamp()
    etapas = [str(x["e"]) for x in (d.get("avaliacao") or {}).get("etapas", [])]
    with _trava:
        dados = _ler()
        if not dados.get("aluno"):
            return None
        x = _disc(dados, d["id"])
        if c:
            if c not in CHAMADOS or c not in chamados_do_repo(raiz):
                return None
            ch = x["chamados"].get(c)
            if not ch or not ch.get("aberto_em"):
                return {"disciplina": d["id"], "tipo": "chamado", "id": c, "certo": False, "contou": False,
                        "mensagem": "Abra o chamado pela tela Meu trabalho antes de conferir: é lá que o relógio começa."}
            ch["tentativas"] = int(ch.get("tentativas") or 0) + 1
            ch["mensagem"], ch["ultima"] = mensagem, _iso(agora)
            primeira = certo and not ch.get("resolvido_em")
            if primeira:
                _avancar(ch, t, True)
                ch["rodando"], ch["tique"] = False, None
                ch["resolvido_em"] = _iso(agora)
                ch["segundos_ao_resolver"] = int(ch["segundos"])
                ch["dicas_ao_resolver"] = int(ch.get("dicas") or 0)
            _gravar(dados)
            item = {"disciplina": d["id"], "tipo": "chamado", "id": c}
        elif e:
            e = str(e)
            if e not in etapas:
                return None
            et = x["etapas"].setdefault(e, {"certo_em": None, "tentativas": 0})
            et["tentativas"] = int(et.get("tentativas") or 0) + 1
            et["mensagem"], et["ultima"] = mensagem, _iso(agora)
            primeira = certo and not et.get("certo_em")
            if primeira:
                et["certo_em"] = _iso(agora)
            _gravar(dados)
            item = {"disciplina": d["id"], "tipo": "etapa", "id": e}
        else:
            return None
    p = painel(d, raiz, agora)
    achado = next((i for i in (p["chamados"] if c else p["etapas"]) if i["id"] == item["id"]), {})
    return dict(item, certo=certo, contou=True, primeira=primeira, mensagem=mensagem,
                moedas=achado.get("moedas") if primeira else None, saldo=p["saldo"], a_confirmar=p["a_confirmar"])


def pedir_dica(d: Dict[str, Any], raiz: Path, c: str, custo: Any = None,
               agora: Optional[dt.datetime] = None) -> Dict[str, Any]:
    """A proxima dica. Se ela custa moedas e o aluno ainda nao viu o preco, devolve o preco para confirmar."""
    agora = agora or _agora()
    t = agora.timestamp()
    with _trava:
        dados = _ler()
        x = _disc(dados, d["id"])
        ch = x["chamados"].get(c)
        if not ch or not ch.get("aberto_em"):
            raise Recusa("Abra o chamado antes de pedir uma dica.")
        n = int(ch.get("dicas") or 0) + 1
        if n > DICAS:
            raise Recusa("Você já viu as 3 dicas deste chamado. Elas continuam na tela do chamado.")
        texto = ler_dica(raiz, c, n)
        if texto is None:
            raise Recusa("Esta dica ainda não foi escrita nesta disciplina. Avise o professor.")
        r = _regra(x, DA_LETRA[c[0]])
        de = para = 0
        if r and not ch.get("resolvido_em"):
            seg = _segundos(ch, t)
            de = _valor(r, n - 1, seg, _iso(agora))
            para = _valor(r, n, seg, _iso(agora))
        preco = de - para
        try:
            aceito = int(custo) if custo is not None else None
        except (TypeError, ValueError):
            aceito = None
        if preco > 0 and aceito != preco:
            raise Recusa("Esta dica custa 🪙 %d tokens de conhecimento." % preco, confirmar={"n": n, "custo": preco, "de": de, "para": para})
        ch["dicas"] = n
        _gravar(dados)
    return {"n": n, "texto": texto, "custo": preco, "de": de, "para": para}


# ------------------------------------------------------------------- painel
def painel(d: Dict[str, Any], raiz: Path, agora: Optional[dt.datetime] = None) -> Dict[str, Any]:
    """Tudo o que a tela Meu trabalho mostra, ja calculado."""
    agora = agora or _agora()
    t, hoje, iso = agora.timestamp(), agora.date(), _iso(agora)
    dados = _ler()
    x = dados["disciplinas"].get(d["id"]) or {}
    regras = {n: _regra(x, n) for n in NIVEIS}
    repo = chamados_do_repo(raiz)

    etapas = []
    for item in (d.get("avaliacao") or {}).get("etapas", []):
        e = str(item["e"])
        et = x.get("etapas", {}).get(e, {})
        r = regras["iniciante"]
        etapas.append({
            "id": e, "titulo": item.get("titulo") or "Etapa " + e, "roteiro": item.get("roteiro"), "insignia": item.get("insignia"),
            "extra": bool(item.get("extra")),
            "certo_em": et.get("certo_em"), "tentativas": et.get("tentativas", 0), "mensagem": et.get("mensagem"),
            "moedas": moedas(r["hora"], 0, 0, 0, 0, atraso(r["prazo"], et["certo_em"])) if r and et.get("certo_em") else None,
            "vale": moedas(r["hora"], 0, 0, 0, 0, atraso(r["prazo"], iso)) if r else PADRAO["iniciante"]["hora"],
        })

    chamados = []
    for c in CHAMADOS:
        if c not in repo:
            continue
        nivel = DA_LETRA[c[0]]
        r = regras[nivel]
        ch = x.get("chamados", {}).get(c, {})
        resolvido = ch.get("resolvido_em")
        estado = ("trancado" if not r else "resolvido" if resolvido else "aberto" if ch.get("rodando")
                  else "pausado" if ch.get("aberto_em") else "novo")
        seg = float(ch.get("segundos_ao_resolver", 0)) if resolvido else _segundos(ch, t)
        dicas = int(ch.get("dicas") or 0)
        base = r or dict(PADRAO[nivel], prazo=hoje.isoformat())
        info = {
            "id": c, "nivel": nivel, "titulo": repo[c]["titulo"], "de": repo[c]["de"], "texto": repo[c]["texto"],
            "caminho": repo[c]["caminho"], "estado": estado, "segundos": int(seg), "rodando": bool(ch.get("rodando")),
            "previsto": base["minutos"] * 60, "dicas": dicas, "dicas_existem": repo[c]["dicas"],
            "tentativas": ch.get("tentativas", 0), "mensagem": ch.get("mensagem"), "aberto_em": ch.get("aberto_em"),
            "resolvido_em": resolvido, "moedas": None, "vale": _valor(base, 0, 0, iso), "faixas": [], "precos": [],
            "dicas_vistas": [{"n": k, "texto": ler_dica(raiz, c, k) or ""} for k in range(1, min(dicas, DICAS) + 1)],
        }
        if resolvido and r:
            info["moedas"] = _valor(r, int(ch.get("dicas_ao_resolver") or 0), seg, resolvido)
            info["dicas_contam"] = int(ch.get("dicas_ao_resolver") or 0)
        elif r:
            m = r["minutos"]
            pontos = [(m * 60, 0), (2 * m * 60, m * 60 + 1), (None, 2 * m * 60 + 1)] if m > 0 else [(None, 0)]
            info["faixas"] = [{"ate": ate, "valor": _valor(r, dicas, s, iso)} for ate, s in pontos]
            info["precos"] = [_valor(r, k - 1, seg, iso) - _valor(r, k, seg, iso) for k in range(1, DICAS + 1)]
            info["vale"] = _valor(r, dicas, seg, iso)
        chamados.append(info)

    creditos = [dict(c, nome=NOME[c["nivel"]]) for c in x.get("creditos", [])]
    creditos += [dict(b, classe="extra", nome=NOME[b["nivel"]]) for b in x.get("bonus", [])]
    niveis = []
    for n in NIVEIS:
        r = regras[n]
        itens = [e for e in etapas if not e["extra"]] if n == "iniciante" else [c for c in chamados if c["nivel"] == n]
        feitos = sum(1 for i in itens if (i.get("certo_em") if n == "iniciante" else i.get("resolvido_em")))
        calculado = sum(i["moedas"] or 0 for i in itens)
        conf = _confirmado(x, n)
        estado = ("sem_codigo" if not r else "feito" if itens and feitos == len(itens) else "aberto")
        niveis.append({
            "nivel": n, "nome": NOME[n], "estado": estado, "feitos": feitos, "total": len(itens),
            # moedas: as confirmadas pelo Cogno; a_confirmar: o que o app calculou e o Cogno ainda nao creditou
            "moedas": conf["trabalho"] + conf["extras"], "calculado": calculado,
            "a_confirmar": max(0, calculado - conf["trabalho"]), "extras": conf["extras"],
            "prazo": r["prazo"] if r else None, "faltam": (dt.date.fromisoformat(r["prazo"]) - hoje).days if r else None,
            "regra": {k: (r or PADRAO[n])[k] for k in ("hora", "minutos", "dica")},
        })
    saldo = sum(nv["moedas"] for nv in niveis)
    # o teto do curso e a formula do catalogo (regra B): as etapas que contam, 3 chamados por nivel de carreira e
    # 1 pergunta do Cogno por nivel. painel e resumo devolvem o MESMO maximo que maximo_por_etapas (e que d.tokens),
    # sem mudar como os tokens ganhos (saldo, a_confirmar) sao somados.
    maximo = maximo_por_etapas(etapas_que_contam(d.get("avaliacao") or {}))
    atual = next((nv for nv in reversed(niveis) if nv["estado"] != "sem_codigo"), None)
    return {
        "aluno": dados.get("aluno"), "disciplina": d["id"], "titulo": d.get("titulo", d["id"]),
        "saldo": saldo, "a_confirmar": sum(nv["a_confirmar"] for nv in niveis), "maximo": maximo, "niveis": niveis,
        "atual": atual["nivel"] if atual else None,
        "etapas": etapas, "chamados": chamados, "tem_chamados": bool(chamados), "creditos": creditos,
        "proximo": _proximo(d, niveis, etapas, chamados), "agora": iso, "relogio": t,
    }


# A regra «um curso por vez»: o certificado de conclusão de um curso abre o seguinte; os outros ainda não abrem.
# A mesma ordem está em CURSO_ANTERIOR, no app.js.
ORDEM_CURSOS = [("jornada_primeiros_passos", "Primeiros Passos"), ("jornada_sql_do_zero", "SQL do zero"),
                ("jornada_python_do_zero", "Python do zero"), ("jornada_linux_do_zero", "Linux do zero")]
NAO_ABRE = "Este curso ainda não abre nesta fase da Liga. Comece por Primeiros Passos, SQL do zero, Python do zero e Linux do zero, nesta ordem."


def como_abre(id_: str) -> str:
    """Como abrir um curso que não é o Primeiros passos (esse abre com o certificado de aluno)."""
    i = next((n for n, (c, _) in enumerate(ORDEM_CURSOS) if c == id_), 0)
    if not i:
        return NAO_ABRE
    return ("Este curso abre com o certificado de conclusão de %s. Na sala Certificados da página da Liga, clique em Copiar token "
            "e cole no grupo da Liga ou no privado do Cogno. O código de abertura (começa com OS-) chega no seu privado."
            % ORDEM_CURSOS[i - 1][1])


def _curso_seguinte(id_: str) -> Optional[Tuple[str, str]]:
    return next((ORDEM_CURSOS[n + 1] for n, (c, _) in enumerate(ORDEM_CURSOS[:-1]) if c == id_), None)


def _abre_o_proximo(id_: str, confirmado: bool = False) -> str:
    """O Júnior é extra: quem fechou o Iniciante já pode abrir o próximo curso com o certificado. Vazio se o próximo já abriu."""
    prox = _curso_seguinte(id_)
    if not prox or _regra(_ler()["disciplinas"].get(prox[0]) or {}, "iniciante"):
        return ""
    return (" O seu certificado já abre o próximo curso: %s." if confirmado
            else " Depois de colar o crédito, o seu certificado abre o próximo curso: %s.") % prox[1]


def _proximo(d: Dict[str, Any], niveis: List[Dict[str, Any]], etapas: List[Dict[str, Any]],
             chamados: List[Dict[str, Any]]) -> Dict[str, Any]:
    nv = {n["nivel"]: n for n in niveis}
    if nv["iniciante"]["estado"] == "sem_codigo":
        # em Primeiros passos pedir por texto não gera o código: ele sai do certificado de aluno
        texto = ("Em %s, cole a mensagem do seu certificado, inteira, no grupo da Liga ou no privado do Oráculo. O código de abertura "
                 "(começa com OS-) chega no seu privado. Se o Cogno responder no grupo com um link, toque nele e envie a mensagem pronta. "
                 "Junto com o código vem o convite do seu grupo ou o aviso de que você entrou na lista de espera. O convite é só para você: não repasse. "
                 "Ainda não tem o certificado? Faça o cadastro em "
                 "Entrar na Liga (https://sudoers-ai.github.io/#/entrar)." if d["id"] == "jornada_primeiros_passos"
                 else "Falta colar o código de abertura do Iniciante. Ele começa com OS- e chega no seu privado."
                 if any(n["estado"] != "sem_codigo" for n in niveis) else como_abre(d["id"]))
        if texto == NAO_ABRE:
            return {"acao": "primeiros", "nivel": "iniciante", "rotulo": "Ir para Primeiros passos", "texto": texto}
        return {"acao": "codigo", "nivel": "iniciante", "rotulo": "Colar o código de abertura",
                "texto": texto % d.get("titulo", d["id"]) if d["id"] == ORDEM_CURSOS[0][0] else texto}
    pendente = next((e for e in etapas if not e["extra"] and not e["certo_em"]), None)
    if pendente:
        return {"acao": "etapa", "id": pendente["id"], "rotulo": "Conferir a etapa %s" % pendente["id"],
                "roteiro": pendente.get("roteiro"),
                "texto": "Faça a etapa %s (%s) seguindo o roteiro. Quando terminar, clique em Conferir."
                         % (pendente["id"], pendente["titulo"])}
    confirmado = not nv["iniciante"]["a_confirmar"]
    seguinte = _abre_o_proximo(d["id"], confirmado)
    anterior = "Iniciante"
    for n in ("junior", "pleno", "senior"):
        itens = [c for c in chamados if c["nivel"] == n]
        if not itens:
            break
        if all(c["resolvido_em"] for c in itens):
            anterior = NOME[n]
            continue
        if n == "junior" and nv[n]["estado"] == "sem_codigo" and confirmado and seguinte:
            # o crédito já entrou: o caminho agora é o próximo curso, e o Júnior é extra
            prox = _curso_seguinte(d["id"])
            return {"acao": "certificado", "rotulo": "Ver o certificado",
                    "texto": "Você concluiu este curso. Para abrir o próximo, %s: em Certificados, clique em Copiar token e cole no grupo da "
                             "Liga ou no privado do Cogno. O código de abertura chega no seu privado: instale o curso e cole no Meu trabalho dele. O Júnior deste curso é extra: "
                             "o código dele vem na resposta da sua entrega." % prox[1]}
        if nv[n]["estado"] == "sem_codigo":
            return {"acao": "entregar", "nivel": n, "rotulo": "Entregar e pedir o código do %s" % NOME[n],
                    "texto": "Você terminou o %s. Entregue a chave no grupo da Liga ou no privado do Cogno: ele confere, "
                             "e o código de abertura do %s chega no seu privado.%s"
                             % (anterior, NOME[n], seguinte)}
        c = next((c for c in itens if c["estado"] in ("aberto", "pausado")), None) or next(c for c in itens if not c["resolvido_em"])
        continuar = c["estado"] in ("aberto", "pausado")
        return {"acao": "chamado", "id": c["id"], "rotulo": ("Continuar o chamado %s" if continuar else "Abrir o chamado %s") % c["id"],
                "texto": "%s pediu: %s%s" % (c["de"] or "A Liga", c["titulo"],
                                              ("" if c["titulo"].endswith((".", "!", "?")) else ".") + seguinte if seguinte else "")}
    if not chamados:
        return {"acao": "entregar", "rotulo": "Entregar o passo a passo",
                "texto": "Você terminou o passo a passo. Entregue a chave no grupo da Liga ou no privado do Cogno. Os chamados desta disciplina chegam em breve."}
    return {"acao": "entregar", "rotulo": "Entregar", "texto": "Você fez tudo o que está disponível. Entregue a chave no grupo da Liga ou no privado do Cogno." + seguinte}


def resumo(cat: Dict[str, Any], pasta_da: Callable[[str], Path], agora: Optional[dt.datetime] = None) -> Dict[str, Any]:
    """O saldo de todas as disciplinas com entrega que estao instaladas."""
    al = aluno()
    itens: List[Dict[str, Any]] = []
    paineis: List[Dict[str, Any]] = []
    if al:
        for d in cat["disciplinas"]:
            raiz = pasta_da(d["id"])
            if not d.get("avaliacao") or not raiz.is_dir():
                continue
            p = painel(d, raiz, agora)
            paineis.append(p)
            itens.append({"id": d["id"], "titulo": d["titulo"], "saldo": p["saldo"], "a_confirmar": p["a_confirmar"],
                          "maximo": p["maximo"], "atual": p["atual"],
                          "niveis": [{k: n[k] for k in ("nivel", "nome", "estado", "feitos", "total", "moedas", "a_confirmar")}
                                     for n in p["niveis"]],
                          "proximo": p["proximo"]})
    m = missoes()
    bs = (_ler().get("brasoes") or []) if al else []
    certs = certificados(cat, pasta_da, agora)
    jornadas = {t["insignia"]: t["disciplinas"] for t in cat.get("trilhas", []) if t.get("insignia")}
    concluidas = {c["disciplina"] for c in certs if c["estado"] == "emitido"}
    liga = _liga_publica(_ler() if al else {})
    lista = insignias(paineis, bs, m["feitas"] if al else None, jornadas, concluidas)
    borda, titulo = nivel_brasao(paineis, bs), _titulo_colado(bs)
    return {"aluno": al, "posto": posto(_ler().get("titulos") if al else None, lista, titulo), "disciplinas": itens, "total": sum(i["saldo"] for i in itens) + liga["saldo"], "liga": liga,
            "a_confirmar": sum(i["a_confirmar"] for i in itens), "missoes": m, "nivel_brasao": borda,
            # o nivel escrito ao lado do posto: o mais alto entre a borda e o titulo do Cogno (1 a 4; acima, o Senior)
            "nivel_titulo": max(borda, min(titulo, len(NIVEIS)) - 1),
            "resiliencia": resiliencia(bs), "pergaminho": pergaminho(bs),
            "insignias": lista, "certificados": certs}


# -------------------------------------------------------------------- certificados
# A trilha inteira certa e confirmada pelo Cogno vira um certificado. O token e unico (o aluno, a
# disciplina e o dia em que a trilha fechou) e se confere sozinho, com 16 bits de conferencia:
# CERT-<codigo de heroi>-<disciplina, dia e conferencia>. Quem recebe um certificado cola o token no
# chat do Cogno, que refaz a conta e acha o aluno pelo codigo de heroi. Tambem e contrato com o Cogno.
CERT_EPOCA = dt.date(2026, 1, 1)
# o titulo de Mestre dos Dados (o BRASAO- regra 25, so o Cogno entrega, quando o coordenador confirma as insignias
# dos 8 mandamentos) vira um certificado com o mesmo token, na "disciplina" reservada: os 20 bits ligados
MESTRE_ID = "mestre_dos_dados"
CERT_MESTRE = (1 << 20) - 1
INSIGNIA_MESTRE = 25
# A versao 2 do CERT- e o certificado de aluno e os titulos da Liga, com o mesmo texto da versao 1. No lugar da
# disciplina, o campo de 20 bits e titulo(5) | faixa de idade(3) | reservado(12, sempre 0). O primeiro, Recruta,
# sai do cadastro no site da Jornada, feito no navegador (app.js); so o Cogno sobe o titulo.
TITULOS = ("Recruta", "Iniciante", "Júnior", "Pleno", "Sênior", "Mestre da jornada", "Mestre dos Dados")
FAIXAS = ("não informada", "até 12 anos", "13 a 17 anos", "18 a 24 anos", "25 a 34 anos", "35 a 44 anos",
          "45 a 59 anos", "60 anos ou mais")


def titulo_do_codigo(valor: int) -> int:
    """O titulo (1 a 6, indice em TITULOS) que um BRASAO- decisao carrega, ou 0 se o valor nao e de titulo."""
    n = valor - VALOR_TITULO
    return n if 0 < n < len(TITULOS) else 0


def nome_do_titulo(titulo: int) -> str:
    """Como o aluno le o titulo: de Iniciante a Senior, ele e «Aspirante …»."""
    return ("Aspirante " if 1 <= titulo <= 4 else "") + TITULOS[titulo]


def _titulo_colado(brasoes: List[Dict[str, Any]]) -> int:
    """O titulo mais alto que o Cogno mandou e que vale na tela. O de Mestre dos Dados fica de fora: o posto e o
    certificado de Mestre sao so da insignia INSIGNIA_MESTRE."""
    vindos = (titulo_do_codigo(b["valor"]) for b in brasoes if b["tipo"] == 2)
    return max((t for t in vindos if t and TITULOS[t] != "Mestre dos Dados"), default=0)


def _token_cert(email: str, versao: int, campo: int, dia: str) -> str:
    """CERT-<codigo de heroi>-<versao, campo, dia e conferencia>: n = heroi(30) | versao(3) | campo(20) | dia(14)."""
    heroi = codigo_email(email)
    b = _Bits()
    b.por(heroi, 30)
    b.por(versao, 3)
    b.por(campo, 20)
    b.por(max(0, (dt.date.fromisoformat(dia[:10]) - CERT_EPOCA).days), 14)
    corpo = _b32(((b.n & ((1 << 37) - 1)) << 16) | _crc("CERT", b.n, b.tam), 53)
    return "CERT-%s-%s-%s-%s" % (_b32(heroi, 30), corpo[:4], corpo[4:8], corpo[8:])


def token_certificado(email: str, disciplina: str, dia: str) -> str:
    return _token_cert(email, 1, CERT_MESTRE if disciplina == MESTRE_ID else codigo_disciplina(disciplina), dia)


def token_aluno(email: str, titulo: int, faixa: int, dia: str) -> str:
    """O CERT- versao 2: o certificado de aluno (titulo 0, Recruta) ou um titulo da Liga, com a faixa de idade."""
    if not (0 <= titulo < len(TITULOS) and 0 <= faixa < len(FAIXAS)):
        raise ValueError("titulo ou faixa fora da lista: %r, %r" % (titulo, faixa))
    return _token_cert(email, 2, (titulo << 15) | (faixa << 12), dia)


def ler_certificado(texto: Any) -> Dict[str, Any]:
    """O token de um certificado, lido de volta: o codigo de heroi e o dia, com a disciplina (versao 1, tipo
    disciplina) ou o titulo e a faixa de idade (versao 2, tipo titulo)."""
    t = re.sub(r"[\s\-_.]", "", str(texto or "")).upper()
    t = (t[4:] if t.startswith("CERT") else t).translate(str.maketrans("OIL", "011"))
    try:
        if len(t) != 17:
            raise ValueError("tamanho")
        heroi, total = _de_b32(t[:6], 30), _de_b32(t[6:], 53)
    except ValueError:
        raise Recusa("Isso não parece um token de certificado: ele começa com CERT- e tem 17 letras e números depois.")
    resto, crc = total >> 16, total & 0xFFFF
    if _crc("CERT", (heroi << 37) | resto, 67) != crc:
        raise Recusa("Este token não confere: alguma letra foi trocada ou cortada.")
    versao, campo = resto >> 34, (resto >> 14) & 0xFFFFF
    lido = {"heroi": "LIGA-" + _b32(heroi, 30), "dia": (CERT_EPOCA + dt.timedelta(days=resto & 0x3FFF)).isoformat()}
    if versao == 1:
        return dict(lido, tipo="disciplina", disciplina=campo, mestre=campo == CERT_MESTRE)
    titulo, faixa = campo >> 15, (campo >> 12) & 7
    if versao != 2 or titulo >= len(TITULOS) or campo & 0xFFF:
        raise Recusa("Este token é de uma versão mais nova do app. Atualize a Jornada (jornada atualizar).")
    return dict(lido, tipo="titulo", titulo=titulo, nome_titulo=TITULOS[titulo], faixa=faixa)


def certificados(cat: Dict[str, Any], pasta_da: Callable[[str], Path], agora: Optional[dt.datetime] = None) -> List[Dict[str, Any]]:
    """Um por disciplina com etapa feita: em andamento, a confirmar (trilha inteira, falta o Cogno) ou
    emitido (com o token). Vale tambem para a disciplina que o aluno ja tirou da maquina."""
    al = aluno()
    if not al:
        return []
    guardadas = _ler()["disciplinas"]
    saida: List[Dict[str, Any]] = []
    for d in cat["disciplinas"]:
        if not (d.get("avaliacao") or {}).get("etapas") or d["id"] not in guardadas:
            continue
        p = painel(d, pasta_da(d["id"]), agora)
        ini = p["niveis"][0]
        if not ini["feitos"]:
            continue
        completa = ini["feitos"] >= ini["total"]
        dia = max(e["certo_em"] for e in p["etapas"] if e["certo_em"] and not e["extra"])[:10] if completa else None
        estado = "emitido" if completa and _nivel_confirmado(ini) else "a_confirmar" if completa else "andamento"
        saida.append({"disciplina": d["id"], "titulo": d.get("titulo", d["id"]), "etapas": ini["total"],
                      "feitas": ini["feitos"], "estado": estado, "dia": dia,
                      "token": token_certificado(al["email"], d["id"], dia) if estado == "emitido" else None})
    # o titulo de Mestre dos Dados vem primeiro: o dia e o dia em que o codigo do Cogno foi colado
    mestre = next((b for b in _ler().get("brasoes") or [] if b["tipo"] == 1 and b["valor"] == INSIGNIA_MESTRE), None)
    if mestre:
        dia = mestre["colado_em"][:10]
        saida.insert(0, {"disciplina": MESTRE_ID, "titulo": "Mestre dos Dados", "etapas": 0, "feitas": 0, "estado": "emitido",
                         "dia": dia, "mestre": True, "token": token_certificado(al["email"], MESTRE_ID, dia)})
    return saida


# -------------------------------------------------------------------- missoes da liga
# Desafios fora das disciplinas: ver a saga, ler os capitulos, seguir o canal. O app nao
# consegue conferir um like ou uma inscricao, entao valem pontos de heroi: nao sao moedas,
# nao entram no saldo nem na troca. A lista vai na chave, para o Cogno perguntar no chat.
MISSOES = {
    "ep0": 10, "ep1": 10, "ep2": 10, "bit1": 10,
    "hb1": 10, "hb2": 10, "hb3": 10, "hb4": 10, "hb5": 10, "hb6": 10, "hb7": 10, "hb8": 10,
    **{"hl%d" % n: 10 for n in range(1, 12)},
    "ler1": 20, "ler2": 20, "ler3": 20, "ler4": 20, "ler5": 20,
    "inscrever": 30, "curtir": 10, "comentar": 30, "compartilhar": 30,
}


def missoes() -> Dict[str, Any]:
    dados = _ler()
    feitas = [k for k in (dados.get("missoes") or {}) if k in MISSOES]
    al = dados.get("aluno")
    return {"feitas": sorted(feitas), "pontos": sum(MISSOES[k] for k in feitas), "maximo": sum(MISSOES.values()),
            "codigo": codigo_heroi(al["email"]) if al else None}


def cumprir_missao(m: Any, agora: Optional[dt.datetime] = None) -> Dict[str, Any]:
    if m not in MISSOES:
        raise Recusa("Missão desconhecida.")
    with _trava:
        dados = _ler()
        feitas = dados.setdefault("missoes", {})
        nova = m not in feitas
        if nova:
            feitas[m] = _iso(agora or _agora())
            _gravar(dados)
    r = missoes()
    r.update(nova=nova, ganhou=MISSOES[m] if nova else 0)
    return r


# -------------------------------------------------------------------- chave
# A chave de entrega LIGA2: curta, para colar no grupo. So numeros e datas do trabalho;
# nome, e-mail e horas exatas ficam na maquina. O formato esta escrito igual no Cogno:
#   versao 4 | heroi 30 | disciplina 20 | n etapas 5 | conferencia 8 | base 15 (dias desde EPOCA)
#   | por nivel i, j, p, s: 1 + [numero do codigo 24]
#   | por etapa, na ordem do catalogo: 1 + [dia 9]
#   | por chamado j1..s3: 2 (0 nao aberto, 1 aberto, 2 resolvido) + [se resolvido: dia 9, dicas 2, minutos 12]
#   | indicado: 1 + [30] | brasao: emblema 3, cor 3 | CRC-16
# Os dias contam a partir da base, o dia mais antigo entre as datas da chave. Os minutos sao
# arredondados para cima: o app compara segundos <= 60 * previsto, e assim a conta fecha igual.
def conferencia_etapas(ids: List[str]) -> int:
    return hashlib.sha256(("liga2:etapas:" + ",".join(ids)).encode("utf-8")).digest()[0]


def _em_grupos(texto: str) -> str:
    tipo, _, corpo = texto.partition("-")
    return tipo + "-" + "-".join(corpo[i:i + 5] for i in range(0, len(corpo), 5))


def chave(d: Dict[str, Any], raiz: Path, agora: Optional[dt.datetime] = None) -> Dict[str, Any]:
    """A chave de entrega: o que o Cogno precisa para refazer as moedas, num texto curto."""
    agora = agora or _agora()
    p = painel(d, raiz, agora)
    al = p["aluno"]
    if not al:
        raise Recusa("Faça o seu cadastro antes de entregar.")
    x = _ler()["disciplinas"].get(d["id"]) or {}
    ids = [e["id"] for e in p["etapas"]]
    if len(ids) > 31:
        raise Recusa("Esta disciplina tem etapas demais para a chave. Avise o professor.")
    dias = [dia_numero(e["certo_em"][:10]) for e in p["etapas"] if e["certo_em"]]
    dias += [dia_numero(c["resolvido_em"][:10]) for c in p["chamados"] if c["resolvido_em"]]
    base = min(dias) if dias else dia_numero(_iso(agora)[:10])
    if dias and max(dias) - base > 511:
        raise Recusa("O seu trabalho nesta disciplina passa de 511 dias entre a primeira e a última data, e a chave "
                     "não comporta. Fale com o professor.")
    b = _Bits()
    b.por(1, 4)
    b.por(codigo_email(al["email"]), 30)
    b.por(codigo_disciplina(d["id"]), 20)
    b.por(len(ids), 5)
    b.por(conferencia_etapas(ids), 8)
    b.por(base, 15)
    for n in NIVEIS:
        cod = x.get("codigos", {}).get(n)
        b.por(1 if cod else 0, 1)
        if cod:
            b.por(int(cod["numero"]), 24)
    for e in p["etapas"]:
        b.por(1 if e["certo_em"] else 0, 1)
        if e["certo_em"]:
            b.por(dia_numero(e["certo_em"][:10]) - base, 9)
    chs = {c["id"]: c for c in p["chamados"]}
    for c in CHAMADOS:
        ch = chs.get(c)
        estado = 0 if not ch or not ch["aberto_em"] else 2 if ch["resolvido_em"] else 1
        b.por(estado, 2)
        if estado == 2:
            b.por(dia_numero(ch["resolvido_em"][:10]) - base, 9)
            b.por(min(DICAS, int(ch.get("dicas_contam", ch["dicas"]))), 2)
            b.por(min(4095, -(-int(ch["segundos"]) // 60)), 12)
    ind = al.get("indicado")
    b.por(1 if ind else 0, 1)
    if ind:
        b.por(_de_b32(ind[5:], 30), 30)
    br = al.get("brasao") or {}
    b.por(int(br.get("emblema") or 0), 3)
    b.por(int(br.get("cor") or 0), 3)
    return {"chave": _em_grupos(_texto("LIGA2", b)), "painel": p}


def ler_chave(texto: str) -> Dict[str, Any]:
    """A chave LIGA2 de volta em campos (para os testes e como referencia para o Cogno)."""
    t = re.sub(r"[\s\-_.]", "", str(texto or "")).upper()
    if not t.startswith("LIGA2"):
        raise Recusa("Isso não parece uma chave de entrega. Ela começa com LIGA2-.")
    corpo = t[5:].translate(str.maketrans("OIL", "011"))
    try:
        total = 0
        for ch in corpo:
            total = total * 32 + _ALFABETO.index(ch)
        ler = _Leitor(total, 5 * len(corpo))
        v: Dict[str, Any] = {"versao": ler.tirar(4)}
        if v["versao"] != 1:
            raise Recusa("Esta chave é de uma versão mais nova do app.")
        v["heroi"] = "LIGA-" + _b32(ler.tirar(30), 30)
        v["disciplina"] = ler.tirar(20)
        n = ler.tirar(5)
        v["conferencia"] = ler.tirar(8)
        base = ler.tirar(15)
        dia = lambda k: (EPOCA + dt.timedelta(days=base + k)).isoformat()  # noqa: E731
        v["base"] = dia(0)
        v["codigos"] = {}
        for nv in NIVEIS:
            v["codigos"][nv] = ler.tirar(24) if ler.tirar(1) else None
        v["etapas"] = [dia(ler.tirar(9)) if ler.tirar(1) else None for _ in range(n)]
        v["chamados"] = {}
        for c in CHAMADOS:
            estado = ler.tirar(2)
            item: Dict[str, Any] = {"estado": ("novo", "aberto", "resolvido", "?")[estado]}
            if estado == 2:
                item.update(dia=dia(ler.tirar(9)), dicas=ler.tirar(2), minutos=ler.tirar(12))
            v["chamados"][c] = item
        v["indicado"] = "LIGA-" + _b32(ler.tirar(30), 30) if ler.tirar(1) else None
        v["brasao"] = {"emblema": ler.tirar(3), "cor": ler.tirar(3)}
        crc = ler.tirar(16)
        sobra = ler.resto
        if sobra >= 5 or total & ((1 << sobra) - 1):
            raise ValueError("sobra")
        bits = 5 * len(corpo) - sobra - 16
        if _crc("LIGA2", total >> (sobra + 16), bits) != crc:
            raise ValueError("crc")
    except ValueError:
        raise Recusa("A chave está incompleta. Copie de novo pelo botão Copiar, no app.")
    return v


# ---------------------------------------------------------------- insignias
# Ate o Cogno mandar os brasoes (BRASAO-), o app calcula uma versao dificil, com o que ja guarda:
# nada acende antes de o Cogno confirmar o nivel (o credito de trabalho colado cobre o que foi feito).
# As das redes so o Cogno entrega: o aluno comenta com o seu # de heroi e o Cogno confere.
# (id no app, nome, como ganhar, grupo, numero no BRASAO-). Os numeros sao contrato com o Cogno.
# A insignia Bilingue: ler um artigo em ingles e conversar sobre ele com o Cogno, em ingles. So a insignia, sem tokens
# (como toda insignia de regra: o Cogno entrega um BRASAO- com este numero). PROVISORIA: o Cogno ainda vai fechar o numero
# e o nome. Para trocar, mude aqui (id, nome, numero) e a arte em ICONE_INSIGNIA.bilingue, no app.js; no site ela nasce
# sozinha desta linha. (id, nome, como, grupo, numero)
BILINGUE = ("bilingue", "🇬🇧 Bilíngue",
            "Leu um artigo em inglês e conversou sobre ele com o Cogno, em inglês. Só a insígnia: ela não rende tokens de conhecimento.",
            "missoes", 33)
# O interruptor da Bilingue: enquanto for False, a insignia aparece como "Em breve" (sem pedido de codigo) e o site a mostra
# como ainda nao ganha. Quando o Cogno abrir o desafio, mude para True: nao ha mais nada para ligar.
BILINGUE_ABERTA = False
# O interruptor do capitulo 5 do Mapa («O final — e agora?», onde mora A Linhagem): o unico lugar. Enquanto for False,
# o cartao aparece trancado para todos (Cronologia e Mapa, no app e no site) e ninguem abre; a pagina e os dados
# (linhagem.json) nao saem do servidor nem entram no site. Ligado, abre so para quem tem o titulo TITULO_LINHAGEM.
CAPITULO5_ABERTO = False
# O titulo de quem concluiu tudo com bravura (rara): a unica regra de acesso ao capitulo 5. Ninguem o tem hoje: ele ainda
# nao esta no contrato com o Cogno (TITULOS, CERT-, BRASAO-), que se combina depois. Ate la, vale o que estiver em "titulos"
# no estado do aluno (so a ligacao com o Cogno vai escrever la).
TITULO_LINHAGEM = "Guardião da Linhagem"
INSIGNIAS = (
    ("recruta", "Recruta", "Entrou na Liga e assistiu aos 3 episódios de A Guerra dos Dados.", "missoes", 0),
    ("guardiao", "Guardião do Pergaminho", "Leu O Pergaminho Sagrado dos Dados e os capítulos 1 a 4 de O Despertar do Bit e acertou a pergunta do Cogno sobre a saga.",
     "missoes", 9),
    # a etapa do catalogo com "insignia": em Primeiros passos, instalar a Jornada com os proprios comandos
    ("base_propria", "Base própria", "Instalou a Jornada na própria máquina, com os próprios comandos: a etapa 1 de Primeiros passos, conferida.",
     "missoes", 27),
    BILINGUE,
    ("treino", "Treino completo", "Fez o passo a passo inteiro de uma disciplina, confirmado pelo Cogno.", "resiliencia", 1),
    ("humildade", "Humildade", "Começou do zero: fez o passo a passo inteiro de SQL do zero e de Python do zero, confirmado pelo Cogno.",
     "resiliencia", 19),
    ("sozinho", "Por conta própria", "Fechou um nível inteiro sem pedir nenhuma dica.", "resiliencia", 2),
    ("maratona", "Maratona", "Passou do dobro do tempo previsto num chamado e não largou até resolver.", "resiliencia", 3),
    ("recuperacao", "Recuperação", "O prazo de um nível passou, e mesmo assim fechou o nível inteiro.", "resiliencia", 4),
    ("constancia", "Constância", "Acertou etapas ou resolveu chamados em 10 dias diferentes.", "resiliencia", 5),
    ("reconhecido", "Reconhecido", "Acertou a pergunta do Cogno em 3 níveis.", "resiliencia", 6),
    ("mestre", "Disciplina dominada", "Fechou os 4 níveis de uma disciplina.", "resiliencia", 10),
    ("youtube", "YouTube", "Inscreva-se no canal da Liga e comente num episódio com o seu #.", "redes", 11),
    ("medium", "Medium", "Siga a Liga no Medium e comente num capítulo com o seu #.", "redes", 12),
    ("linkedin", "LinkedIn", "Siga a Liga no LinkedIn e comente num post com o seu #.", "redes", 13),
    ("x", "X", "Siga a Liga no X e responda a um post com o seu #.", "redes", 14),
    ("facebook", "Facebook", "Siga a Liga no Facebook e comente num post com o seu #.", "redes", 15),
    ("instagram", "Instagram", "Siga a Liga no Instagram e comente num post com o seu #.", "redes", 16),
    ("tiktok", "TikTok", "Siga a Liga no TikTok e comente num vídeo com o seu #.", "redes", 17),
    ("github", "GitHub", "Siga a Liga no GitHub, dê uma ⭐ no jornada_app e ponha o seu # na bio do seu perfil.", "redes", 28),
    # o badge de cada jornada de carreira (no catalogo, a trilha com "insignia"): o passo a passo de todas as
    # disciplinas da jornada fechado e confirmado pelo Cogno. Enquanto uma delas vier em breve, ninguem ganha.
    ("data_engineer", "Data Engineer", "Concluiu a Jornada Data Engineer: o passo a passo de todas as disciplinas dela, confirmado pelo Cogno.",
     "jornadas", 20),
    ("analytics_engineer", "Analytics Engineer", "Concluiu a Jornada Analytics Engineer: o passo a passo de todas as disciplinas dela, confirmado pelo Cogno.",
     "jornadas", 21),
    ("data_analyst", "Data Analyst", "Concluiu a Jornada Data Analyst: o passo a passo de todas as disciplinas dela, confirmado pelo Cogno.",
     "jornadas", 22),
    ("data_scientist", "Data Scientist", "Concluiu a Jornada Data Scientist: o passo a passo de todas as disciplinas dela, confirmado pelo Cogno.",
     "jornadas", 23),
    ("machine_learning", "Machine Learning", "Concluiu a Jornada Machine Learning: o passo a passo de todas as disciplinas dela, confirmado pelo Cogno.",
     "jornadas", 24),
    # 25 e o Mestre dos Dados (_SO_COGNO)
    ("dbre", "DBRE", "Concluiu a Jornada DBRE: o passo a passo de todas as disciplinas dela, confirmado pelo Cogno.",
     "jornadas", 26),
)
# so aparecem quando o Cogno entrega
_SO_COGNO = {
    7: ("segunda", "Segunda chance", "Acertou a pergunta do Cogno na segunda tentativa."),
    8: ("recrutador", "Recrutador", "Um colega que você indicou entregou a primeira chave."),
    # o primeiro mandamento e selado: um segredo, sem tarefa escrita; o app mostra fechado ate chegar
    18: ("segredo", "Mandamento 1", "O primeiro mandamento do Guardião. O segredo continua guardado."),
    # o titulo mais alto da Liga: tambem vira certificado (certificados)
    25: ("mestre_dados", "Mestre dos Dados", "O título mais alto da Liga: as insígnias dos 8 mandamentos do Guardião, confirmadas pelo Cogno."),
}
# O Pergaminho Sagrado: o BRASAO- tipo regra com valor 29 a 32 e um fragmento (1 a 4), contrato com o Cogno. Nao e
# insignia (fora da lista e da contagem) e nao da moedas: so acende o mural da sala A lenda. (valor, nome; "" = sem nome)
PERGAMINHO = ((29, "Os Sete Selos"), (30, ""), (31, ""), (32, ""))
_FRAGMENTO = {num: (k + 1, nome) for k, (num, nome) in enumerate(PERGAMINHO)}
_NOME_INSIGNIA = {num: (i, nome) for i, nome, _, _, num in INSIGNIAS}
_NOME_INSIGNIA.update({k: v[:2] for k, v in _SO_COGNO.items()})
DIAS_CONSTANCIA = 10
# a Humildade: quem fecha o passo a passo das duas disciplinas do zero (começou do zero)
DO_ZERO = ("jornada_sql_do_zero", "jornada_python_do_zero")


def _nivel_confirmado(n: Dict[str, Any]) -> bool:
    """O Cogno ja confirmou o que foi feito no nivel: tem trabalho, e nada falta confirmar."""
    return n["calculado"] > 0 and n["a_confirmar"] == 0


def tem_titulo(titulo: str) -> bool:
    """O aluno cadastrado tem este titulo da Liga? (a lista "titulos" do estado dele; nada a escreve ainda)"""
    return bool(aluno()) and titulo in (_ler().get("titulos") or [])


POSTO_PADRAO = "Aspirante"


def posto(titulos: Optional[List[str]], insignias: Optional[List[Dict[str, Any]]], titulo_colado: int = 0) -> str:
    """O rotulo antes do nivel («<posto> · Júnior»), num lugar so: o titulo mais alto que o aluno tem. «Guardião da Linhagem»
    (TITULO_LINHAGEM, hoje ninguem), depois «Mestre dos Dados» (a insignia INSIGNIA_MESTRE, a de id mestre_dados, ganha), depois «Mestre da jornada» (o titulo 5 do Cogno), senao «Aspirante»."""
    if TITULO_LINHAGEM in (titulos or []):
        return TITULO_LINHAGEM
    if any(i.get("id") == "mestre_dados" and i.get("ganhou") for i in insignias or []):
        return "Mestre dos Dados"
    if titulo_colado and TITULOS[titulo_colado] == "Mestre da jornada":
        return TITULOS[titulo_colado]
    return POSTO_PADRAO


def linhagem_liberada() -> bool:
    """A pagina do capitulo 5 abre? So com CAPITULO5_ABERTO ligado e para quem tem o TITULO_LINHAGEM."""
    return CAPITULO5_ABERTO and tem_titulo(TITULO_LINHAGEM)


def linhagem_dados() -> Dict[str, Any]:
    """A estrutura das 5 Eras (jornada/linhagem.json): so sai para quem pode abrir (servidor e site conferem antes)."""
    return json.loads(caminhos.LINHAGEM.read_text(encoding="utf-8"))


def nivel_brasao(paineis: List[Dict[str, Any]], brasoes: Optional[List[Dict[str, Any]]] = None) -> int:
    """A borda do brasao: o nivel mais alto (Junior 1, Pleno 2, Senior 3) fechado e confirmado, em qualquer
    disciplina, ou a borda que o Cogno mandou."""
    calculado = max((i for p in paineis for i, n in enumerate(p["niveis"])
                     if i and n["estado"] == "feito" and _nivel_confirmado(n)), default=0)
    return max([calculado] + [b["nivel"] for b in brasoes or [] if b["tipo"] == 3])


def resiliencia(brasoes: List[Dict[str, Any]]) -> int:
    """Pontos de resiliencia: o Cogno manda o total de cada disciplina; vale o maior de cada uma."""
    por: Dict[int, int] = {}
    for b in brasoes:
        if b["tipo"] == 0:
            por[b["disciplina"]] = max(por.get(b["disciplina"], 0), b["valor"])
    return sum(por.values())


def pergaminho(brasoes: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Os 4 fragmentos do Pergaminho: revelado quando o Cogno mandou o BRASAO- regra do fragmento."""
    vindos = {b["valor"] for b in brasoes or [] if b["tipo"] == 1}
    return [{"fragmento": k + 1, "nome": nome, "revelado": num in vindos} for k, (num, nome) in enumerate(PERGAMINHO)]


def insignias(paineis: List[Dict[str, Any]], brasoes: Optional[List[Dict[str, Any]]] = None,
              missoes_feitas: Optional[List[str]] = None, jornadas: Optional[Dict[str, List[str]]] = None,
              concluidas: Optional[set] = None) -> List[Dict[str, Any]]:
    ganhou = set()
    # a Recruta e a porta de entrada: quem entrou na Liga e atendeu ao chamado (os episodios da saga)
    if missoes_feitas is not None and all(m in missoes_feitas for m in ("ep0", "ep1", "ep2")):
        ganhou.add("recruta")
    dias, perguntas, treinos = set(), set(), set()
    for p in paineis:
        # a etapa que da insignia (no catalogo, "insignia"): vale quando conferida
        ganhou.update(e["insignia"] for e in p["etapas"] if e.get("insignia") and e.get("certo_em"))
        nv = {n["nivel"]: n for n in p["niveis"]}
        ok = {n: _nivel_confirmado(nv[n]) for n in NIVEIS}
        itens = {"iniciante": p["etapas"]}
        itens.update({n: [c for c in p["chamados"] if c["nivel"] == n] for n in NIVEIS[1:]})
        data = {n: (lambda i, n=n: i.get("certo_em") if n == "iniciante" else i.get("resolvido_em")) for n in NIVEIS}
        for n in NIVEIS:
            if not ok[n]:
                continue
            feitos = [i for i in itens[n] if data[n](i)]
            dias.update(data[n](i)[:10] for i in feitos)
            fechado = nv[n]["estado"] == "feito"
            if n == "iniciante":
                if fechado:
                    ganhou.add("treino")
                    treinos.add(p["disciplina"])
            else:
                if any(c["previsto"] and c["segundos"] > 2 * c["previsto"] for c in feitos):
                    ganhou.add("maratona")
                if fechado and all(int(c.get("dicas_contam", c["dicas"])) == 0 for c in itens[n]):
                    ganhou.add("sozinho")
            if fechado and nv[n]["prazo"] and any(data[n](i)[:10] > nv[n]["prazo"] for i in feitos):
                ganhou.add("recuperacao")
        perguntas.update((p["disciplina"], c["nivel"]) for c in p["creditos"] if c["classe"] == "pergunta")
        if p["chamados"] and all(nv[n]["estado"] == "feito" and ok[n] for n in NIVEIS):
            ganhou.add("mestre")
    if len(dias) >= DIAS_CONSTANCIA:
        ganhou.add("constancia")
    if all(d in treinos for d in DO_ZERO):
        ganhou.add("humildade")
    if len(perguntas) >= 3:
        ganhou.add("reconhecido")
    # o badge da jornada: todas as disciplinas dela com o passo a passo fechado e confirmado (o certificado emitido)
    for ins, ids in (jornadas or {}).items():
        if ids and all(d in (concluidas or set()) for d in ids):
            ganhou.add(ins)
    cogno: Dict[int, Dict[str, Any]] = {}
    for b in brasoes or []:
        if b["tipo"] == 1 and b["valor"] not in _FRAGMENTO:
            cogno.setdefault(b["valor"], b)
    lista = []
    for i, nome, como, grupo, num in INSIGNIAS:
        b = cogno.pop(num, None)
        lista.append({"id": i, "nome": nome, "como": como, "grupo": grupo, "ganhou": i in ganhou or b is not None,
                      "frase": (b or {}).get("frase")})
        if i == BILINGUE[0] and not BILINGUE_ABERTA:
            lista[-1]["em_breve"] = True
    for num, b in sorted(cogno.items()):
        i, nome, como = _SO_COGNO.get(num, ("nova", "Insígnia nova", "Atualize a Jornada (jornada atualizar) para ver o nome."))
        lista.append({"id": i, "nome": nome, "como": como, "grupo": "resiliencia", "ganhou": True, "frase": b.get("frase")})
    for b in brasoes or []:
        # os valores reservados (codigo de Heroi e titulo) nao sao insignia de professor
        if b["tipo"] == 2 and b["valor"] != VALOR_HEROI and not titulo_do_codigo(b["valor"]):
            lista.append({"id": "decisao", "nome": MOTIVOS[b["valor"]] if b["valor"] < len(MOTIVOS) else "Insígnia de professor",
                          "como": "Rara por natureza: professores de disciplinas diferentes indicaram você.", "grupo": "professor", "ganhou": True, "frase": b.get("frase")})
    return lista
