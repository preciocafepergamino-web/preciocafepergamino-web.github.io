"""Actualiza data.json con el boletín diario de la Federación Nacional de Cafeteros.

Descarga el PDF del boletín, lee la fecha y la tabla "Precios de referencia según
factor de rendimiento en trilla", revisa que los números cuadren y, solo si hay un
boletín nuevo, reescribe data.json. Si algo no cuadra, no cambia nada y termina con error
para que GitHub avise por correo.
"""
import io
import json
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

URL = "https://federaciondecafeteros.org/wp-content/uploads/2026/03/precio_cafe.pdf"
DATA = Path(__file__).resolve().parent.parent / "data.json"
MESES = {m: i for i, m in enumerate(
    ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
     "septiembre", "octubre", "noviembre", "diciembre"], start=1)}


def descargar(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (precio-cafe)"})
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


def main() -> int:
    txt = texto_pdf(descargar(URL))
    fecha = leer_fecha(txt)
    tabla, filas = leer_tabla(txt)

    faltan = [f for f in range(88, 95) if f not in tabla]
    if faltan:
        raise ValueError(f"Faltan factores en la tabla: {faltan}")
    # El precio debe bajar (o quedar casi igual) a medida que sube el factor
    for f in range(89, 95):
        if tabla[f] > tabla[f - 1] + 2000:
            raise ValueError(f"La tabla no cuadra entre factor {f-1} y {f}")

    kg_pas, val_pas = decimal(filas[94][2]), entero(filas[94][4])
    pas = round(val_pas / kg_pas / 100) * 100 if kg_pas > 0 else 12000

    ny = leer_ny(txt)
    actual = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {}
    if actual.get("f", "") > fecha or (actual.get("f") == fecha and (actual.get("ny") or not ny)):
        print(f"Sin boletín nuevo (página: {actual.get('f')}, PDF: {fecha}).")
        return 0

    nuevo = {"f": fecha, "carga": tabla[94], "pas": pas,
             "tabla": {str(k): tabla[k] for k in sorted(tabla)},
             "actualizado": date.today().isoformat()}
    if ny:
        nuevo["ny"] = ny
        # Cierre anterior: el del boletín que estaba publicado antes de este
        if actual.get("f") == fecha:
            ant, ant_f = actual.get("ny_ant"), actual.get("ny_ant_f")
        else:
            ant, ant_f = actual.get("ny"), actual.get("f")
        if ant:
            nuevo["ny_ant"], nuevo["ny_ant_f"] = ant, ant_f
    DATA.write_text(json.dumps(nuevo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Actualizado: boletín {fecha}, FR 94 = ${tabla[94]:,}".replace(",", "."))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)
