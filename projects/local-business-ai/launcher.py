"""Windows-friendly local launcher for Local Business AI.

The launcher owns only the server process it starts. It never searches for or
terminates an existing process. If the preferred port is occupied, it chooses
an available loopback port and opens only that port after its own server is
ready.
"""

from __future__ import annotations

import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import Sequence

APP_HOST = "127.0.0.1"
PREFERRED_PORT = 8000
STARTUP_TIMEOUT_SECONDS = 30
ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv"
REQUIREMENTS_FILE = ROOT / "requirements.txt"


def app_url(port: int) -> str:
    return f"http://{APP_HOST}:{port}"


def venv_python(venv_dir: Path = VENV_DIR) -> Path:
    """Return the platform-specific Python executable in a virtualenv."""
    if sys.platform == "win32":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def dependency_check_command(python_executable: Path) -> list[str]:
    """Build a dependency probe that has no network side effects."""
    probe = "import fastapi, uvicorn, multipart"
    return [str(python_executable), "-c", probe]


def build_server_command(python_executable: Path, port: int) -> list[str]:
    return [
        str(python_executable),
        "-m",
        "uvicorn",
        "app:app",
        "--host",
        APP_HOST,
        "--port",
        str(port),
        "--log-level",
        "warning",
    ]


def port_is_available(host: str, port: int) -> bool:
    """Check whether binding the exact loopback port succeeds."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


def pick_available_port(host: str = APP_HOST, preferred_port: int = PREFERRED_PORT) -> int:
    """Prefer port 8000, otherwise ask the OS for an available loopback port."""
    if port_is_available(host, preferred_port):
        return preferred_port

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return sock.getsockname()[1]


def run_checked(command: Sequence[str], *, label: str) -> None:
    try:
        subprocess.run(command, cwd=ROOT, check=True)
    except FileNotFoundError as exc:
        raise RuntimeError(f"Не найден исполняемый файл для шага «{label}»: {exc}") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"Шаг «{label}» завершился с ошибкой (код {exc.returncode}).") from exc


def ensure_venv() -> Path:
    executable = venv_python()
    if executable.exists():
        return executable
    print("Создаю виртуальное окружение .venv…", flush=True)
    run_checked([sys.executable, "-m", "venv", str(VENV_DIR)], label="создание виртуального окружения")
    if not executable.exists():
        raise RuntimeError(f"Виртуальное окружение создано, но Python не найден: {executable}")
    return executable


def ensure_dependencies(python_executable: Path) -> None:
    probe = subprocess.run(
        dependency_check_command(python_executable),
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if probe.returncode == 0:
        print("Зависимости уже установлены.", flush=True)
        return

    print("Устанавливаю зависимости из requirements.txt…", flush=True)
    try:
        subprocess.run(
            [
                str(python_executable),
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "-r",
                str(REQUIREMENTS_FILE),
            ],
            cwd=ROOT,
            check=True,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("В виртуальном окружении не найден pip.") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            "Не удалось установить зависимости. Проверьте интернет-соединение "
            "и повторите запуск; pip вернул ошибку."
        ) from exc


def app_is_ready(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"{app_url(port)}/api/health", timeout=1) as response:
            if response.status != 200:
                return False
            body = response.read().decode("utf-8")
            normalized = body.replace(" ", "")
            return '"status":"ok"' in normalized and '"database":"ready"' in normalized
    except (OSError, urllib.error.URLError, ValueError):
        return False


def wait_for_app(process: subprocess.Popen[object], port: int) -> bool:
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        if app_is_ready(port):
            return process.poll() is None
        time.sleep(0.25)
    return False


def launch() -> int:
    try:
        port = pick_available_port()
        python_executable = ensure_venv()
        ensure_dependencies(python_executable)
    except (RuntimeError, OSError) as exc:
        print(f"Ошибка подготовки: {exc}")
        return 1

    if port != PREFERRED_PORT:
        print(f"Порт {PREFERRED_PORT} занят; выбран свободный порт {port}.", flush=True)

    url = app_url(port)
    print(f"Запускаю приложение на {url}…", flush=True)
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        process = subprocess.Popen(
            build_server_command(python_executable, port),
            cwd=ROOT,
            creationflags=creationflags,
        )
    except OSError as exc:
        print(f"Не удалось запустить сервер: {exc}")
        return 1

    if not wait_for_app(process, port):
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        print(
            "Приложение не ответило вовремя. Серверный процесс, запущенный этим launcher, "
            "остановлен; другие процессы не затрагивались."
        )
        return 1

    print(f"Приложение готово. Открываю {url}", flush=True)
    webbrowser.open(url)
    return 0


def main() -> int:
    try:
        return launch()
    except KeyboardInterrupt:
        print("Запуск отменён.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
