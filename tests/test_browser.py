"""
AppContext com o Edge de verdade (headless): dois sistemas, close, kill, INIT que falha
no meio e screenshots reais. Rodar com: pytest --run-browser
"""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from framework.app_context import AppContext, SystemSession
from framework.close_all_applications import close_all_applications
from framework.kill_all_processes import kill_all_processes
from helpers import Item

pytestmark = pytest.mark.browser


@pytest.fixture
def profile_dir(tmp_path):
    return tmp_path / "edge_profile"


def edge_processes_using(profile: Path) -> int:
    """Quantos processos do Edge usam o perfil temporário (só Windows)."""
    if sys.platform != "win32":
        return 0
    time.sleep(1.5)
    command = (f"(Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
               f"Where-Object {{ $_.CommandLine -like '*{profile}*' }}).Count")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", command],
                         capture_output=True, text=True).stdout.strip()
    return int(out or 0)


def open_two_systems(apps: AppContext, profile: Path, fail_second=False) -> None:
    """Como o init de um robô: sistema 1 com perfil persistente, sistema 2 em navegador comum."""
    apps.playwright = sync_playwright().start()
    persistent = apps.playwright.chromium.launch_persistent_context(str(profile), channel="msedge", headless=True)
    apps.systems["sistema_1"] = SystemSession(persistent, persistent.pages[0] if persistent.pages else persistent.new_page())
    if fail_second:
        raise RuntimeError("login failed on sistema_2")
    apps.browser = apps.playwright.chromium.launch(channel="msedge", headless=True)
    context = apps.browser.new_context()
    apps.systems["sistema_2"] = SystemSession(context, context.new_page())


@pytest.fixture
def apps(profile_dir):
    apps = AppContext()
    yield apps
    kill_all_processes({}, apps)  # garante que nenhum navegador fica aberto


def test_two_systems_open_and_close_cleanly(apps, profile_dir):
    open_two_systems(apps, profile_dir)
    apps.page("sistema_1").set_content("<h1>Sistema 1</h1>")
    apps.page("sistema_2").set_content("<h1>Sistema 2</h1>")
    assert apps.page("sistema_1").inner_text("h1") == "Sistema 1"
    assert apps.page("sistema_2").inner_text("h1") == "Sistema 2"
    assert edge_processes_using(profile_dir) > 0 or sys.platform != "win32"

    close_all_applications({}, apps)

    assert apps.is_empty()
    assert edge_processes_using(profile_dir) == 0


def test_reopen_after_close(apps, profile_dir):
    open_two_systems(apps, profile_dir)
    close_all_applications({}, apps)
    open_two_systems(apps, profile_dir)  # como um novo INIT após System Exception
    assert set(apps.systems) == {"sistema_1", "sistema_2"}


def test_close_failure_then_kill_ends_everything(apps, profile_dir):
    open_two_systems(apps, profile_dir)

    class BrokenContext:
        def close(self):
            raise RuntimeError("browser not responding")

    # O contexto real do sistema_1 fica aberto; o close "não consegue" fechá-lo
    apps.systems["sistema_1"] = SystemSession(BrokenContext(), apps.systems["sistema_1"].page)
    with pytest.raises(RuntimeError, match="sistema 'sistema_1'"):
        close_all_applications({}, apps)
    assert "sistema_2" not in apps.systems     # o outro fechou normalmente
    assert apps.playwright is not None         # mantido para o kill

    kill_all_processes({}, apps)

    assert apps.is_empty()
    assert edge_processes_using(profile_dir) == 0


def test_wrong_system_name_gives_clear_error():
    with pytest.raises(KeyError, match="Sistema 'whatsap' não foi aberto"):
        AppContext().page("whatsap")


def test_init_failing_halfway_still_closes_first_system(run_main, profile_dir):
    code, _, log = run_main(init_fn=lambda config, apps: open_two_systems(apps, profile_dir, fail_second=True))
    assert code == 1
    assert "login failed on sistema_2" in log
    assert "Fechando sistema 'sistema_1'" in log
    assert edge_processes_using(profile_dir) == 0


def test_real_screenshot_on_system_exception(run_main, profile_dir):
    def init(config, apps):
        open_two_systems(apps, profile_dir)
        apps.page("sistema_2").set_content("<h1>Tela no momento do erro</h1>")

    def fail(item):
        raise RuntimeError("selector not found")

    run_main(items=[Item(1)], process_fn=fail, init_fn=init, max_consecutive=1)

    shots = Path(os.environ["SCREENSHOT_DIR"])
    for system in ("sistema_1", "sistema_2"):
        files = list(shots.glob(f"*_ID1_{system}.png"))
        assert len(files) == 1 and files[0].stat().st_size > 1000  # imagem real, não vazia
    assert edge_processes_using(profile_dir) == 0
