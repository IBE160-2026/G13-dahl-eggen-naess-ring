"""The `money` slice's section of the state (AD-21, Story 3.1). Pure."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict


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


class MoneySection(BaseModel):
    """The interest step's last record. Every field has a default, so a document from
    before Story 3.1 loads with no upgrade step (AD-21)."""

    model_config = ConfigDict(frozen=True)

    interest: InterestRecord | None = None
