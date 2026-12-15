#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
workflow_publico.py — prepara e confere um export do n8n para repositório PÚBLICO.

  sanitizar  ENTRADA.json SAIDA.json [--sem-vinculos] [--forcar]
      Troca identificadores privados por placeholders (REPLACE_WITH_...) sem mexer
      na lógica do workflow. Recusa gravar se sobrar valor privado ou padrão suspeito.
      --sem-vinculos remove também os blocos "credentials" (nome do tipo e da credencial).

  verificar  ARQUIVO.json [--original CRU.json] [--tambem ARQ ...] [--sem-contrato]
      1) Privacidade: nada do seu ambiente no arquivo (com --original, nenhum valor
         privado do export cru aparece em ARQUIVO nem nos arquivos de --tambem).
      2) Estrutura: nós e conexões coerentes.
      3) Contrato: os valores que o README da v2 afirma (Wait, retry, temperatura...).
         Edite o dicionário CONTRATO abaixo se algum valor mudar de propósito.

Placeholders aceitos na verificação: REPLACE_WITH_* (gerados por este script) ou qualquer
valor que contenha "PLACEHOLDER" (ex.: GOOGLE_SHEET_ID_PLACEHOLDER).
Nunca imprime valores privados: apenas categoria, quantidade e uma máscara.
Só usa a biblioteca padrão do Python 3.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

PH_DOC = "REPLACE_WITH_YOUR_SPREADSHEET_ID"
PH_GID = "REPLACE_WITH_YOUR_SHEET_GID"
PH_CRED = "REPLACE_WITH_YOUR_CREDENTIAL_ID"
RLC_PRIVADOS = {"documentId": PH_DOC, "sheetName": PH_GID}

# Campos de topo que identificam a sua instância/conta e não fazem falta ao importar.
TOPO_REMOVER = (
    "id", "versionId", "activeVersionId", "shared", "homeProject", "createdAt",
    "updatedAt", "triggerCount", "staticData", "isArchived", "scopes", "parentFolder",
)

SUSPEITOS = {
    "e-mail": re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}"),
    "URL do Google Docs/Drive": re.compile(r"https://(?:docs|drive)\.google\.com/[^\s\"'\\]+"),
    "chave estilo sk-": re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"),
    "chave do Google (AIza...)": re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
    "token do GitHub": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "Bearer com valor": re.compile(r"Bearer\s+(?![<{$])(?!REPLACE|SEU|YOUR)[A-Za-z0-9_\-.=]{16,}", re.I),
    "ID longo (40+ caracteres)": re.compile(
        r"(?<![A-Za-z0-9_\-])(?=[A-Za-z0-9_\-]*\d)(?=[A-Za-z0-9_\-]*[A-Za-z])[A-Za-z0-9_\-]{40,}(?![A-Za-z0-9_\-])"
    ),
}

# --- Contrato com o README da v2 (valores que o README afirma) ------------------
CONTRATO = {
    "wait_amount": 2,
    "wait_unit": "seconds",
    "max_prompts": 400,
    "http_max_tries": 3,
    "http_wait_between_tries": 3000,
    "http_timeout": 45000,
    "http_temperature": 0.2,
    "campos_prompt_blindado": [
        "PALAVRA", "CLASSE_GRAMATICAL", "SUBCLASSE", "GÊNERO", "NÚMERO",
        "CATEGORIA_ONTOLOGICA", "REGISTRO", "ACEPÇÃO", "TIPO_SENTIDO", "DEFINIÇÃO",
        "EXEMPLO_DE_USO",
    ],
    "template_v2": "A flat vector illustration of {OBJETO}. Professional visual-dictionary style",
    "template_v1": "A minimalist flat vector illustration of {OBJETO}",
}


# ----------------------------------------------------------------------------- util
def eh_placeholder(valor) -> bool:
    s = str(valor or "")
    return "REPLACE_WITH" in s or "PLACEHOLDER" in s


def mascarar(valor) -> str:
    s = str(valor)
    return (s[:3] + "…" if len(s) > 4 else "…") + f" ({len(s)} car.)"


def dumps(wf) -> str:
    return json.dumps(wf, ensure_ascii=False, indent=2) + "\n"


def ler(caminho) -> dict:
    wf = json.loads(Path(caminho).read_text(encoding="utf-8"))
    if isinstance(wf, list):
        if len(wf) != 1:
            sys.exit(f"ERRO: {caminho} contém {len(wf)} workflows; exporte um por vez.")
        wf = wf[0]
    if not isinstance(wf, dict) or "nodes" not in wf:
        sys.exit(f"ERRO: {caminho} não parece um export de workflow do n8n (sem 'nodes').")
    return wf


def achar_rlcs(obj, chave=None):
    """Percorre 'parameters' e entrega (nome_do_campo, dict) de cada resource locator."""
    if isinstance(obj, dict):
        if obj.get("__rl") is True:
            yield chave, obj
        for k, v in obj.items():
            yield from achar_rlcs(v, k)
    elif isinstance(obj, list):
        for v in obj:
            yield from achar_rlcs(v, chave)


def folhas(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from folhas(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from folhas(v)
    elif isinstance(obj, str):
        yield obj


def coletar_privados(wf) -> dict[str, set[str]]:
    priv: dict[str, set[str]] = {}

    def add(cat, v):
        if v is None or isinstance(v, bool):
            return
        s = str(v).strip()
        if len(s) >= 4 and not eh_placeholder(s):
            priv.setdefault(cat, set()).add(s)

    add("id do workflow", wf.get("id"))
    add("versionId", wf.get("versionId"))
    add("versionId", wf.get("activeVersionId"))
    add("meta.instanceId", (wf.get("meta") or {}).get("instanceId"))
    for t in wf.get("tags") or []:
        if isinstance(t, dict):
            add("id de tag", t.get("id"))
    for chave in ("shared", "homeProject"):
        for s in folhas(wf.get(chave)):
            add("metadados de projeto/usuário", s)
    for n in wf.get("nodes", []):
        add("webhookId", n.get("webhookId"))
        for c in (n.get("credentials") or {}).values():
            if isinstance(c, dict):
                add("credentials.*.id", c.get("id"))
        for chave, rlc in achar_rlcs(n.get("parameters", {})):
            if chave == "documentId":
                add("documentId", rlc.get("value"))
            if chave == "sheetName":
                add("sheetName.value", rlc.get("value"))
            url = rlc.get("cachedResultUrl")
            if isinstance(url, str):
                for m in re.finditer(r"/d/([A-Za-z0-9_\-]{20,})", url):
                    add("documentId", m.group(1))
                for m in re.finditer(r"gid=(\d{4,})", url):
                    add("sheetName.value", m.group(1))
    return priv


def procurar_vazamentos(dados: bytes | str, priv) -> list[tuple[str, str]]:
    bruto = dados if isinstance(dados, bytes) else dados.encode("utf-8")
    return [(cat, v) for cat, vals in priv.items() for v in vals if v.encode("utf-8") in bruto]


def varrer_suspeitos(texto: str) -> dict[str, list[str]]:
    achados: dict[str, list[str]] = {}
    for nome, rx in SUSPEITOS.items():
        ach = [m.group(0) for m in rx.finditer(texto) if not eh_placeholder(m.group(0))]
        if ach:
            achados[nome] = ach
    return achados


# ------------------------------------------------------------------------ sanitizar
def sanitizar(wf: dict, sem_vinculos: bool = False):
    wf = copy.deepcopy(wf)
    removidos: list[str] = []
    cont = {
        "webhookId removido": 0,
        "credentials.*.id -> placeholder": 0,
        "vínculos de credencial removidos": 0,
        "documentId -> placeholder": 0,
        "sheetName.value -> placeholder": 0,
        "cachedResultUrl removido": 0,
        "cachedResultName removido": 0,
    }
    for k in TOPO_REMOVER:
        if k in wf:
            wf.pop(k)
            removidos.append(k)
    meta = wf.get("meta")
    if isinstance(meta, dict) and "instanceId" in meta:
        meta.pop("instanceId")
        removidos.append("meta.instanceId")
    if wf.get("active"):
        removidos.append("active (true -> false)")
    wf["active"] = False
    if wf.get("pinData"):
        wf["pinData"] = {}
        removidos.append("pinData (esvaziado)")
    for t in wf.get("tags") or []:
        if isinstance(t, dict):
            for k in ("id", "createdAt", "updatedAt"):
                t.pop(k, None)

    for n in wf.get("nodes", []):
        if "webhookId" in n:
            n.pop("webhookId")
            cont["webhookId removido"] += 1
        if sem_vinculos and "credentials" in n:
            cont["vínculos de credencial removidos"] += len(n.pop("credentials") or {})
        for c in (n.get("credentials") or {}).values():
            if isinstance(c, dict) and "id" in c:
                c["id"] = PH_CRED
                cont["credentials.*.id -> placeholder"] += 1
        for chave, rlc in achar_rlcs(n.get("parameters", {})):
            if chave in RLC_PRIVADOS:
                rlc["value"] = RLC_PRIVADOS[chave]
                rlc["mode"] = "id"
                cont["documentId -> placeholder" if chave == "documentId" else "sheetName.value -> placeholder"] += 1
                if rlc.pop("cachedResultName", None) is not None:
                    cont["cachedResultName removido"] += 1
            if rlc.pop("cachedResultUrl", None) is not None:
                cont["cachedResultUrl removido"] += 1
    return wf, removidos, cont


def cmd_sanitizar(a) -> int:
    if Path(a.entrada).resolve() == Path(a.saida).resolve():
        print("ERRO: a saída não pode ser o próprio export cru; escolha outro caminho.")
        return 2
    wf = ler(a.entrada)
    priv = coletar_privados(wf)
    novo, removidos, cont = sanitizar(wf, a.sem_vinculos)
    texto = dumps(novo)
    vaz = procurar_vazamentos(texto, priv)
    sus = varrer_suspeitos(texto)

    print(f"Entrada : {a.entrada}  ({len(wf.get('nodes', []))} nós)")
    print("Removido do topo : " + (", ".join(removidos) if removidos else "(nada)"))
    for k, v in cont.items():
        print(f"  {k:36} {v}")
    print("Valores privados coletados no cru (categoria: quantidade):")
    for cat, vals in sorted(priv.items()):
        print(f"  {cat:32} {len(vals)}")
    if vaz or sus:
        print("\nATENÇÃO — sobrou algo suspeito na saída:")
        for cat, v in vaz:
            print(f"  valor privado remanescente [{cat}]: {mascarar(v)}")
        for nome, ach in sus.items():
            print(f"  padrão suspeito [{nome}] x{len(ach)}: " + ", ".join(mascarar(x) for x in ach[:3]))
        if not a.forcar:
            print("\nNada foi gravado. Revise manualmente o export ou use --forcar após conferir.")
            return 3
    Path(a.saida).parent.mkdir(parents=True, exist_ok=True)
    Path(a.saida).write_text(texto, encoding="utf-8")
    print(f"\nGravado: {a.saida}")
    print("Próximo passo: python3 scripts/workflow_publico.py verificar "
          f"{a.saida} --original {a.entrada}")
    return 0


# ------------------------------------------------------------------------- verificar
class Relatorio:
    def __init__(self):
        self.falhas = 0
        self.avisos = 0

    def titulo(self, txt):
        print(f"\n{txt}")

    def ok(self, msg):
        print(f"  OK     {msg}")

    def falha(self, msg, dica=""):
        self.falhas += 1
        print(f"  FALHA  {msg}")
        if dica:
            print(f"         -> {dica}")

    def aviso(self, msg, dica=""):
        self.avisos += 1
        print(f"  AVISO  {msg}")
        if dica:
            print(f"         -> {dica}")

    def checar(self, cond, msg, dica=""):
        (self.ok(msg) if cond else self.falha(msg, dica))
        return bool(cond)


def verificar_privacidade(wf, texto, r, originais, extras):
    r.titulo("1) Privacidade (nada do seu ambiente em repositório público)")
    nodes = wf.get("nodes", [])
    r.checar("id" not in wf or eh_placeholder(wf.get("id")), "sem 'id' real do workflow (ausente ou placeholder)")
    r.checar("versionId" not in wf or eh_placeholder(wf.get("versionId")), "sem 'versionId' real")
    iid = (wf.get("meta") or {}).get("instanceId")
    r.checar(not iid or eh_placeholder(iid), "sem meta.instanceId real (ausente ou placeholder)")
    r.checar(wf.get("active") is False, "active = false")
    r.checar(not wf.get("pinData"), "pinData vazio")
    r.checar(not any("webhookId" in n and not eh_placeholder(n.get("webhookId")) for n in nodes), "nenhum webhookId real")
    creds = [(n["name"], c) for n in nodes for c in (n.get("credentials") or {}).values() if isinstance(c, dict)]
    ruins = [nome for nome, c in creds if "id" in c and not eh_placeholder(c.get("id"))]
    r.checar(not ruins, f"credentials.*.id são placeholders ({len(creds)} vínculos)", "nós: " + ", ".join(sorted(set(ruins))))
    rl_ruins = [
        f"{n['name']}.{chave}"
        for n in nodes
        for chave, rlc in achar_rlcs(n.get("parameters", {}))
        if chave in RLC_PRIVADOS and not eh_placeholder(rlc.get("value", ""))
    ]
    r.checar(not rl_ruins, "documentId e sheetName são placeholders", ", ".join(rl_ruins))
    r.checar("cachedResultUrl" not in texto, "nenhum cachedResultUrl")
    sus = varrer_suspeitos(texto)
    r.checar(not sus, "nenhum padrão suspeito (e-mail, URL do Google, chave/token, ID longo)",
             "; ".join(f"{k} x{len(v)}" for k, v in sus.items()))
    for orig in originais:
        priv = coletar_privados(ler(orig))
        alvos = [("este arquivo", texto.encode("utf-8"))]
        for p in extras:
            pp = Path(p)
            if pp.is_file():
                alvos.append((str(pp), pp.read_bytes()))
        for nome, dados in alvos:
            vaz = procurar_vazamentos(dados, priv)
            r.checar(not vaz, f"nenhum valor privado do export cru em {nome}",
                     "; ".join(f"{c}: {mascarar(v)}" for c, v in vaz))
    if not originais:
        r.aviso("sem --original: a checagem contra os valores reais do seu ambiente não foi feita",
                "use --original CAMINHO_DO_EXPORT_CRU.json para a varredura completa")


def verificar_estrutura(wf, r):
    r.titulo("2) Estrutura")
    nodes = wf.get("nodes", [])
    nomes = [n.get("name") for n in nodes]
    r.checar(bool(nodes) and len(nomes) == len(set(nomes)), f"{len(nodes)} nós com nomes únicos")
    ruins = []
    for src, tipos in (wf.get("connections") or {}).items():
        if src not in nomes:
            ruins.append(src)
        for saidas in tipos.values():
            for lista in saidas:
                for dest in lista or []:
                    if dest.get("node") not in nomes:
                        ruins.append(dest.get("node"))
    r.checar(not ruins, "todas as conexões apontam para nós existentes", ", ".join(map(str, ruins)))


def _alvos(wf, origem, idx):
    saidas = ((wf.get("connections") or {}).get(origem) or {}).get("main") or []
    if idx >= len(saidas) or not saidas[idx]:
        return []
    return [d["node"] for d in saidas[idx]]


def verificar_contrato(wf, r):
    r.titulo("3) Contrato com o README da v2")
    C = CONTRATO
    N = {n["name"]: n for n in wf.get("nodes", [])}

    def no(nome):
        n = N.get(nome)
        if n is None:
            r.falha(f"nó '{nome}' não encontrado")
        return n

    w = no("Wait")
    if w:
        p = w.get("parameters", {})
        r.checar(p.get("unit") == C["wait_unit"] and float(p.get("amount", 1)) == C["wait_amount"],
                 f"Wait = {C['wait_amount']} {C['wait_unit']} (amount e unit explícitos)",
                 f"encontrado amount={p.get('amount')!r}, unit={p.get('unit', '(ausente)')!r}. "
                 "No n8n o padrão de 'unit' é HOURS: sem 'unit' a pausa é de horas, não de segundos")
    lp = no("Loop Over Items")
    if lp:
        r.checar(lp.get("parameters", {}).get("batchSize", 1) == 1, "Loop Over Items com batchSize = 1")
    f = no("Code in JavaScript1")
    if f:
        r.checar(f"MAX_PROMPTS_POR_EXECUCAO = {C['max_prompts']}" in f["parameters"].get("jsCode", ""),
                 f"filtro com MAX_PROMPTS_POR_EXECUCAO = {C['max_prompts']}")
    g = no("Guilhotina")
    if g:
        regras = g["parameters"].get("rules", {}).get("values", [])
        chaves = [x.get("outputKey") for x in regras]
        r.checar(chaves == ["Derivado", "Aprovado"] and g["parameters"].get("options", {}).get("fallbackOutput") == "extra",
                 "Guilhotina: saídas Derivado, Aprovado e fallback 'extra'")
        expr = json.dumps(regras[1], ensure_ascii=False) if len(regras) > 1 else ""
        r.checar(all(t in expr for t in ("Gíria", "Chulo", "Conotativo")),
                 "regra Aprovado barra Gíria, Chulo e Conotativo")
    s = no("Montar Payload DeepSeek")
    if s:
        txt = json.dumps(s["parameters"], ensure_ascii=False)
        faltam = [c for c in C["campos_prompt_blindado"] if f"$json.{c}" not in txt]
        r.checar(not faltam and s["parameters"].get("includeOtherFields") is True,
                 f"PROMPT_BLINDADO com os {len(C['campos_prompt_blindado'])} campos + includeOtherFields",
                 "faltam: " + ", ".join(faltam))
    h = no("API DeepSeek")
    if h:
        r.checar(h.get("retryOnFail") is True and h.get("maxTries") == C["http_max_tries"]
                 and h.get("waitBetweenTries") == C["http_wait_between_tries"],
                 f"API DeepSeek: retry {C['http_max_tries']}x a cada {C['http_wait_between_tries']} ms",
                 f"encontrado retryOnFail={h.get('retryOnFail')}, maxTries={h.get('maxTries')}, "
                 f"waitBetweenTries={h.get('waitBetweenTries')}")
        r.checar((h["parameters"].get("options") or {}).get("timeout") == C["http_timeout"],
                 f"API DeepSeek: timeout {C['http_timeout']} ms")
        corpo = None
        try:
            corpo = json.loads(str(h["parameters"].get("jsonBody", "")).lstrip("="))
        except Exception:
            r.falha("jsonBody da API DeepSeek não é JSON válido")
        if corpo:
            r.checar(corpo.get("response_format") == {"type": "json_object"}, 'response_format = {"type": "json_object"}')
            r.checar(corpo.get("temperature") == C["http_temperature"], f"temperature = {C['http_temperature']}",
                     f"encontrado {corpo.get('temperature')!r}")
            msgs = {m.get("role"): str(m.get("content", "")) for m in corpo.get("messages", [])}
            r.checar("PROMPT_BLINDADO" in msgs.get("user", ""), "mensagem 'user' envia o PROMPT_BLINDADO",
                     "a mensagem 'user' encontrada não referencia PROMPT_BLINDADO")
            if "exemplo" not in msgs.get("system", "").lower() and "example" not in msgs.get("system", "").lower():
                r.aviso("system prompt sem exemplos few-shot aparentes", "confirme se é o system prompt da v2")
    p = no("Code in JavaScript")
    if p:
        cod = p["parameters"].get("jsCode", "")
        r.checar("g_validarObjeto" in cod, "parser com a guarda anti-contaminação (g_validarObjeto)")
        r.checar("REVISAR_PROMPT" in cod, "parser com o estado REVISAR_PROMPT")
        tem_v2 = ("EXIGIR_TEMPLATE_V2" in cod and "G_PREFIXO" in cod and "G_SUFIXO" in cod and "PROMPT_FINAL: G_PREFIXO" in cod)
        r.checar(tem_v2 and C["template_v1"] not in cod, "parser com o Template v2 (e sem o v1)")
    for nome, extras in (
        ("Salvar Prompt Pronto", {"STATUS", "PROMPT_FINAL"}),
        ("Salvar Cópia", {"ID_IMAGEM", "NOME_ARQUIVO", "PROMPT_FINAL", "STATUS"}),
        ("Descartar Lixo", {"STATUS"}),
    ):
        n = no(nome)
        if not n:
            continue
        col = n["parameters"].get("columns", {})
        mapeadas = set((col.get("value") or {}).keys())
        r.checar(col.get("matchingColumns") == ["row_number"] and extras <= mapeadas and n.get("retryOnFail") is True,
                 f"{nome}: Update Row por row_number, grava {', '.join(sorted(extras))} e tem retry",
                 f"encontrado matchingColumns={col.get('matchingColumns')}, colunas mapeadas={sorted(mapeadas)}, "
                 f"retryOnFail={n.get('retryOnFail')}")
    topo_ok = (_alvos(wf, "Loop Over Items", 1) == ["Guilhotina"]
               and _alvos(wf, "Guilhotina", 0) == ["Copiar do Lema"]
               and _alvos(wf, "Guilhotina", 1) == ["Montar Payload DeepSeek"]
               and _alvos(wf, "Guilhotina", 2) == ["Descartar Lixo"]
               and all(_alvos(wf, x, 0) == ["Wait"] for x in ("Salvar Prompt Pronto", "Salvar Cópia", "Descartar Lixo"))
               and _alvos(wf, "Wait", 0) == ["Loop Over Items"])
    r.checar(topo_ok, "topologia: Loop -> Guilhotina (3 ramos) -> Wait -> Loop")


def cmd_verificar(a) -> int:
    wf = ler(a.arquivo)
    texto = Path(a.arquivo).read_text(encoding="utf-8")
    r = Relatorio()
    print(f"Verificando {a.arquivo}")
    verificar_privacidade(wf, texto, r, a.original, a.tambem)
    verificar_estrutura(wf, r)
    if not a.sem_contrato:
        verificar_contrato(wf, r)
    print(f"\nResumo: {r.falhas} falha(s), {r.avisos} aviso(s).")
    print("PRONTO PARA PUBLICAR." if r.falhas == 0 else "NÃO PUBLIQUE ainda: corrija as falhas acima.")
    return 1 if r.falhas else 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="workflow_publico.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sanitizar", help="gera o JSON público a partir do export cru")
    s.add_argument("entrada")
    s.add_argument("saida")
    s.add_argument("--sem-vinculos", action="store_true",
                   help='remove também os blocos "credentials" dos nós (em vez de manter nome + ID placeholder)')
    s.add_argument("--forcar", action="store_true", help="grava mesmo com avisos (use só após revisar)")
    v = sub.add_parser("verificar", help="confere privacidade, estrutura e contrato do README")
    v.add_argument("arquivo")
    v.add_argument("--original", action="append", default=[], help="export cru (repetível)")
    v.add_argument("--tambem", nargs="*", default=[], help="outros arquivos a varrer (ex.: $(git ls-files))")
    v.add_argument("--sem-contrato", action="store_true", help="só privacidade e estrutura")
    a = ap.parse_args()
    return cmd_sanitizar(a) if a.cmd == "sanitizar" else cmd_verificar(a)


if __name__ == "__main__":
    sys.exit(main())
