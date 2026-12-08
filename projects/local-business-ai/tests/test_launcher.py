from pathlib import Path
import socket

from launcher import (
    APP_HOST,
    build_server_command,
    dependency_check_command,
    pick_available_port,
    port_is_available,
)


def test_launcher_picks_a_free_loopback_port_when_default_is_occupied():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        occupied_port = listener.getsockname()[1]

        selected_port = pick_available_port("127.0.0.1", preferred_port=occupied_port)

        assert selected_port != occupied_port
        assert port_is_available("127.0.0.1", selected_port)


def test_launcher_checks_dependencies_inside_venv():
    command = dependency_check_command(Path(".venv/Scripts/python.exe"))
    assert command[:2] == [str(Path(".venv/Scripts/python.exe")), "-c"]
    assert "fastapi" in command[2]
    assert "uvicorn" in command[2]


def test_launcher_starts_app_on_selected_loopback_port_without_touching_other_processes():
    command = build_server_command(Path(".venv/Scripts/python.exe"), 8123)
    assert command == [
        str(Path(".venv/Scripts/python.exe")),
        "-m",
        "uvicorn",
        "app:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8123",
        "--log-level",
        "warning",
    ]
