"""Composition root: imports every slice and builds the one frozen kernel (AD-21)."""

from collections.abc import Callable

# Each slice's `models` module is imported here too, once the slice has one
# (`from app.features.<slice> import models as <slice>_models`, marked as an
# intentionally unused import for ruff's F401), so every table is on
# Base.metadata for Alembic and the foreign-key walk (AD-3).
# tests/test_layout.py fails when a slice's models.py is not imported.
from app.features.account import contrib as account_contrib
from app.features.account import models as account_models  # noqa: F401
from app.features.belongings import contrib as belongings_contrib
from app.features.credit import contrib as credit_contrib
from app.features.explain import contrib as explain_contrib
from app.features.life import contrib as life_contrib
from app.features.money import contrib as money_contrib
from app.features.phone import contrib as phone_contrib
from app.features.playtest import contrib as playtest_contrib
from app.features.playtest import models as playtest_models  # noqa: F401
from app.features.work import contrib as work_contrib
from app.features.year import contrib as year_contrib
from app.shared.engine.kernel import Kernel, KernelBuilder

# The kernel's tables (users, sessions, auth_attempts), for the same reason.
from app.shared.persistence import models as kernel_models  # noqa: F401

# Every slice in app/features/, with its contribute function. A test checks the
# names against the folders.
SLICES: tuple[tuple[str, Callable[[KernelBuilder], None]], ...] = (
    ("account", account_contrib.contribute),
    ("belongings", belongings_contrib.contribute),
    ("credit", credit_contrib.contribute),
    ("explain", explain_contrib.contribute),
    ("life", life_contrib.contribute),
    ("money", money_contrib.contribute),
    ("phone", phone_contrib.contribute),
    ("playtest", playtest_contrib.contribute),
    ("work", work_contrib.contribute),
    ("year", year_contrib.contribute),
)


def build_kernel() -> Kernel:
    builder = KernelBuilder()
    for name, contribute in SLICES:
        builder.add_slice(name)
        contribute(builder)
    return builder.build()
