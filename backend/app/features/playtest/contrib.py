"""The `playtest` slice's registrations into the kernel (AD-21).

The guard is always registered: `build_kernel()` takes no settings, so sign-up runs
it only while PLAYTEST_RECORDS is on (AD-15, Story 1.8). The CLI commands refuse
while it is off.
"""

from app.features.playtest import cli
from app.features.playtest.guard import sign_up_guard
from app.shared.engine.kernel import KernelBuilder

SIGN_UP_GUARD_ORDER = 10


def contribute(builder: KernelBuilder) -> None:
    builder.add_sign_up_guard(SIGN_UP_GUARD_ORDER, sign_up_guard)
    builder.add_cli_command(cli.COMMAND, cli.HELP, cli.configure, cli.run)
