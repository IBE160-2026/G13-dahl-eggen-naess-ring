"""The `work` slice's section of the state (AD-21, Story 6.3). Pure."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.shared.engine.content_model import JobOption


class Job(BaseModel):
    """A job the player took (FR-47): its FR-18 option, its weekly hours (config's, a
    quoted decimal), the first month it runs (the month after it was taken) and its last
    (the month it was quit or replaced in; None while it is held), and the choice record
    taking it made (`choice:<seq>`, FR-48)."""

    model_config = ConfigDict(frozen=True)

    option: JobOption
    weekly_hours: Decimal
    start_month: int
    end_month: int | None = None
    choice_seq: int

    @property
    def held(self) -> bool:
        """Taken and not quit (nor replaced)."""
        return self.end_month is None

    def runs_in(self, month: int) -> bool:
        """Whether the job runs, and is paid, in `month`."""
        return self.start_month <= month and (self.end_month is None or month <= self.end_month)


class WageRecord(BaseModel):
    """What the income step paid when `month` opened (rule 10): the wage in whole kroner,
    and the hours it paid for in twelfths of an hour (weekly hours × 52, at most 12 × the
    monthly cap), exact, which rule 12's weekly work hours read."""

    model_config = ConfigDict(frozen=True)

    month: int
    amount: int
    paid_twelfths: Decimal = Decimal(0)


class TaxRecord(BaseModel):
    """What the tax step charged when `month` opened (rule 3, Story 6.5): the increase in
    the year's tax, in whole kroner, above 0 (a month with none has no record)."""

    model_config = ConfigDict(frozen=True)

    month: int
    amount: int


class WorkSection(BaseModel):
    """The jobs taken, oldest first, every wage paid and every tax charged, oldest first.
    Every field has a default, so a document from before Story 6.3 (or 6.5) loads with no
    upgrade step (AD-21)."""

    model_config = ConfigDict(frozen=True)

    jobs: tuple[Job, ...] = ()
    wages: tuple[WageRecord, ...] = ()
    taxes: tuple[TaxRecord, ...] = ()
