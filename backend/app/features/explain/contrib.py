"""The `explain` slice's registrations into the kernel (AD-21, Story 9.1).

`backend/tests/kernel_order.txt` lists them. «Hvorfor?» is one view part, `explain`,
keyed by result and bank-entry ids, so no other slice changes for it.
"""

from app.features.explain.engine.view import ExplainPart, build_explain
from app.shared.engine.kernel import KernelBuilder


def contribute(builder: KernelBuilder) -> None:
    builder.add_view_part("explain", ExplainPart, build_explain)
