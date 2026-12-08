#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
readme_imagens.py — confere as imagens do README e evita subir imagem quebrada.

  checar            [README.md]          lista cada imagem referenciada (OK / FALTA / COMENTADO)
  comentar-ausentes [README.md]          comenta os blocos cuja imagem ainda não existe
  restaurar         [README.md] [--todos] reativa os blocos comentados (só os que já têm
                                          todas as imagens; com --todos, reativa tudo)

Como funciona: um "bloco" é um <details>...</details> ou um <p align="center"><img
src="docs/images/...">...</p> que referencia arquivos em docs/images/. Comentar um bloco
é reversível: ele é envolvido por
    <!-- IMG-PENDENTE:BEGIN (imagens ausentes: ...)
    ...bloco original...
    IMG-PENDENTE:END -->
e `restaurar` devolve o texto byte a byte. Caminhos são resolvidos a partir da pasta do README.
Só usa a biblioteca padrão do Python 3.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

BEGIN = "<!-- IMG-PENDENTE:BEGIN"
END = "IMG-PENDENTE:END -->"

RE_IMG = re.compile(r"""(?:src=["']|\]\()(docs/images/[^"')\s]+)""")
RE_TUDO = re.compile(
    r"(?s)(?P<com><!-- IMG-PENDENTE:BEGIN[^\n]*\n.*?\nIMG-PENDENTE:END -->)"
    r"|(?P<bloco><details>.*?</details>|<p align=\"center\">\s*<img src=\"docs/images/[^\"]+\".*?</p>)"
)
RE_COM = re.compile(r"(?s)<!-- IMG-PENDENTE:BEGIN[^\n]*\n(.*?)\nIMG-PENDENTE:END -->")


def refs(texto: str) -> list[str]:
    vistos: list[str] = []
    for r in RE_IMG.findall(texto):
        if r not in vistos:
            vistos.append(r)
    return vistos


def existe(base: Path, rel: str) -> bool:
    return (base / rel).is_file()


def comentar(texto: str, base: Path) -> tuple[str, int]:
    n = 0

    def troca(m: re.Match) -> str:
        nonlocal n
        if m.group("com"):
            return m.group(0)
        bloco = m.group("bloco")
        faltam = [r for r in refs(bloco) if not existe(base, r)]
        if not faltam:
            return bloco
        if "-->" in bloco:
            sys.exit("ERRO: um bloco contém '-->' e não pode ser comentado com segurança.")
        n += 1
        return f"{BEGIN} (imagens ausentes: {', '.join(faltam)})\n{bloco}\n{END}"

    return RE_TUDO.sub(troca, texto), n


def restaurar(texto: str, base: Path, todos: bool) -> tuple[str, int]:
    n = 0

    def troca(m: re.Match) -> str:
        nonlocal n
        interno = m.group(1)
        if todos or all(existe(base, r) for r in refs(interno)):
            n += 1
            return interno
        return m.group(0)

    return RE_COM.sub(troca, texto), n


def checar(texto: str, base: Path) -> int:
    comentados = [m.span() for m in RE_COM.finditer(texto)]
    em_comentario = lambda pos: any(a <= pos < b for a, b in comentados)  # noqa: E731
    pos_ref = {}
    for m in RE_IMG.finditer(texto):
        pos_ref.setdefault(m.group(1), m.start())
    ok = faltam = coment = 0
    for rel, pos in pos_ref.items():
        if existe(base, rel):
            ok += 1
            print(f"  OK         {rel}")
        elif em_comentario(pos):
            coment += 1
            print(f"  COMENTADO  {rel}   (ausente; bloco comentado no README)")
        else:
            faltam += 1
            print(f"  FALTA      {rel}")
    print(f"\n{len(pos_ref)} imagens referenciadas: {ok} ok, {faltam} faltando, {coment} ausentes já comentadas.")
    if faltam:
        print("Há imagens que vão aparecer quebradas no GitHub. "
              "Adicione os arquivos ou rode: python3 scripts/readme_imagens.py comentar-ausentes")
    return 1 if faltam else 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"checar", "comentar-ausentes", "restaurar"}:
        print(__doc__)
        return 2
    cmd = argv[0]
    resto = [x for x in argv[1:] if not x.startswith("--")]
    readme = Path(resto[0] if resto else "README.md")
    if not readme.is_file():
        print(f"ERRO: {readme} não encontrado (rode na raiz do repositório ou informe o caminho).")
        return 2
    base = readme.resolve().parent
    texto = readme.read_text(encoding="utf-8")
    if cmd == "checar":
        return checar(texto, base)
    if cmd == "comentar-ausentes":
        novo, n = comentar(texto, base)
        if n:
            readme.write_text(novo, encoding="utf-8")
        print(f"{n} bloco(s) comentado(s) em {readme}." if n else "Nenhum bloco precisou ser comentado.")
        return 0
    novo, n = restaurar(texto, base, "--todos" in argv)
    if n:
        readme.write_text(novo, encoding="utf-8")
    print(f"{n} bloco(s) restaurado(s) em {readme}." if n else "Nada para restaurar.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
