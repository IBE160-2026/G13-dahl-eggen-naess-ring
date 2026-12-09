"""The `playtest` slice's registrations into the kernel (AD-21).

Every hook is always registered: `build_kernel()` takes no settings, so sign-up runs the
guard, and the pipeline takes the record lock and runs the records hook, only while
PLAYTEST_RECORDS is on (AD-15, Stories 1.8 and 10.1). `delete_account` always runs the
deletion hook and passes the switch on in `DeletedUser`, so a record never outlives its
account. The CLI commands refuse while the switch is off.
"""

from app.features.playtest import cli, records
from app.features.playtest.guard import sign_up_guard
from app.shared.engine.kernel import KernelBuilder

SIGN_UP_GUARD_ORDER = 10
ON_ACTION_ORDER = 10
RECORD_LOCK_ORDER = 10
ON_ACCOUNT_DELETED_ORDER = 10


def contribute(builder: KernelBuilder) -> None:
    builder.add_sign_up_guard(SIGN_UP_GUARD_ORDER, sign_up_guard)
    builder.add_on_action(ON_ACTION_ORDER, records.on_action)
    builder.add_lock(RECORD_LOCK_ORDER, records.lock)
    builder.add_on_account_deleted(ON_ACCOUNT_DELETED_ORDER, records.on_account_deleted)
    builder.add_cli_command(cli.COMMAND, cli.HELP, cli.configure, cli.run)
