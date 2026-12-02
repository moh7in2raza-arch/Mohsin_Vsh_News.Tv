from src.app.domain.security import permissions as P
from src.app.ui.dashboard_view import DashboardView
from src.app.ui.main_window import _MODULE_REGISTRY
from src.app.ui.vouchers_view import VouchersView


def test_purchase_vouchers_are_registered_in_dashboard_and_main_window():
    transaction_items = next(
        module["items"]
        for module in DashboardView.MODULES
        if module["title"] == "Transactions"
    )
    assert "Purchase" in transaction_items

    route = _MODULE_REGISTRY["Purchase"]
    assert route[0] == P.VOUCHER_VIEW
    assert route[2] == "Purchase Vouchers"
    assert route[3] is VouchersView
