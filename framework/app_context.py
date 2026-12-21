"""
Objetos "vivos" das aplicações (Playwright, navegador, páginas).

Fica separado do config de propósito:
- config      -> configurações, carregadas uma vez do .env e que não mudam na execução.
- AppContext  -> objetos criados a cada INIT e destruídos a cada CLOSE.

Equivale às variáveis de Browser/Application declaradas no Main.xaml do
ReFramework e passadas como argumento para os workflows.
"""
from dataclasses import dataclass, field

from playwright.sync_api import Browser, BrowserContext, Page, Playwright


@dataclass
class SystemSession:
    """Um sistema/site usado pelo robô: sua sessão isolada (cookies, login) e sua aba."""
    context: BrowserContext
    page: Page


@dataclass
class AppContext:
    """
    Criado uma vez pelo main e preenchido pelo init_all_applications a cada INIT.

    - playwright: o "motor" do Playwright (um por robô).
    - browser:    navegador compartilhado pelos sistemas NÃO persistentes (opcional).
    - systems:    um SystemSession por sistema, pelo nome. Ex.: apps.systems["whatsapp"].page

    Registre cada sistema em `systems` logo após abri-lo: se a abertura do sistema
    seguinte falhar, o close/kill ainda sabe o que precisa ser fechado.
    """
    playwright: Playwright | None = None
    browser: Browser | None = None
    systems: dict[str, SystemSession] = field(default_factory=dict)

    def page(self, system_name: str) -> Page:
        """Atalho para a aba de um sistema, com erro claro se o nome não existir."""
        try:
            return self.systems[system_name].page
        except KeyError:
            available = ", ".join(self.systems) or "nenhum"
            raise KeyError(
                f"Sistema '{system_name}' não foi aberto no InitAllApplications. "
                f"Sistemas abertos: {available}."
            ) from None

    def is_empty(self) -> bool:
        return self.playwright is None and self.browser is None and not self.systems

    def reset(self) -> None:
        """Esquece todos os objetos (usar só depois de fechá-los ou encerrá-los)."""
        self.systems.clear()
        self.browser = None
        self.playwright = None
