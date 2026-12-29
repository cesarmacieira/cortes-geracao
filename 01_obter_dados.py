"""ETAPA 1 - Extração dos dados abertos do ONS (CC BY). Só baixa e registra; não treina nada.

  eolica, solar   Cortes (constrained-off) por usina ou conjunto, a cada 30 minutos
  previsao        Geração prevista e programada por usina para o dia seguinte
  programacao     Programação diária de todas as fontes, base para a carga e a sobra de energia
  cmo             Custo marginal de operação, usado só para valorar a bateria

Uso:
    python 01_obter_dados.py                    # tudo
    python 01_obter_dados.py --conjunto solar   # só um
    python 01_obter_dados.py --recentes 45      # baixa os dias novos e confere os últimos 45
    python 01_obter_dados.py --atualizar        # baixa de novo o que o ONS revisou

Pode interromper e rodar de novo. O ONS revisa os arquivos depois de publicar; o manifesto guarda
o SHA-256 e a data de publicação da versão usada em cada resultado.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from email.utils import parsedate_to_datetime

import config as C

UA = {"User-Agent": "python-dataset-downloader"}
MANIFESTO = C.BRUTOS / "manifesto.json"


def buscar(url: str, metodo: str = "GET", tentativas: int = 6) -> tuple[bytes, dict]:
    """Corpo e cabeçalhos. Tenta de novo também quando a conexão cai no meio do arquivo."""
    for t in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA, method=metodo), timeout=60) as r:
                corpo = r.read()
                if metodo == "GET" and len(corpo) != int(r.headers["Content-Length"] or len(corpo)):
                    raise OSError(f"Download incompleto: {url}")
                return corpo, r.headers
        except (OSError, http.client.HTTPException) as erro:
            if getattr(erro, "code", None) == 404:
                raise FileNotFoundError(url) from erro
            if t == tentativas - 1:
                raise
            time.sleep(2 ** t)


def data_do_nome(nome: str) -> str | None:
    """'X_2026_11_15.parquet' -> '2026-11-15'; mês vira dia 31 e ano vira 12-31 (fim do período)."""
    m = re.search(r"_(\d{4})(?:_(\d{2}))?(?:_(\d{2}))?\.parquet$", nome)
    return f"{m[1]}-{m[2] or '12'}-{m[3] or '31'}" if m else None


def listar(conjunto: str) -> list[str]:
    recursos = json.loads(buscar(C.CKAN + C.CONJUNTOS[conjunto])[0])["result"]["resources"]
    urls = {x["url"] for x in recursos if x["url"].startswith(C.HOST_DADOS) and x["url"].endswith(".parquet")}
    return sorted(u for u in urls if (d := data_do_nome(u)) and d >= C.INICIO)


def baixar(conjunto: str, url: str, antigo: dict | None, atualizar: bool) -> tuple[str, dict | None]:
    nome = url.rsplit("/", 1)[1]
    destino = C.BRUTOS / conjunto / nome
    chave = f"{conjunto}/{nome}"
    if destino.exists() and antigo and not atualizar:
        return chave, antigo
    try:
        if destino.exists() and antigo and buscar(url, "HEAD")[1]["ETag"] == antigo["etag"]:
            return chave, antigo
        corpo, h = buscar(url)
    except FileNotFoundError:
        print(f"  aviso: {nome} está no catálogo do ONS, mas não existe no servidor")
        return chave, None
    if corpo[:4] != b"PAR1" or corpo[-4:] != b"PAR1":
        raise ValueError(f"Não é um arquivo Parquet: {nome}")
    parcial = destino.with_name(nome + ".part")
    parcial.write_bytes(corpo)
    parcial.replace(destino)
    return chave, {"url": url, "bytes": len(corpo), "sha256": hashlib.sha256(corpo).hexdigest(), "etag": h["ETag"],
                   "publicado_em": parsedate_to_datetime(h["Last-Modified"]).isoformat()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--conjunto", choices=[*C.CONJUNTOS, "todos"], default="todos")
    ap.add_argument("--atualizar", action="store_true")
    ap.add_argument("--recentes", type=int, metavar="DIAS", help="confere só os arquivos dos últimos DIAS")
    a = ap.parse_args()
    desde = str(date.today() - timedelta(days=a.recentes)) if a.recentes else "9999"
    manifesto = json.loads(MANIFESTO.read_text(encoding="utf-8")) if MANIFESTO.exists() else {}
    for conjunto in C.CONJUNTOS if a.conjunto == "todos" else [a.conjunto]:
        (C.BRUTOS / conjunto).mkdir(parents=True, exist_ok=True)
        urls = listar(conjunto)
        novos = {}
        try:
            with ThreadPoolExecutor(12) as ex:
                for chave, v in ex.map(lambda u: baixar(conjunto, u, manifesto.get(f"{conjunto}/{u.rsplit('/', 1)[1]}"),
                                                        a.atualizar or data_do_nome(u) >= desde), urls):
                    if v:
                        novos[chave] = v
        finally:    # interrompido ou não, registra o que já chegou
            manifesto.update(novos)
            MANIFESTO.write_text(json.dumps(manifesto, indent=1, sort_keys=True), encoding="utf-8")
        print(f"{conjunto}: {len(novos)} arquivos, {sum(v['bytes'] for v in novos.values()) / 1e6:.0f} MB", flush=True)


if __name__ == "__main__":
    main()
