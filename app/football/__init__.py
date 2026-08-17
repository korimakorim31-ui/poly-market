"""Football statistics providers.

Status: DISABLED in free mode.

This deployment uses only:
- Polymarket public Gamma/CLOB APIs
- Telegram Bot API

Paid or key-gated football web APIs are not configured and are not faked.
"""

from abc import ABC, abstractmethod


class FootballDataProvider(ABC):
    name: str
    status: str = "disabled"

    @abstractmethod
    async def health(self) -> dict[str, str]:
        raise NotImplementedError
