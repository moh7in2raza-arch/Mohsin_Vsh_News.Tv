from src.app.domain.workflow import (
    can_transition,
)


def test_prepared_to_checked_to_approved():
    assert can_transition("Draft", "Checked")
    assert can_transition("Checked", "Approved")
    assert can_transition("Checked", "Draft")
    assert not can_transition("Draft", "Approved")
    assert can_transition("Submitted", "Approved")


def test_draft_to_posted():

    assert not can_transition(
        "Draft",
        "Posted",
    )
    