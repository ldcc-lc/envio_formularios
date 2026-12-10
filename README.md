## Módulo SEGIP
La aplicación incluye generación F-512, solicitudes de firma y borradores de credenciales. Thunderbird abre los correos para revisión y no los envía automáticamente.

# Envío de formularios

Aplicación de escritorio para revisar archivos PDF, preparar borradores en Thunderbird y crear solicitudes SEGIP. Los correos quedan abiertos para revisión; la aplicación no los envía automáticamente.

## Requisitos

- Windows 10 o posterior.
- Python 3.11 o posterior.
- Thunderbird instalado y configurado. Para usar la firma institucional, configura la cuenta de Accesosti como remitente predeterminado.

## Instalación y ejecución

Abre PowerShell en la carpeta raíz del proyecto (`Envio_Formularios`) y ejecuta:

```powershell
py -3 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe run_gui.py
```

## Si el entorno ya está creado

```powershell
.\venv\Scripts\activate
.\venv\Scripts\python.exe run_gui.py
```

Al clonar el repositorio o extraer un ZIP en otra ruta, crea el entorno virtual en esa ubicación e instala `requirements.txt`; no reutilices una carpeta `venv` copiada desde otra ruta. `ejecutable.py` usa el intérprete activo para generar el ejecutable.

## Para generar el ejecutable

Nuitka usa Zig como compilador en Windows con Python 3.13 o posterior. Si aparece `No module named pip`, restaura pip en el Python base que se usó para crear el entorno virtual:

```powershell
py -3 -m ensurepip --upgrade
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe ejecutable.py
```

## Módulo Plantillas

El módulo Plantillas permite elegir entre nueve sistemas, ingresar los datos en una tabla y preparar un borrador HTML de Thunderbird por fila completa. El sistema seleccionado se usa como asunto, la imagen generada se inserta en el cuerpo y el destinatario queda vacío.
