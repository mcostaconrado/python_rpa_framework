"""
Funções para ler configurações do .env com validação e mensagens claras.
Usadas pelo init_all_settings e pelo logger (que é configurado antes do INIT).
"""
import os
from pathlib import Path

# Pasta raiz do projeto (onde fica o main.py). Caminhos relativos do .env são
# resolvidos a partir dela, e não da pasta atual: um agendador (ex.: Task Scheduler)
# pode iniciar o robô com a pasta atual em C:\Windows\System32.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Valor de exemplo do .env.example: se continuar no .env, a configuração não foi preenchida.
_PLACEHOLDER_PREFIX = "INSIRA_AQUI"


def env_get(name: str) -> str | None:
    """Lê a variável de ambiente. Vazia ou com valor de exemplo conta como não definida."""
    value = os.getenv(name)
    if value is None:
        return None
    value = value.strip()
    if not value or value.upper().startswith(_PLACEHOLDER_PREFIX):
        return None
    return value


def env_required(name: str) -> str:
    """Configuração obrigatória: falha com mensagem clara se não estiver no .env."""
    value = env_get(name)
    if value is None:
        raise ValueError(f"Configuração obrigatória '{name}' não definida no .env.")
    return value


def env_optional(name: str, default: str | None = None) -> str | None:
    value = env_get(name)
    return default if value is None else value


def env_int(name: str, default: int, minimum: int) -> int:
    """Número inteiro opcional, com valor padrão e valor mínimo."""
    raw = env_get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(
            f"Configuração '{name}' deve ser um número inteiro (valor atual: '{raw}')."
        ) from None
    if value < minimum:
        raise ValueError(f"Configuração '{name}' deve ser no mínimo {minimum} (valor atual: {value}).")
    return value


def env_float(name: str, default: float, minimum: float) -> float:
    """Número decimal opcional, com valor padrão e valor mínimo."""
    raw = env_get(name)
    if raw is None:
        return default
    try:
        value = float(raw.replace(",", "."))
    except ValueError:
        raise ValueError(
            f"Configuração '{name}' deve ser um número (valor atual: '{raw}')."
        ) from None
    if value < minimum:
        raise ValueError(f"Configuração '{name}' deve ser no mínimo {minimum} (valor atual: {value}).")
    return value


def env_bool(name: str, default: bool) -> bool:
    """Verdadeiro/falso opcional: aceita true/false, 1/0, sim/não, yes/no."""
    raw = env_get(name)
    if raw is None:
        return default
    value = raw.lower()
    if value in ("true", "1", "sim", "s", "yes", "y"):
        return True
    if value in ("false", "0", "não", "nao", "n", "no"):
        return False
    raise ValueError(f"Configuração '{name}' deve ser true ou false (valor atual: '{raw}').")


def resolve_path(value: str) -> Path:
    """Caminho do .env: absoluto como está; relativo, a partir da raiz do projeto."""
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path
