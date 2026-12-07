
from dataclasses import dataclass


@dataclass
class PlantillaCorreo:
    asunto: str
    cuerpo: str


PLANTILLAS = {

    "GENERAL": PlantillaCorreo(
        asunto="FORMULARIO DE ACCESOS",
        cuerpo="""Estimad@,

Sírvase el formulario adjunto, el cual debe remitirnos una copia escaneada firmada por este medio en formato PDF.

Agradecemos de antemano su colaboración y quedamos atentos a la recepción del formulario.

Saludos cordiales."""
    ),

    "ALTA": PlantillaCorreo(
        asunto="FORMULARIO DE ALTA DE ACCESOS",
        cuerpo="""Estimad@:

En cumplimiento de los procedimientos establecidos por el Banco, remitimos adjunto el formulario de alta correspondiente, el cual debe remitirnos una copia escaneada firmada en la primera y ultima hoja del documento por este medio en formato PDF.

Agradecemos de antemano su colaboración y quedamos atentos a la recepción del formulario.

Saludos cordiales.
"""
    ),
    "COMISION": PlantillaCorreo(
        asunto="FORMULARIO ACTUALIZACIÓN DE ACCESOS POR COMISIÓN DE TRABAJO",
        cuerpo="""Estimad@,

Sírvase el formulario adjunto por concepto de ACTUALIZACIÓN DE ACCESOS POR COMISIÓN DE TRABAJO el cual debe remitirnos una copia escaneada firmada por este medio en formato PDF.

Agradecemos de antemano su colaboración y quedamos atentos a la recepción del formulario.

Saludos cordiales."""
    ),
    "DESIGNACION": PlantillaCorreo(
        asunto="FORMULARIO DE ACTUALIZACIÓN DE ACCESOS POR DESIGNACIÓN DE CARGO INTERINO ",
        cuerpo="""Estimad@,

Sírvase el formulario adjunto por concepto de ACTUALIZACIÓN DE ACCESOS POR DESIGNACIÓN DE CARGO INTERINO el cual debe remitirnos una copia escaneada firmada por este medio en formato PDF.

Agradecemos de antemano su colaboración y quedamos atentos a la recepción del formulario.

Saludos cordiales."""
    ),

     "ROTACIONT": PlantillaCorreo(
        asunto="FORMULARIO DE ACTUALIZACIÓN DE ACCESOS POR ROTACION DE PERSONAL",
        cuerpo="""Estimad@,

Sírvase el formulario adjunto por concepto de ACTUALIZACIÓN DE ACCESOS POR ROTACION DE PERSONAL el cual debe remitirnos una copia escaneada firmada por este medio en formato PDF.

Agradecemos de antemano su colaboración y quedamos atentos a la recepción del formulario.

Saludos cordiales."""
    ),


    "TRANSFERENCIA": PlantillaCorreo(
        asunto="FORMULARIO DE ACTUALIZACIÓN DE ACCESOS POR TRANSFERENCIA DEFINITIVA",
        cuerpo="""Estimad@,

Sírvase el formulario adjunto por concepto de ACTUALIZACIÓN DE ACCESOS POR TRANSFERENCIA DEFINITIVA el cual debe remitirnos una copia escaneada firmada por este medio en formato PDF.

Agradecemos de antemano su colaboración y quedamos atentos a la recepción del formulario.

Saludos cordiales."""
    ),

    "PROMOCION": PlantillaCorreo(
        asunto="FORMULARIO DE ACTUALIZACIÓN DE ACCESOS POR PROMOCIÓN",
        cuerpo="""Estimad@,

Sírvase el formulario adjunto por concepto de ACTUALIZACIÓN DE ACCESOS POR PROMOCION el cual debe remitirnos una copia escaneada firmada por este medio en formato PDF.

Agradecemos de antemano su colaboración y quedamos atentos a la recepción del formulario.

Saludos cordiales."""
    ),

    "TIPOEMP": PlantillaCorreo(
        asunto="FORMULARIO DE ACTUALIZACIÓN DE ACCESOS POR CAMBIO DE TIPO DE EMPLEADO",
        cuerpo="""Estimad@,

Sírvase el formulario adjunto por concepto de ACTUALIZACIÓN DE ACCESOS POR CAMBIO DE TIPO DE EMPLEADO el cual debe remitirnos una copia escaneada firmada por este medio en formato PDF.

Agradecemos de antemano su colaboración y quedamos atentos a la recepción del formulario.

Saludos cordiales."""
    ),

    "ESTRUCTURA": PlantillaCorreo(
        asunto="FORMULARIO DE ACTUALIZACIÓN DE ACCESOS POR ESTRUCTURA",
        cuerpo="""Estimad@,

Sírvase el formulario adjunto por concepto de ACTUALIZACIÓN DE ACCESOS POR ESTRUCTURA el cual debe remitirnos una copia escaneada firmada por este medio en formato PDF.

Agradecemos de antemano su colaboración y quedamos atentos a la recepción del formulario.

Saludos cordiales."""
    ),

    "ROTACION": PlantillaCorreo(
        asunto="FORMULARIO DE ACTUALIZACIÓN DE ACCESOS POR ROTACION",
        cuerpo="""Estimad@,

Sírvase el formulario adjunto por concepto de ACTUALIZACIÓN DE ACCESOS POR ROTACION el cual debe remitirnos una copia escaneada firmada por este medio en formato PDF.

Agradecemos de antemano su colaboración y quedamos atentos a la recepción del formulario.

Saludos cordiales."""
    ),

}


def obtener_plantilla(tipo: str) -> PlantillaCorreo:
    """
    Obtiene la plantilla correspondiente al trámite.
    """

    tipo = tipo.upper().strip()

    plantilla = PLANTILLAS.get(tipo)

    if plantilla is None:
        raise ValueError(
            f"No existe una plantilla configurada para: {tipo}"
        )

    return plantilla
