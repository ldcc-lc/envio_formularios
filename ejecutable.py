from pathlib import Path
import subprocess
import sys


PROJECT_DIR = Path(__file__).resolve().parent
DEPLOY_EXE = PROJECT_DIR / "venv" / "Scripts" / "pyside6-deploy.exe"
CONFIG_FILE = PROJECT_DIR / "pysidedeploy.spec"


def main() -> int:
    if not DEPLOY_EXE.is_file():
        print(f"No se encontró el ejecutable de PySide6 Deploy: {DEPLOY_EXE}", file=sys.stderr)
        return 1
    if not CONFIG_FILE.is_file():
        print(f"No se encontró la configuración: {CONFIG_FILE}", file=sys.stderr)
        return 1

    result = subprocess.run(
        [r"venv\Scripts\pyside6-deploy.exe", "--config-file", "pysidedeploy.spec", "--force"],
        cwd=PROJECT_DIR,
        check=False,
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())