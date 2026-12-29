"""Previsão do tempo pública, emitida na véspera: GFS (NOAA, domínio público), IFS e AIFS (ECMWF, CC BY 4.0).

Só entram rodadas que já estavam no ar na noite de D-1, em hora de Brasília: IFS das 00 UTC (por volta das 5h) e das
12 UTC (17h), AIFS das 12 UTC (14h30) e GFS das 12 UTC (13h) e das 18 UTC (19h).
Baixa só os campos usados e guarda o recorte do Brasil.
"""
from __future__ import annotations

import json
import random
import threading
import time
from datetime import date, timedelta

import numpy as np
import requests

import config as C

TRAVA = threading.Lock()                # o ecCodes do Windows não aceita uso simultâneo
PASTA = C.BRUTOS / "tempo"
MODELOS = {"ifs": ("ifs", 0), "ifs12": ("ifs", 12), "gfs": ("gfs", 12), "gfs18": ("gfs", 18),
           "aifs": ("aifs", 12)}   # fonte e hora UTC da rodada de D-1
NORTE, SUL, OESTE, LESTE = 0.0, -33.5, -58.0, -34.0
HORAS = list(range(0, 25, 3))            # hora de Brasília do dia D
DIA_CLARO = [6, 9, 12, 15, 18]
IFS = "https://storage.googleapis.com/ecmwf-open-data/{d:%Y%m%d}/{r:02d}z/ifs/0p25/oper/{d:%Y%m%d}{r:02d}0000-{p}h-oper-fc"
AIFS = "https://storage.googleapis.com/ecmwf-open-data/{d:%Y%m%d}/{r:02d}z/aifs-single/0p25/oper/{d:%Y%m%d}{r:02d}0000-{p}h-oper-fc"
HORAS_AIFS = [-3, 3, 9, 15, 21, 27]     # o AIFS só tem passos de 6 h; existe desde o fim de fevereiro de 2025
GFS = "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{d:%Y%m%d}/{r:02d}/atmos/gfs.t{r:02d}z.pgrb2.0p50.f{p:03d}"


def pedir(s: requests.Session, url: str, faixa: tuple[int, int] | None = None) -> bytes:
    """GET com nova tentativa: os arquivos públicos recusam pedidos em excesso com 503."""
    for i in range(9):
        try:
            r = s.get(url, headers={"Range": f"bytes={faixa[0]}-{faixa[1]}"} if faixa else {}, timeout=60)
            if r.status_code == 404:
                raise FileNotFoundError(url)
            if r.ok and (not faixa or len(r.content) == faixa[1] - faixa[0] + 1):
                return r.content
        except requests.RequestException:
            pass
        time.sleep(min(2 ** i, 30) * (0.5 + random.random()))
    raise ConnectionError(url)


def recorte(grib: bytes) -> np.ndarray:
    """Decodifica uma mensagem e devolve só o Brasil, de norte a sul e de oeste a leste."""
    import eccodes as ec
    TRAVA.acquire()
    m = None
    try:
        m = ec.codes_new_from_message(grib)
        nj, ni = ec.codes_get(m, "Nj"), ec.codes_get(m, "Ni")
        passo, oeste = ec.codes_get(m, "iDirectionIncrementInDegrees"), ec.codes_get(m, "longitudeOfFirstGridPointInDegrees")
        assert ec.codes_get(m, "latitudeOfFirstGridPointInDegrees") == 90
        v = ec.codes_get_values(m).reshape(nj, ni)
    finally:
        if m is not None:
            ec.codes_release(m)
        TRAVA.release()
    lin = np.arange(round((90 - NORTE) / passo), round((90 - SUL) / passo) + 1)
    col = (np.arange(round((OESTE - oeste) / passo), round((LESTE - oeste) / passo) + 1)) % ni
    return v[np.ix_(lin, col)].astype("float32")


def faixas_ifs(s, d, p, rodada, modelo=IFS) -> dict:
    url = modelo.format(d=d, p=p, r=rodada)
    itens = [json.loads(x) for x in pedir(s, url + ".index").decode().splitlines() if x.strip()]
    return {i["param"]: (url + ".grib2", (i["_offset"], i["_offset"] + i["_length"] - 1)) for i in itens
            if i["param"] in ("100u", "100v", "ssrd")}


def faixas_aifs(s, d, p, rodada) -> dict:
    return faixas_ifs(s, d, p, rodada, AIFS)


def faixas_gfs(s, d, p, rodada) -> dict:
    url = GFS.format(d=d, p=p, r=rodada)
    lin = [x.split(":") for x in pedir(s, url + ".idx").decode().splitlines()]
    ini = [int(x[1]) for x in lin] + [0]
    nomes = {("UGRD", "100 m above ground"): "100u", ("VGRD", "100 m above ground"): "100v", ("DSWRF", "surface"): "ssrd"}
    return {nomes[x[3], x[4]]: (url, (ini[k], ini[k + 1] - 1)) for k, x in enumerate(lin) if (x[3], x[4]) in nomes}


def baixar_dia(modelo: str, dia: date) -> str:
    """Grava data/brutos/tempo/<modelo>/<dia>.npz com u, v (m/s) e radiação média do trecho (W/m²)."""
    destino = PASTA / modelo / f"{dia}.npz"
    if destino.exists():
        return "ok"
    fonte, rodada = MODELOS[modelo]
    d, base = dia - timedelta(days=1), 27 - rodada
    s, u, v, rad = requests.Session(), [], [], {}
    faixas = {"ifs": faixas_ifs, "gfs": faixas_gfs, "aifs": faixas_aifs}[fonte]
    claro = [3, 9, 15, 21] if fonte == "aifs" else DIA_CLARO
    try:
        for h in HORAS_AIFS if fonte == "aifs" else HORAS:
            f = faixas(s, d, base + h, rodada)
            u.append(recorte(pedir(s, *f["100u"])))
            v.append(recorte(pedir(s, *f["100v"])))
            if h in claro:
                rad[h] = recorte(pedir(s, *f["ssrd"]))
    except (FileNotFoundError, KeyError) as e:
        return f"falta: {e}"
    if fonte != "gfs":               # acumulado desde a rodada, em J/m²
        r = [(rad[b] - rad[a]) / (3600 * (b - a)) for a, b in zip(claro, claro[1:])]
    else:                            # média desde o último múltiplo de 6 h da previsão
        r = [2 * rad[h] - rad[h - 3] if (base + h) % 6 == 0 else rad[h] for h in DIA_CLARO[1:]]
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, u=np.array(u, "float16"), v=np.array(v, "float16"), rad=np.array(r, "float16"))
    tmp.replace(destino)
    return "baixado"


def ler_pontos(modelo: str, dias: list[date], lat: np.ndarray, lon: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Vento a 100 m (m/s) e radiação (W/m²) por dia, hora e ponto; dia sem arquivo fica vazio."""
    fonte = MODELOS[modelo][0]
    passo = 0.5 if fonte == "gfs" else 0.25
    ini, salto = (-3, 6) if fonte == "aifs" else (0, 3)         # primeira hora e intervalo dos campos de vento
    sol_ini, trechos = (3, 3) if fonte == "aifs" else (6, 4)    # primeira hora e número de trechos de radiação
    y, x = np.clip((NORTE - lat) / passo, 0, None), (lon - OESTE) / passo
    vento, sol = (np.full((len(dias), 24, len(lat)), np.nan, "float32") for _ in range(2))
    meio = np.arange(24) + 0.5
    k = ((meio - ini) // salto).astype(int)
    a = (meio - ini) / salto - k
    for i, d in enumerate(dias):
        arq = PASTA / modelo / f"{d}.npz"
        if not arq.exists():
            continue
        z = np.load(arq)
        u, v, r = (bilinear(z[c].astype("float32"), y, x) for c in ("u", "v", "rad"))
        w = np.hypot(u, v)
        vento[i] = w[k] * (1 - a)[:, None] + w[k + 1] * a[:, None]
        cz = altura_solar(d, lat, lon)                       # reparte a média do trecho pela altura do sol
        sol[i] = 0
        for b in range(trechos):
            h = slice(sol_ini + salto * b, sol_ini + salto * (b + 1))
            media = cz[h].mean(0)
            sol[i, h] = np.where(media > 0.02, r[b] * cz[h] / np.maximum(media, 0.02), 0)
    return vento, sol


def bilinear(campo: np.ndarray, y: np.ndarray, x: np.ndarray) -> np.ndarray:
    ny, nx = campo.shape[1:]
    i, j = np.clip(y.astype(int), 0, ny - 2), np.clip(x.astype(int), 0, nx - 2)
    a, b = np.clip(y - i, 0, 1), np.clip(x - j, 0, 1)
    return (campo[:, i, j] * (1 - a) * (1 - b) + campo[:, i + 1, j] * a * (1 - b)
            + campo[:, i, j + 1] * (1 - a) * b + campo[:, i + 1, j + 1] * a * b)


def altura_solar(d: date, lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Cosseno do ângulo zenital no meio de cada hora de Brasília (UTC-3)."""
    decl = np.radians(-23.44 * np.cos(2 * np.pi * (d.timetuple().tm_yday + 10) / 365.25))
    ang = np.radians((np.arange(24)[:, None] + 0.5 + 3 + lon[None] / 15 - 12) * 15)
    la = np.radians(lat)[None]
    return np.clip(np.sin(la) * np.sin(decl) + np.cos(la) * np.cos(decl) * np.cos(ang), 0, None).astype("float32")
