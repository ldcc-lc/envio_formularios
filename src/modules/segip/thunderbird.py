"""Apertura de borradores de Thunderbird con adjuntos opcionales."""

from pathlib import Path
import subprocess

from ..envio_formularios.thunderbird import buscar_thunderbird


def _quoted(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "") + '"'


def redactar(
    destinatario: str,
    asunto: str,
    cuerpo: str,
    adjuntos: list[Path] | None = None,
    formato_html: bool = True,
) -> None:
    """Prepara un borrador; el usuario revisa y envía desde Thunderbird."""
    thunderbird = buscar_thunderbird()
    parts = []
    if formato_html:
        parts.append("format=html")
    parts.extend((
        f"to={_quoted(destinatario)}",
        f"subject={_quoted(asunto)}",
        f"body={_quoted(cuerpo)}",
    ))
    files = [Path(path).resolve() for path in (adjuntos or [])]
    missing = [path for path in files if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"No existe el adjunto: {missing[0]}")
    if files:
        attachment_value = ",".join(path.as_uri() for path in files)
        parts.append(f"attachment={_quoted(attachment_value)}")
    subprocess.Popen([str(thunderbird), "-compose", ",".join(parts)])

