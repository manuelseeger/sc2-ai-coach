import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

import click
import httpx

ROOT = Path(__file__).resolve().parent
# The port the Roam plugin polls (COACH_API in roam/sc2-cockpit/contract.ts). Not the
# API's default 8765, which the container from deploy/docker-compose.yml uses.
API_PORT = 8766
API_URL = f"http://127.0.0.1:{API_PORT}"
APP_URL = "http://127.0.0.1:8799/?app=sc2.cockpit.app"


def _api_running() -> bool:
    try:
        return httpx.get(f"{API_URL}/api/cockpit", timeout=2).is_success
    except httpx.TransportError:
        return False


def _pi_roam(*args: str) -> None:
    command = Path(os.environ["LOCALAPPDATA"]) / "Pi/install/bin/pi-roam.cmd"
    if not command.exists():
        raise click.ClickException(
            "Pi Roam is not installed: irm https://pi.dev/roam/install.ps1 | iex"
        )
    if subprocess.run([str(command), *args], cwd=ROOT).returncode != 0:
        raise click.ClickException(f"pi-roam {' '.join(args)} failed")


@click.command()
@click.option(
    "--login", is_flag=True, help="Print a link that signs this browser in to Roam"
)
@click.option("--no-browser", is_flag=True, help="Don't open the cockpit")
def main(login: bool, no_browser: bool):
    """Run the coach's API and Pi Roam, and open the cockpit. Ctrl+C stops the API."""
    if _api_running():
        raise click.ClickException(f"The cockpit's API already runs on {API_URL}")
    if not (ROOT / "webapp/dist/index.html").exists():
        raise click.ClickException(
            "Build the webapp first: cd webapp && npm install && npm run build"
        )

    _pi_roam("start")
    # No access log: the plugin polls every second
    api = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "src.api.app:app", "--no-access-log"]
        + ["--host", "127.0.0.1", "--port", str(API_PORT)],
        cwd=ROOT,
    )
    try:
        while not _api_running():
            if api.poll() is not None:
                raise click.ClickException("The coach's API did not start")
            time.sleep(0.5)
        if login:
            _pi_roam("login", "--link")
        elif not no_browser:
            webbrowser.open(APP_URL)
        api.wait()
    except KeyboardInterrupt:
        pass
    finally:
        api.terminate()


if __name__ == "__main__":
    main()
