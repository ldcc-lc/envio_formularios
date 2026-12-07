
import subprocess
from pathlib import Path


THUNDERBIRD_EXE = Path(
    r"C:\Program Files\Mozilla Thunderbird\thunderbird.exe"
)


def buscar_thunderbird() -> Path:
    """Verifica la instalación de Thunderbird."""

    if not THUNDERBIRD_EXE.is_file():
        raise FileNotFoundError(
            f"No se encontró Thunderbird: {THUNDERBIRD_EXE}"
        )

    return THUNDERBIRD_EXE


def preparar_correo(
    destinatario: str,
    asunto: str,
    cuerpo: str,
    archivo_pdf: Path
) -> None:
    """
    Abre una ventana de redacción con:
    destinatario, asunto, cuerpo y PDF adjunto.

    No envía el correo automáticamente.
    """

    archivo_pdf = archivo_pdf.resolve()

    if not archivo_pdf.is_file():
        raise FileNotFoundError(
            f"No existe el PDF: {archivo_pdf}"
        )

    if archivo_pdf.suffix.lower() != ".pdf":
        raise ValueError("El archivo adjunto debe ser PDF")

    thunderbird = buscar_thunderbird()

    comando = [
        str(thunderbird),
        "-compose",
        (
            f'to="{destinatario}",'
            f'subject="{asunto}",'
            f'body="{cuerpo}",'
            f'attachment="{archivo_pdf.as_uri()}"'
        )
    ]

    subprocess.Popen(comando)

    print("[OK] Ventana de Thunderbird solicitada.")
    print(f"[OK] Destinatario: {destinatario}")
    print("[INFO] El envío requiere confirmación manual.")
