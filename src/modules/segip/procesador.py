"""Importación, validación y escritura del F-512."""

from copy import copy
from datetime import date, datetime
from pathlib import Path
import random
import re
import shutil
import sys
import zipfile
import xml.etree.ElementTree as ET


TEMPLATE_NAME = "FORM512_ALTA_BAJA_RESET.XLSX"
TEMPLATE_RELATIVE_PATH = Path("plantilla") / TEMPLATE_NAME


def _split_name(value: str) -> tuple[str, str, str]:
    parts = re.sub(r"[.]+", " ", value).split()
    if len(parts) == 2:
        return parts[0], parts[1], ""
    if len(parts) == 3:
        return parts[0], parts[1], parts[2]
    if len(parts) >= 4:
        return " ".join(parts[:2]), parts[2], " ".join(parts[3:])
    return (parts[0] if parts else "", "", "")


def parsear_personas(texto: str) -> tuple[list[dict], list[str]]:
    """Lee usuario | nombre completo | CI | correo | unidad | cargo."""
    records, errors = [], []
    for number, line in enumerate(texto.splitlines(), 1):
        if not line.strip():
            continue
        delimiter = "\t" if "\t" in line and "|" not in line else "|"
        columns = [part.strip() for part in line.split(delimiter)]
        if len(columns) < 6:
            errors.append(f"Línea {number}: se esperaban 6 columnas separadas por | o tabulador.")
            continue
        _, full_name, ci_raw, email, _unit, cargo = columns[:6]
        names, surname1, surname2 = _split_name(full_name)
        match = re.fullmatch(r"\s*(\d+)\s*(?:[- ]\s*([A-Za-z0-9]{1,3}))?\s*", ci_raw)
        ci, complement = (match.group(1), (match.group(2) or "").upper()) if match else (ci_raw, "")
        if not names or not surname1 or not str(ci).strip() or not email:
            errors.append(f"Línea {number}: faltan nombre, apellido, CI o correo.")
            continue
        first, last = date(1985, 1, 1).toordinal(), date(2000, 12, 31).toordinal()
        records.append({
            "actividad": "ALTA USUARIO",
            "tipo": "Usuario de consulta App",
            "ci": ci,
            "complemento": complement,
            "nombres": names,
            "apellido1": surname1,
            "apellido2": surname2,
            "nacimiento": date.fromordinal(random.randint(first, last)).strftime("%d/%m/%Y"),
            "cargo": cargo,
            "correo": email,
            "celular": random.choice(("6", "7")) + "".join(str(random.randrange(10)) for _ in range(7)),
            "referencia": "",
        })
    return records, errors


def parsear_credenciales(texto: str) -> tuple[list[tuple[str, str, str]], list[str]]:
    records, errors = [], []
    for number, line in enumerate(texto.splitlines(), 1):
        if not line.strip():
            continue
        delimiter = "\t" if "\t" in line and "|" not in line else "|"
        parts = line.split(delimiter, 2)
        if len(parts) == 2:
            user, password = (part.strip() for part in parts)
            category = "Alta"
        elif len(parts) == 3:
            user, category_raw, password = (part.strip() for part in parts)
            category_key = category_raw.casefold()
            category = {
                "alta": "Alta",
                "reseteo": "Reseteo",
                "restablecimiento": "Reseteo",
                "reset": "Reseteo",
            }.get(category_key, "")
            if not category:
                errors.append(
                    f"Línea {number}: categoría no válida; usa Alta o Reseteo."
                )
                continue
        else:
            errors.append(
                f"Línea {number}: usa usuario | contraseña o usuario | categoría | contraseña."
            )
            continue
        if not user or not password:
            errors.append(
                f"Línea {number}: usa usuario | contraseña o usuario | categoría | contraseña."
            )
            continue
        records.append((user, category, password))
    return records, errors


def convertir_fecha(texto: str) -> datetime:
    for pattern in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(texto.strip(), pattern)
        except ValueError:
            pass
    raise ValueError("La fecha debe tener formato DD/MM/AAAA.")


def _buscar_plantilla() -> Path:
    candidates = (
        Path(__file__).resolve().parents[3] / TEMPLATE_RELATIVE_PATH,
        Path(sys.argv[0]).resolve().parent / TEMPLATE_RELATIVE_PATH,
        Path(__file__).with_name(TEMPLATE_NAME),
        Path(sys.argv[0]).resolve().parent / "src" / "modules" / "segip" / TEMPLATE_NAME,
        Path.cwd() / TEMPLATE_NAME,
    )
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(f"No se encontró la plantilla {TEMPLATE_NAME}.")


def _restaurar_imagenes(plantilla: Path, destino: Path, ultima_fila: int) -> None:
    """Restaura los dibujos del encabezado que openpyxl no conserva en esta plantilla."""
    drawing = "xl/drawings/drawing1.xml"
    relationships = "xl/worksheets/_rels/sheet1.xml.rels"
    content_types = "[Content_Types].xml"
    with zipfile.ZipFile(plantilla, "r") as original:
        names = set(original.namelist())
        if drawing not in names or relationships not in names:
            return
        original_parts = {
            name: original.read(name)
            for name in names
            if name in {
                drawing,
                "xl/drawings/_rels/drawing1.xml.rels",
                relationships,
                "xl/printerSettings/printerSettings1.bin",
                "xl/media/image1.png",
                "xl/media/image2.png",
            }
        }
    with zipfile.ZipFile(destino, "r") as generated:
        parts = {name: generated.read(name) for name in generated.namelist()}

    sheet_name = "xl/worksheets/sheet1.xml"
    sheet_xml = parts[sheet_name]
    rel_root = ET.fromstring(original_parts[relationships])
    drawing_id = next(
        relationship.attrib["Id"]
        for relationship in rel_root
        if relationship.attrib.get("Type", "").endswith("/drawing")
    )
    if re.search(rb"<drawing\b", sheet_xml):
        sheet_xml = re.sub(
            rb"<drawing\b[^>]*/>",
            f'<drawing r:id="{drawing_id}"/>'.encode("ascii"),
            sheet_xml,
            count=1,
        )
    else:
        if b"xmlns:r=" not in sheet_xml.split(b">", 1)[0]:
            sheet_xml = re.sub(
                rb"<worksheet\b",
                b'<worksheet xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"',
                sheet_xml,
                count=1,
            )
        drawing_tag = f'<drawing r:id="{drawing_id}"/>'.encode("ascii")
        ext = re.search(rb"<(?:\w+:)?extLst\b", sheet_xml)
        if ext:
            sheet_xml = sheet_xml[:ext.start()] + drawing_tag + sheet_xml[ext.start():]
        else:
            close = re.search(rb"</(?:\w+:)?worksheet\s*>", sheet_xml)
            if close is None:
                raise ValueError("No se pudo restaurar el logo en la plantilla.")
            sheet_xml = sheet_xml[:close.start()] + drawing_tag + sheet_xml[close.start():]
    ignored_errors = (
        f'<ignoredErrors><ignoredError sqref="D9:D{ultima_fila} L9:L{ultima_fila}" '
        'numberStoredAsText="1"/></ignoredErrors>'
    ).encode("ascii")
    drawing_position = re.search(rb"<drawing\b", sheet_xml)
    extension_position = re.search(rb"<(?:\w+:)?extLst\b", sheet_xml)
    insertion = drawing_position or extension_position
    if insertion:
        sheet_xml = sheet_xml[:insertion.start()] + ignored_errors + sheet_xml[insertion.start():]
    else:
        closing = re.search(rb"</(?:\w+:)?worksheet\s*>", sheet_xml)
        if closing is None:
            raise ValueError("No se pudieron configurar las advertencias de Excel.")
        sheet_xml = sheet_xml[:closing.start()] + ignored_errors + sheet_xml[closing.start():]

    parts[sheet_name] = sheet_xml
    parts[relationships] = original_parts[relationships]
    parts[drawing] = original_parts[drawing]
    for name, data in original_parts.items():
        if name.startswith("xl/drawings/_rels/") or name.startswith("xl/media/") or name.startswith("xl/printerSettings/"):
            parts[name] = data

    types = parts[content_types]
    # The original sheet also references a printerSettings .bin part.
    if "xl/printerSettings/printerSettings1.bin" in parts and not re.search(
        rb'<Default\b[^>]*Extension="bin"', types
    ):
        types = re.sub(
            rb"</Types\s*>",
            b'<Default Extension="bin" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.printerSettings"/></Types>',
            types,
        )
    if not re.search(rb'<Default\b[^>]*Extension="png"', types):
        types = re.sub(rb"</Types\s*>", b'<Default Extension="png" ContentType="image/png"/></Types>', types)
    if b'PartName="/xl/drawings/drawing1.xml"' not in types:
        types = re.sub(
            rb"</Types\s*>",
            b'<Override PartName="/xl/drawings/drawing1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/></Types>',
            types,
        )
    parts[content_types] = types

    temp = destino.with_name(destino.stem + ".restoring.xlsx")
    with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED) as result:
        for name, data in parts.items():
            result.writestr(name, data)
    temp.replace(destino)


def generar_formulario(registros: list[dict], destino: Path) -> Path:
    try:
        from openpyxl import load_workbook
        from openpyxl.worksheet.cell_range import CellRange
        from openpyxl.worksheet.datavalidation import DataValidation
    except ImportError as error:
        raise RuntimeError("Falta openpyxl. Instala las dependencias con pip install -r requirements.txt.") from error
    if not registros:
        raise ValueError("Agrega al menos una persona.")

    plantilla = _buscar_plantilla()
    if destino.resolve() == plantilla.resolve():
        raise ValueError("Guarda el F-512 generado con otro nombre para conservar la plantilla original.")
    libro = load_workbook(plantilla)
    hoja = libro["F-512"] if "F-512" in libro.sheetnames else libro.active

    extra = len(registros) - 1
    if extra:
        merges = [str(item) for item in hoja.merged_cells.ranges if item.min_row >= 10]
        for item in merges:
            hoja.unmerge_cells(item)
        dimensions = {
            index: (dim.height, dim.hidden, dim.outlineLevel, dim.collapsed)
            for index, dim in hoja.row_dimensions.items() if index >= 10
        }
        hoja.insert_rows(10, amount=extra)
        for index in list(hoja.row_dimensions):
            if index >= 10:
                del hoja.row_dimensions[index]
        for old_index, values in dimensions.items():
            height, hidden, outline, collapsed = values
            dim = hoja.row_dimensions[old_index + extra]
            dim.height, dim.hidden, dim.outlineLevel, dim.collapsed = height, hidden, outline, collapsed
        for item in merges:
            cell_range = CellRange(item)
            cell_range.shift(row_shift=extra)
            hoja.merge_cells(str(cell_range))
        for row in range(10, 9 + len(registros)):
            hoja.row_dimensions[row].height = hoja.row_dimensions[9].height
            for column in range(1, 14):
                hoja.cell(row, column)._style = copy(hoja.cell(9, column)._style)

    hoja.data_validations.dataValidation.clear()
    activity_validation = DataValidation(
        type="list",
        formula1='"ALTA USUARIO,BAJA USUARIO,RESETEO CONTRASEÑA"',
        allow_blank=False,
    )
    role_validation = DataValidation(
        type="list",
        formula1='"Usuario de consulta App,Usuario administrador"',
        allow_blank=False,
    )
    hoja.add_data_validation(activity_validation)
    hoja.add_data_validation(role_validation)
    last_row = 8 + len(registros)
    activity_validation.add(f"B9:B{last_row}")
    role_validation.add(f"C9:C{last_row}")

    for number, record in enumerate(registros, 1):
        row = number + 8
        values = (
            number, record["actividad"], record["tipo"], record["ci"], record["complemento"],
            record["nombres"], record["apellido1"], record["apellido2"],
            convertir_fecha(record["nacimiento"]), record["cargo"], record["correo"],
            record["celular"], record.get("referencia", ""),
        )
        for column, value in enumerate(values, 1):
            hoja.cell(row, column).value = value

    destino.parent.mkdir(parents=True, exist_ok=True)
    libro.save(destino)
    _restaurar_imagenes(plantilla, destino, 8 + len(registros))
    return destino

