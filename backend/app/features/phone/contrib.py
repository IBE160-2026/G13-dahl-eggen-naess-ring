"""The `phone` slice's registrations into the kernel (AD-21, Story 5.1).

Orders are unique within each point; `backend/tests/kernel_order.txt` lists them.
"""

from app.features.phone.engine.section import PhoneSection
from app.features.phone.engine.view import PhonePart, build_phone
from app.shared.engine.kernel import KernelBuilder

SECTION_ORDER = 40


def contribute(builder: KernelBuilder) -> None:
    builder.add_state_section("phone", PhoneSection, SECTION_ORDER)
    builder.add_view_part("phone", PhonePart, build_phone)
