import logging
import re
from datetime import datetime
from pathlib import Path

from framework.app_context import AppContext

log = logging.getLogger(__name__)

_SCREENSHOT_TIMEOUT_MS = 5000


def take_screenshots(apps: AppContext, screenshot_dir: Path, label: str) -> list[Path]:
    """
    Equivalente ao TakeScreenshot.xaml.
    Tira um screenshot da aba de cada sistema aberto no AppContext e registra o
    caminho no log. Deve ser chamado ANTES do close_all_applications.

    Nunca lança exceção: cada screenshot tem seu próprio try e um timeout curto,
    para que uma página travada não trave o robô.
    `label` entra no nome do arquivo (ex.: "ID123" ou "INIT").
    """
    if not apps.systems:
        log.info("[TakeScreenshot] Nenhum sistema aberto: screenshot não realizado.")
        return []

    saved: list[Path] = []
    timestamp = f"{datetime.now():%Y-%m-%d_%H%M%S}"
    safe_label = re.sub(r"[^\w\-]", "_", label)

    try:
        screenshot_dir.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        log.warning("[TakeScreenshot] Não foi possível criar a pasta '%s': %s", screenshot_dir, e)
        return saved

    for name, session in list(apps.systems.items()):
        safe_name = re.sub(r"[^\w\-]", "_", name)
        path = screenshot_dir / f"{timestamp}_{safe_label}_{safe_name}.png"
        try:
            session.page.screenshot(path=str(path), timeout=_SCREENSHOT_TIMEOUT_MS)
            saved.append(path)
            log.info("[TakeScreenshot] Sistema '%s': %s", name, path)
        except Exception as e:
            log.warning("[TakeScreenshot] Falha no screenshot do sistema '%s': %s", name, e)

    return saved
