
import re
from pathlib import Path
from dataclasses import dataclass


# Tipos de trÃ¡mites permitidos
TIPOS_TRAMITE = {
    "ALTA",
    "COMISION",
    "DESIGNACION",
    "ROTACIONT",
    "TRANSFERENCIA",
    "PROMOCION",
    "TIPOEMP",
    "ESTRUCTURA",
    "ROTACION",
    "GENERAL",
}


# PatrÃ³n para validar correos electrÃ³nicos
PATRON_CORREO = (
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
    r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
)


@dataclass
class Formulario:
    archivo: Path
    tipo: str
    destinatario: str


def validar_correo(correo: str) -> bool:
    """
    Comprueba el formato bÃ¡sico de una direcciÃ³n
    de correo electrÃ³nico.
    """
    return bool(re.fullmatch(PATRON_CORREO, correo))




def procesar_nombre_pdf(ruta: Path) -> Formulario:
    """
    Identifica el tipo de trÃ¡mite y destinatario.

    Formatos admitidos:

    TIPO_CORREO.pdf
    CORREO.pdf -> GENERAL

    Regla de negocio:
    NingÃºn correo institucional contiene guion bajo.
    """

    if ruta.suffix.lower() != ".pdf":
        raise ValueError("El archivo no tiene extensiÃ³n PDF")

    nombre = ruta.stem.strip()
    # Quita sufijos que Windows agrega al duplicar archivos, por ejemplo " (1)".
    nombre = re.sub(r"\s*\(\d+\)$", "", nombre).strip()

    if not nombre:
        raise ValueError("El nombre del archivo estÃ¡ vacÃ­o")

    # Si contiene guion bajo, obligatoriamente
    # debe interpretarse como TIPO_CORREO.
    if "_" in nombre:

        tipo, correo = nombre.split("_", 1)

        tipo = tipo.upper().strip()
        correo = correo.strip()

        if tipo not in TIPOS_TRAMITE or tipo == "GENERAL":
            raise ValueError(
                f"Tipo de trÃ¡mite desconocido: {tipo}"
            )

        if not validar_correo(correo):
            raise ValueError(
                f"Correo electrÃ³nico invÃ¡lido: {correo}"
            )

        return Formulario(
            archivo=ruta,
            tipo=tipo,
            destinatario=correo
        )

    # Si no contiene guion bajo, corresponde a GENERAL.
    if validar_correo(nombre):

        return Formulario(
            archivo=ruta,
            tipo="GENERAL",
            destinatario=nombre
        )

    raise ValueError(
        f"Nombre de archivo invÃ¡lido: {nombre}"
    )


def obtener_formularios(carpeta: Path) -> list[Formulario]:
    """
    Lee los PDF reales de la carpeta ENTRADA,
    identifica sus tipos y destinatarios.

    Los archivos invÃ¡lidos se notifican,
    pero no detienen el procesamiento.
    """

    formularios = []

    if not carpeta.exists():
        raise FileNotFoundError(
            f"No existe la carpeta: {carpeta}"
        )

    if not carpeta.is_dir():
        raise NotADirectoryError(
            f"La ruta no corresponde a una carpeta: {carpeta}"
        )

    for archivo in sorted(carpeta.iterdir()):

        # Ignorar carpetas
        if not archivo.is_file():
            continue

        # Procesar Ãºnicamente PDF
        if archivo.suffix.lower() != ".pdf":
            continue

        try:

            formulario = procesar_nombre_pdf(archivo)

            formularios.append(formulario)

            print(
                f"[OK] {archivo.name} | "
                f"Tipo: {formulario.tipo} | "
                f"Destinatario: {formulario.destinatario}"
            )

        except ValueError as error:

            print(
                f"[ERROR] {archivo.name}: {error}"
            )

    return formularios

