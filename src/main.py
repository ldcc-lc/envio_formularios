
from pathlib import Path
import time

from .modules.envio_formularios.procesador import obtener_formularios
from .modules.envio_formularios.plantillas import obtener_plantilla
from .modules.envio_formularios.thunderbird import preparar_correo


# Directorio principal del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Carpeta donde se colocan los PDF
CARPETA_ENTRADA = BASE_DIR / "ENTRADA"


def main():

    print("\n" + "=" * 65)
    print("             ENVIO_FORMULARIOS")
    print("=" * 65)

    print("\n[INFO] Buscando formularios...")

    try:
        formularios = obtener_formularios(CARPETA_ENTRADA)

    except (FileNotFoundError, NotADirectoryError) as error:
        print(f"\n[ERROR] {error}")
        return

    if not formularios:
        print("\n[INFO] No se encontraron formularios vÃ¡lidos.")
        return

    print(f"\n[OK] Formularios identificados: {len(formularios)}")

    # Mostrar resumen antes de abrir Thunderbird
    print("\n" + "-" * 65)
    print("RESUMEN DE ENVÃOS")
    print("-" * 65)

    for numero, formulario in enumerate(formularios, start=1):

        plantilla = obtener_plantilla(formulario.tipo)

        print(f"\n{numero}. ARCHIVO: {formulario.archivo.name}")
        print(f"   TIPO: {formulario.tipo}")
        print(f"   DESTINATARIO: {formulario.destinatario}")
        print(f"   ASUNTO: {plantilla.asunto}")

    print("\n" + "=" * 65)

    confirmacion = input(
        "\nÂ¿Deseas abrir todas las ventanas de Thunderbird? (S/N): "
    ).strip().upper()

    if confirmacion != "S":
        print("\n[INFO] OperaciÃ³n cancelada.")
        return

    # Preparar todos los correos
    exitosos = 0
    errores = 0

    print("\n[INFO] Preparando ventanas de Thunderbird...")

    for numero, formulario in enumerate(formularios, start=1):

        try:

            plantilla = obtener_plantilla(formulario.tipo)

            print(
                f"\n[INFO] Preparando correo "
                f"{numero} de {len(formularios)}..."
            )

            preparar_correo(
                destinatario=formulario.destinatario,
                asunto=plantilla.asunto,
                cuerpo=plantilla.cuerpo,
                archivo_pdf=formulario.archivo
            )

            exitosos += 1

            # Pausa entre solicitudes a Thunderbird
            time.sleep(2)

        except (ValueError, FileNotFoundError, OSError) as error:

            print(
                f"\n[ERROR] {formulario.archivo.name}: {error}"
            )

            errores += 1

    print("\n" + "=" * 65)
    print("RESUMEN FINAL")
    print("=" * 65)

    print(f"Ventanas preparadas: {exitosos}")
    print(f"Errores: {errores}")
    print(f"Total procesado: {len(formularios)}")

    print("\n[INFO] Recuerda revisar y enviar manualmente cada correo.")
    print("=" * 65)


if __name__ == "__main__":
    main()

