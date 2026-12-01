"""Ponto de entrada do comando `jornada`.

Rodar por caminho (e nao com `python3 -m`) deixa a pasta atual do aluno fora da
busca de modulos: um queue.py ou socket.py dele nao e carregado no lugar do certo.
"""
import sys

from jornada.cli import main

if __name__ == "__main__":
    sys.exit(main())
