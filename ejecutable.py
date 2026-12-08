from pathlib import Path
import subprocess
import sys


PROJECT_DIR = Path(__file__).resolve().parent
BUILD_PYTHON = Path(sys.executable).resolve()
CONFIG_FILE = PROJECT_DIR / "pysidedeploy.spec"
OUTPUT_DIR = PROJECT_DIR / "dist"


def get_venv_base_python() -> Path | None:
    result = subprocess.run(
        [str(BUILD_PYTHON), "-c", "import sys; print(sys.base_prefix)"],
        cwd=PROJECT_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None

    base_python = Path(result.stdout.strip()) / "python.exe"
    return base_python if base_python.is_file() else None


def main() -> int:
    try:
        import PySide6
    except ImportError:
        print(
            f"PySide6 no esta instalado en este entorno de Python: {BUILD_PYTHON}",
            file=sys.stderr,
        )
        print(
            f'Instala las dependencias con: "{BUILD_PYTHON}" -m pip install -r requirements.txt',
            file=sys.stderr,
        )
        return 1

    deploy_script = Path(PySide6.__file__).resolve().parent / "scripts" / "deploy.py"
    if not deploy_script.is_file():
        print(f"No se encontro el script de PySide6 Deploy: {deploy_script}", file=sys.stderr)
        return 1
    if not CONFIG_FILE.is_file():
        print(f"No se encontro la configuracion: {CONFIG_FILE}", file=sys.stderr)
        return 1

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    base_python = get_venv_base_python()
    if base_python is not None:
        pip_check = subprocess.run(
            [str(base_python), "-m", "pip", "--version"],
            cwd=PROJECT_DIR,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if pip_check.returncode != 0:
            print(
                f"Falta pip en el Python base que Nuitka necesita para descargar Zig: {base_python}",
                file=sys.stderr,
            )
            print(
                f'Repara pip con: & "{base_python}" -m ensurepip --upgrade',
                file=sys.stderr,
            )
            return 1

    result = subprocess.run(
        [str(BUILD_PYTHON), str(deploy_script), "--config-file", str(CONFIG_FILE), "--force"],
        cwd=PROJECT_DIR,
        check=False,
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
