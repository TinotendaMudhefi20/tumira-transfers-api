"""Transfer lifecycle.

    PENDING --> PAID
    PENDING --> FAILED
    PENDING --> CANCELLED

PAID, FAILED and CANCELLED are final. Only cancelling is exposed through the API
in this version. PAID and FAILED are listed because the database allows them and
a future payment integration will need them.
"""

PENDING = "PENDING"
PAID = "PAID"
FAILED = "FAILED"
CANCELLED = "CANCELLED"

ALL_STATUSES = (PENDING, PAID, FAILED, CANCELLED)

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    PENDING: frozenset({PAID, FAILED, CANCELLED}),
    PAID: frozenset(),
    FAILED: frozenset(),
    CANCELLED: frozenset(),
}


def can_transition(current: str, target: str) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, frozenset())


def sources_for(target: str) -> frozenset[str]:
    """Statuses a transfer may be in right before moving to ``target``."""
    return frozenset(
        current for current, targets in ALLOWED_TRANSITIONS.items() if target in targets
    )
