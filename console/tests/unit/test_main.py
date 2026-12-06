from __future__ import annotations

from unittest.mock import patch

from console.main import main


def test_main_starts_http_server(monkeypatch) -> None:
    monkeypatch.setenv("CONSOLE_HOST", "127.0.0.1")
    monkeypatch.setenv("CONSOLE_PORT", "8501")

    with (
        patch("console.main.load_dotenv") as load_dotenv,
        patch("console.main.setup_logging") as setup_logging,
        patch("console.main.uvicorn.run") as run_server,
    ):
        main()

    load_dotenv.assert_called_once_with()
    setup_logging.assert_called_once_with()

    run_server.assert_called_once_with(
        "console.api.app:app",
        host="127.0.0.1",
        port=8501,
        workers=1,
        proxy_headers=False,
    )
