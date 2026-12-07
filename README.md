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


## Si el enviroment ya esta creado para activarlo 
cmd.exe
.\venv\Scripts\activate
.\venv\Scripts\python.exe run_gui.py
## Para generar el nuevo ejecutable
python ejecutable.py