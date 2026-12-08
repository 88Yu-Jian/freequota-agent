"""freequota-agent: a personal agent that lives on free platform quotas."""

from .agent import Agent
from .config import Config
from .errors import (
    ConfigError,
    FreeQuotaError,
    NoProviderAvailable,
    ProviderError,
    QuotaExhausted,
    ToolError,
)
from .providers.registry import build_all
from .quota import QuotaTracker
from .router import CircuitBreaker, Router
from .tools.builtin import BUILTIN_TOOLS
from .tools.registry import ToolRegistry

__version__ = "0.1.0"

__all__ = [
    "Agent",
    "CircuitBreaker",
    "Config",
    "ConfigError",
    "FreeQuotaError",
    "NoProviderAvailable",
    "ProviderError",
    "QuotaExhausted",
    "QuotaTracker",
    "Router",
    "ToolError",
    "ToolRegistry",
    "build_all",
    "__version__",
]


def create_agent(
    dotenv_path=None,
    home=None,
    prefer: str = "",
    order: str = "",
) -> Agent:
    """Build a ready-to-use agent from the local configuration."""

    config = Config.load(dotenv_path=dotenv_path, home=home)
    quota = QuotaTracker(config.usage_path)
    providers = build_all(config.providers)
    router = Router(
        providers,
        quota,
        breaker=CircuitBreaker(),
        prefer=prefer or str(config.preferences.get("prefer", "")),
        order=order or str(config.preferences.get("order", "")),
    )
    tools = ToolRegistry(BUILTIN_TOOLS)
    return Agent(config=config, quota=quota, router=router, tools=tools)
