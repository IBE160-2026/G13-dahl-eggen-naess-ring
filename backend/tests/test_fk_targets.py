"""Slice tables reference only kernel tables (AD-21)."""

from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.registry import build_kernel
from app.shared.persistence.base import Base

# The kernel tables a slice table may point at (AD-21).
KERNEL_TARGETS = frozenset({"users", "playthroughs"})
SLICE_PREFIX = "app.features."


def _slice_of(module: str) -> str | None:
    if not module.startswith(SLICE_PREFIX):
        return None
    return module.removeprefix(SLICE_PREFIX).split(".", 1)[0]


def fk_violations(base: type[DeclarativeBase]) -> list[str]:
    """Every foreign key or relationship from a slice table to a non-kernel table.

    A slice table is a mapped class defined under `app.features.*`. String
    targets are read from the declaration, so unresolved ones count too.
    """
    violations = []
    for mapper in base.registry.mappers:
        cls = mapper.class_
        slice_name = _slice_of(cls.__module__)
        if slice_name is None:
            continue
        for table in mapper.tables:
            for fk in table.foreign_keys:
                target = fk.target_fullname.rsplit(".", 1)[0].rsplit(".", 1)[-1]
                if target not in KERNEL_TARGETS:
                    violations.append(f"{slice_name}: {table.name} -> {target} (foreign key)")
        for rel in mapper.relationships:
            target = rel.mapper.local_table.name
            if target not in KERNEL_TARGETS:
                violations.append(f"{slice_name}: {cls.__name__}.{rel.key} -> {target}")
    return violations


def test_slice_tables_point_only_at_kernel_tables() -> None:
    build_kernel()  # imports every slice, so all their models are mapped
    assert fk_violations(Base) == []


def test_fk_walk_catches_slice_to_slice_references() -> None:
    class Synthetic(DeclarativeBase):
        pass

    # Each class sets __module__ to place itself in a slice (or the kernel).

    class User(Synthetic):
        __tablename__ = "users"
        id: Mapped[int] = mapped_column(Integer, primary_key=True)

    class MoneyThing(Synthetic):
        __tablename__ = "money_things"
        __module__ = "app.features.money.models"
        id: Mapped[int] = mapped_column(Integer, primary_key=True)
        user_id: Mapped[int] = mapped_column(ForeignKey(User.id))

    class CreditThing(Synthetic):
        __tablename__ = "credit_things"
        __module__ = "app.features.credit.models"
        id: Mapped[int] = mapped_column(Integer, primary_key=True)
        user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
        # Slice -> slice, as an object and as a string target.
        money_id: Mapped[int] = mapped_column(ForeignKey(MoneyThing.id))
        work_id: Mapped[int] = mapped_column(ForeignKey("work_things.id"))
        money: Mapped[MoneyThing] = relationship()

    violations = fk_violations(Synthetic)
    assert sorted(violations) == [
        "credit: CreditThing.money -> money_things",
        "credit: credit_things -> money_things (foreign key)",
        "credit: credit_things -> work_things (foreign key)",
    ]
