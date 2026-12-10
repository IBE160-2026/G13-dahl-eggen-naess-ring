"""The `money` slice's section of the state (AD-21, Stories 3.1, 3.2, 3.3 and 3.5). Pure."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.shared.engine.content_model import SpendingLevel


class InterestRecord(BaseModel):
    """What the savings interest step did when `month` opened: the savings balance it
    ran on (`basis`), the yearly rate it used (`rate`) and the interest it credited
    (rule 2), 0 kr included. The interest sheet reads the rate from here, so a config
    rate changed mid-month can't make its lines disagree; a record written before the
    rate was kept has none, and the sheet falls back to the config's."""

    model_config = ConfigDict(frozen=True)

    month: int
    basis: int
    amount: int
    rate: Decimal | None = None


class LastDeposit(BaseModel):
    """The latest BSU deposit (Story 3.2): its month, the amount the player asked for and
    the amount that fit under the year's cap (worked example 14)."""

    model_config = ConfigDict(frozen=True)

    month: int
    requested: int
    accepted: int


class BsuRecord(BaseModel):
    """The BSU's record (rule 9, Story 3.2); its balance is the ledger's.

    The first deposit opens it (`opened`), and the withdrawal closes it for the rest of
    the playthrough (`closed_month`). `deposited` is what went in during the game year
    `deposit_year` (`ledger.year_of`): a deposit in a later year starts it again, so no
    reset step is needed. `deductions_received` adds up the December deductions paid,
    which the withdrawal takes back."""

    model_config = ConfigDict(frozen=True)

    opened: bool = False
    closed_month: int | None = None
    deposit_year: int | None = None
    deposited: int = 0
    deductions_received: int = 0
    last_deposit: LastDeposit | None = None


class SpendingRecord(BaseModel):
    """The spending level (rule 16, Story 3.3): `level` is in use, `chosen` the level the
    player picked this month for the next (None when unchanged). The spending step makes
    `chosen` the level when the next month opens."""

    model_config = ConfigDict(frozen=True)

    level: SpendingLevel = "normal"
    chosen: SpendingLevel | None = None


class SpentRecord(BaseModel):
    """What the spending step spent when `month` opened (Story 3.3), 0 kr included."""

    model_config = ConfigDict(frozen=True)

    month: int
    level: SpendingLevel
    amount: int


class BillsRecord(BaseModel):
    """What the fixed-cost step charged for the mobile and the transport ticket when
    `month` opened (rule 14, Story 3.3)."""

    model_config = ConfigDict(frozen=True)

    month: int
    amount: int


class UnexpectedRecord(BaseModel):
    """One planned unexpected expense (FR-24, Story 3.5): the game year it belongs to
    (`ledger.year_of`, from 0: year 0 is the first game year, months 1-12, which the
    spec and docs call «year 1»), its slot in that year (0 first), the month drawn for it and the
    expense drawn for it when the year was planned. Once its month opens, `charged` is the
    id of the expense charged (the planned one, or a general one when the planned one no
    longer fits) and `amount` its kroner; a record whose month passed before it was
    planned stays uncharged."""

    model_config = ConfigDict(frozen=True)

    year: int
    slot: int
    month: int
    expense: str
    charged: str | None = None
    amount: int = 0


class MoneySection(BaseModel):
    """The interest step's last record, the BSU's record, the spending level, what the
    spending and fixed-cost steps did last, and the unexpected expenses planned (Story
    3.5) with the game years planned. Every field has a default, so a document from before
    Story 3.1, 3.2, 3.3 or 3.5 loads with no upgrade step (AD-21)."""

    model_config = ConfigDict(frozen=True)

    interest: InterestRecord | None = None
    bsu: BsuRecord = BsuRecord()
    spending: SpendingRecord = SpendingRecord()
    spent: SpentRecord | None = None
    bills: BillsRecord | None = None
    # Every year's planned expenses, oldest first, and the game years already planned
    # (a year whose draw found no eligible expense has no record but is still planned).
    unexpected: tuple[UnexpectedRecord, ...] = ()
    unexpected_years: tuple[int, ...] = ()
