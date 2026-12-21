"""Actualiza data.json con el boletín diario de la Federación Nacional de Cafeteros
y con el cierre del café C en la Bolsa de Nueva York.

Bolsa de Nueva York: apenas cierra la bolsa (1:30 p. m. de Nueva York) se toma el
cierre de Yahoo Finance (contrato KC=F, ICE). Cuando la FNC publica su boletín de ese
mismo día, el valor se reemplaza por el "Cierre contrato C Nueva York" del boletín.

Descarga el PDF del boletín, lee la fecha y la tabla "Precios de referencia según
factor de rendimiento en trilla", revisa que los números cuadren y, solo si hay un
boletín nuevo, reescribe data.json. Si algo no cuadra, no cambia nada y termina con error
para que GitHub avise por correo.
"""
import io
import json
import time
import re
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

URL = "https://federaciondecafeteros.org/wp-content/uploads/2026/03/precio_cafe.pdf"
TRM_URL = "https://www.datos.gov.co/resource/32sa-8pi3.json?$order=vigenciadesde%20DESC&$limit=2"
YAHOO = ["https://query1.finance.yahoo.com/v8/finance/chart/KC=F?range=10d&interval=1d",
         "https://query2.finance.yahoo.com/v8/finance/chart/KC=F?range=10d&interval=1d"]
NY_TZ = ZoneInfo("America/New_York")
DATA = Path(__file__).resolve().parent.parent / "data.json"
MESES = {m: i for i, m in enumerate(
    ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
     "septiembre", "octubre", "noviembre", "diciembre"], start=1)}


def descargar(url: str, fresco: bool = False) -> bytes:
    if fresco:  # evita copias guardadas (caché) del PDF en el servidor de la FNC
        url += ("&" if "?" in url else "?") + "v=" + str(int(time.time()))
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (precio-cafe)",
                                               "Cache-Control": "no-cache", "Pragma": "no-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def texto_pdf(pdf: bytes) -> str:
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(pdf)) as doc:
            return "\n".join((p.extract_text() or "") for p in doc.pages)
    except Exception:
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf)).pages)


def entero(tok: str) -> int:
    return int(re.sub(r"\D", "", tok))


def decimal(tok: str) -> float:
    tok = tok.strip()
    if "," in tok and "." in tok:
        tok = tok.replace(".", "").replace(",", ".") if tok.rfind(",") > tok.rfind(".") else tok.replace(",", "")
    else:
        tok = tok.replace(",", ".")
    return float(tok)


def leer_fecha(txt: str) -> str:
    t = txt.lower()
    pats = [
        (r"(\d{4})-(\d{2})-(\d{2})", lambda m: (int(m[1]), int(m[2]), int(m[3]))),
        (r"(" + "|".join(MESES) + r")\s+(\d{1,2})\s*/\s*(\d{4})", lambda m: (int(m[3]), MESES[m[1]], int(m[2]))),
        (r"(\d{1,2})\s+de\s+(" + "|".join(MESES) + r")\s+(?:de|del)?\s*(\d{4})", lambda m: (int(m[3]), MESES[m[2]], int(m[1]))),
        (r"(\d{1,2})/(\d{1,2})/(\d{4})", lambda m: (int(m[3]), int(m[2]), int(m[1]))),
    ]
    for pat, conv in pats:
        m = re.search(pat, t)
        if m:
            y, mo, d = conv(m)
            return date(y, mo, d).isoformat()
    raise ValueError("No encontré la fecha del boletín")


def leer_tabla(txt: str):
    tabla, filas = {}, {}
    for linea in txt.splitlines():
        toks = re.findall(r"\d[\d.,]*", linea)
        if len(toks) < 6:
            continue
        try:
            f = int(toks[0])
        except ValueError:
            continue
        if not 88 <= f <= 100 or f in tabla:
            continue
        total = entero(toks[-1])
        if 1_000_000 <= total <= 9_999_999:
            tabla[f] = total
            filas[f] = toks
    return tabla, filas


def leer_ny(txt: str):
    """Cierre del contrato C en Nueva York (centavos de dólar por libra)."""
    m = re.search(r"contrato\s*c\s*nueva\s*york\s*([\d.,]+)", txt, re.I)
    if not m:
        return None
    v = decimal(m.group(1))
    return v if 50 <= v <= 1000 else None


def poner_ny(d: dict, valor: float, fecha: str, fuente: str) -> bool:
    """Guarda el cierre de NY. Si es de un día nuevo, el que estaba pasa a ser el anterior.
    Un cierre de la FNC nunca se reemplaza por uno de Yahoo del mismo día."""
    actual_f = d.get("ny_f") or (d.get("f") if d.get("ny") else "")
    actual_src = d.get("ny_src") or "fnc"
    if actual_f and fecha < actual_f:
        return False
    if fecha == actual_f:
        if actual_src == "fnc" and fuente == "yahoo":
            return False
        if d.get("ny") == valor and actual_src == fuente:
            return False
    else:
        if d.get("ny"):
            d["ny_ant"], d["ny_ant_f"] = d["ny"], actual_f
    d["ny"], d["ny_f"], d["ny_src"] = valor, fecha, fuente
    return True


def boletin_fnc(d: dict) -> bool:
    txt = texto_pdf(descargar(URL, fresco=True))
    fecha = leer_fecha(txt)
    tabla, filas = leer_tabla(txt)

    faltan = [f for f in range(88, 95) if f not in tabla]
    if faltan:
        raise ValueError(f"Faltan factores en la tabla: {faltan}")
    # El precio debe bajar (o quedar casi igual) a medida que sube el factor
    for f in range(89, 95):
        if tabla[f] > tabla[f - 1] + 20000:
            raise ValueError(f"La tabla no cuadra entre factor {f-1} y {f}")

    kg_pas, val_pas = decimal(filas[94][2]), entero(filas[94][4])
    pas = round(val_pas / kg_pas / 100) * 100 if kg_pas > 0 else 12000

    cambio = False
    if d.get("f", "") < fecha:
        if d.get("carga") and d.get("f"):  # guarda el precio del boletín anterior
            d["carga_ant"], d["carga_ant_f"] = d["carga"], d["f"]
        d.update({"f": fecha, "carga": tabla[94], "pas": pas,
                  "tabla": {str(k): tabla[k] for k in sorted(tabla)},
                  "actualizado": date.today().isoformat()})
        print(f"FNC: boletín {fecha}, FR 94 = ${tabla[94]:,}".replace(",", "."))
        cambio = True
    else:
        print(f"FNC: sin boletín nuevo (página: {d.get('f')}, PDF: {fecha}).")

    ny = leer_ny(txt)
    if ny and poner_ny(d, ny, fecha, "fnc"):
        print(f"FNC: cierre Nueva York {fecha} = {ny}")
        cambio = True
    return cambio


def cierre_yahoo(d: dict) -> bool:
    datos, error = None, None
    for url in YAHOO:
        try:
            datos = json.loads(descargar(url))
            break
        except Exception as e:
            error = e
    if datos is None:
        raise ValueError(f"Yahoo no respondió: {error}")
    r = datos["chart"]["result"][0]
    tiempos = r.get("timestamp") or []
    cierres = r["indicators"]["quote"][0].get("close") or []
    ahora = datetime.now(NY_TZ)
    hoy = ahora.date().isoformat()
    for t, c in sorted(zip(tiempos, cierres), reverse=True):
        if c is None:
            continue
        dia = datetime.fromtimestamp(t, NY_TZ).date().isoformat()
        # El día de hoy solo vale cuando la bolsa ya cerró (1:30 p. m. de Nueva York)
        if dia == hoy and (ahora.hour, ahora.minute) < (13, 40):
            continue
        if dia > hoy:
            continue
        valor = round(float(c), 2)
        if not 50 <= valor <= 1000:
            raise ValueError(f"Cierre de Yahoo fuera de rango: {valor}")
        if poner_ny(d, valor, dia, "yahoo"):
            print(f"Yahoo: cierre Nueva York {dia} = {valor}")
            return True
        print(f"Yahoo: sin cambio (cierre {dia} = {valor}).")
        return False
    raise ValueError("Yahoo no trajo cierres")

# Historial diario del precio de la carga FR 94 (para la gráfica de la página)
SEMILLA = [("2026-12-10", 2180000), ("2026-12-11", 2140000), ("2026-12-14", 2130000),
           ("2026-12-15", 2140000), ("2026-12-16", 2115000), ("2026-12-17", 2155000),
           ("2026-12-18", 2185000)]


def trm_oficial(d: dict) -> bool:
    """TRM vigente (Superintendencia Financiera, datos.gov.co) como respaldo para la página."""
    filas = json.loads(descargar(TRM_URL).decode("utf-8"))
    if not filas or float(filas[0].get("valor", 0)) <= 0:
        raise ValueError("datos.gov.co no devolvió la TRM")
    t = filas[0]
    nuevo = {"v": float(t["valor"]), "d": t["vigenciadesde"][:10], "h": t["vigenciahasta"][:10]}
    ant = filas[1] if len(filas) > 1 else None
    cambio = d.get("trm") != nuevo
    d["trm"] = nuevo
    if ant:
        d["trm_ant"], d["trm_ant_d"] = float(ant["valor"]), ant["vigenciadesde"][:10]
    if cambio:
        print("TRM", nuevo)
    return cambio


def guardar_hist(d: dict) -> bool:
    antes = d.get("hist")
    h = {f: c for f, c in (antes or [])}
    for f, c in SEMILLA:
        h.setdefault(f, c)
    if d.get("f") and d.get("carga"):
        h[d["f"]] = d["carga"]
    nuevo = [[f, h[f]] for f in sorted(h)][-90:]
    d["hist"] = nuevo
    return nuevo != antes


def main() -> int:
    d = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {}
    cambio, errores = False, []
    for nombre, paso in (("FNC", boletin_fnc), ("Yahoo", cierre_yahoo), ("TRM", trm_oficial)):
        try:
            cambio = paso(d) or cambio
        except Exception as e:
            print(f"ERROR {nombre}: {e}")
            if nombre != "TRM":  # la TRM es solo respaldo: si falla, la página la consulta sola
                errores.append(f"{nombre}: {e}")
    cambio = guardar_hist(d) or cambio
    if cambio:
        DATA.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # Si algo falló, termina con error para que GitHub avise por correo
    # (los cambios que sí se lograron se guardan igual).
    return 1 if errores else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)
