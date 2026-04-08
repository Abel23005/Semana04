import argparse
import os
import re
from pathlib import Path
from typing import List

import pandas as pd
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


ONPE_URL = "https://consultaelectoral.onpe.gob.pe/inicio"


def read_dnis(input_path: Path) -> List[str]:
    if not input_path.exists():
        raise FileNotFoundError(f"No existe el archivo de entrada: {input_path}")

    suffix = input_path.suffix.lower()
    if suffix in {".txt", ".csv"}:
        values = [line.strip() for line in input_path.read_text(encoding="utf-8").splitlines()]
    elif suffix in {".xlsx", ".xls"}:
        df = pd.read_excel(input_path)
        if "dni" in [c.lower() for c in df.columns]:
            dni_col = [c for c in df.columns if c.lower() == "dni"][0]
            values = df[dni_col].astype(str).tolist()
        else:
            values = df.iloc[:, 0].astype(str).tolist()
    else:
        raise ValueError("Formato no soportado. Usa .txt, .csv, .xlsx o .xls")

    dnis = []
    for value in values:
        digits = re.sub(r"\D", "", str(value))
        if digits:
            dnis.append(digits)
    return dnis


def extract_value_after_label(full_text: str, label: str) -> str:
    pattern = rf"{re.escape(label)}\s*\n([^\n]+)"
    match = re.search(pattern, full_text, flags=re.IGNORECASE)
    return match.group(1).strip() if match else ""


def extract_local_info(full_text: str) -> str:
    match = re.search(r"Tu local de votación\s*\n(.+?)(?:\nN° de Mesa:|\Z)", full_text, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return ""
    block = match.group(1)
    lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
    filtered = []
    for ln in lines:
        lower = ln.lower()
        if lower in {"ver", "mapa", "descargar croquis"}:
            continue
        if lower.startswith("referencia:"):
            continue
        filtered.append(ln)
    if len(filtered) >= 2:
        return f"{filtered[0]}, {filtered[1]}"
    return filtered[0] if filtered else ""


def extract_member_role(full_text: str) -> str:
    upper = full_text.upper()
    role_patterns = [
        (r"\bPRESIDENTE(?:\s+DE\s+MESA)?\b", "PRESIDENTE"),
        (r"\bSECRETARIO(?:\s+DE\s+MESA)?\b", "SECRETARIO"),
        (r"\bSUPLENTE\b", "SUPLENTE"),
        (r"\bTERCER\s+MIEMBRO\b", "TERCER MIEMBRO"),
        (r"\bMIEMBRO\s+DE\s+MESA\b", "MIEMBRO DE MESA"),
    ]
    for pattern, role in role_patterns:
        if re.search(pattern, upper):
            return role
    return "SI"


def query_dni(page, dni: str) -> dict:
    result = {
        "dni": dni,
        "miembro_de_mesa": "No disponible",
        "ubicacion": "No disponible",
        "direccion_local_votacion": "No disponible",
    }

    try:
        page.goto(ONPE_URL, wait_until="domcontentloaded")
        # Evita fallos por variaciones de encoding/acentos en el placeholder.
        page.locator("input[placeholder*='DNI'], input[type='text']").first.fill(dni)
        page.get_by_role("button", name=re.compile(r"consultar", re.IGNORECASE)).click()
        page.wait_for_timeout(1800)
    except PlaywrightError:
        result["miembro_de_mesa"] = "Error de navegación"
        return result

    body_text = page.locator("body").inner_text()
    body_upper = body_text.upper()

    if "DNI NO ENCONTRADO" in body_upper:
        result["miembro_de_mesa"] = "DNI no encontrado"
        if page.get_by_role("button", name=re.compile(r"aceptar", re.IGNORECASE)).count() > 0:
            page.get_by_role("button", name=re.compile(r"aceptar", re.IGNORECASE)).first.click()
        return result

    if "NO ERES MIEMBRO DE MESA" in body_upper:
        result["miembro_de_mesa"] = "NO"
    elif "ERES MIEMBRO DE MESA" in body_upper:
        result["miembro_de_mesa"] = extract_member_role(body_text)
    elif "DNI NO VÁLIDO" in body_upper or "DNI NO VALIDO" in body_upper:
        result["miembro_de_mesa"] = "DNI no válido"

    ubicacion = extract_value_after_label(body_text, "Región / Provincia / Distrito")
    if ubicacion:
        result["ubicacion"] = ubicacion

    local_info = extract_local_info(body_text)
    if local_info:
        result["direccion_local_votacion"] = local_info

    return result


def run(input_file: Path, output_file: Path, headless: bool) -> None:
    dnis = read_dnis(input_file)
    if not dnis:
        raise ValueError("No se encontraron DNIs válidos en el archivo de entrada.")

    rows = []
    with sync_playwright() as p:
        if os.name == "nt":
            # En Windows esta opción resulta más estable para esta práctica.
            browser = p.chromium.launch(channel="msedge", headless=headless)
        else:
            browser = p.chromium.launch(headless=headless)
        page = browser.new_page()
        for dni in dnis:
            rows.append(query_dni(page, dni))
        browser.close()

    output_file.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.rename(
        columns={
            "dni": "DNI",
            "miembro_de_mesa": "MIEMBRO_DE_MESA",
            "ubicacion": "UBICACION",
            "direccion_local_votacion": "DIRECCION_LOCAL_VOTACION",
        },
        inplace=True,
    )
    df.to_excel(output_file, index=False)
    print(f"Archivo generado: {output_file}")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Consulta ONPE y genera Excel con estado de miembro de mesa."
    )
    parser.add_argument(
        "--input",
        default="input/dnis.txt",
        help="Ruta de entrada (.txt, .csv, .xlsx) con lista de DNIs",
    )
    parser.add_argument(
        "--output",
        default="output/resultados_onpe.xlsx",
        help="Ruta del archivo Excel de salida",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Ejecuta el navegador en modo visible (no headless)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run(Path(args.input), Path(args.output), headless=not args.headed)
