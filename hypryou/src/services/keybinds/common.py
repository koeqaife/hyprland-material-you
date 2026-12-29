from dataclasses import dataclass
from enum import Enum

main_mod = "SUPER"

# An action is a shell command, or one of KDE's own shortcuts: where it's from
# and what it's called there, like "kwin:Window Close"
KDE_COMPONENTS = ("kwin", "ksmserver", "kmix", "org_kde_powerdevil")


class Category(str, Enum):
    ACTIONS = "Actions"
    TOOLS = "Tools"
    WINDOWS = "Window management"
    APPS = "Applications"
    CUSTOM = "Custom"


@dataclass
class KeyBind:
    bind: tuple[str, ...]
    action: str
    description: str | None = None
    category: Category | None = None

    @property
    def id(self) -> str:
        return "_".join(self.bind)


@dataclass
class KeyBindOverride:
    id: str
    bind: tuple[str, ...] | None
    action: str | None
