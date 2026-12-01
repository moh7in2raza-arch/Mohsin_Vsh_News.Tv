from datetime import date
from decimal import Decimal

import pymupdf
import pytest

from src.app.application.dto import (
    CompanyProfile,
    VoucherDetail,
    VoucherLineRow,
    VoucherRow,
)
from src.app.application.services.voucher_v2_pdf_service import (
    VoucherV2PdfError,
    VoucherV2PdfService,
)


def _line(account_id, code, name, debit, credit, description):
    return VoucherLineRow(
        account_id=account_id,
        account_code=code,
        account_name=name,
        debit=Decimal(debit),
        credit=Decimal(credit),
        description=description,
    )


def _voucher(lines):
    return VoucherDetail(
        header=VoucherRow(
            id=1,
            voucher_no="PV-2026-000123",
            voucher_date=date(2026, 12, 1),
            narration="Monthly office expenses",
            status="Approved",
            debit=sum((line.debit for line in lines), Decimal("0.00")),
            credit=sum((line.credit for line in lines), Decimal("0.00")),
            party_name="Office Supplies Co.",
            voucher_type="Payment",
            reference_no="INV-2026-77",
        ),
        lines=lines,
    )


def _company():
    return CompanyProfile(
        company_name="VSH NEWS TV",
        address="Karachi, Pakistan",
        phone="+92-21-555-0100",
        email="accounts@example.test",
        website="www.example.test",
        logo_path=None,
    )


def test_generates_standalone_a4_voucher_with_required_fields(tmp_path):
    voucher = _voucher([
        _line(1, "5400", "Office Supplies", "123.45", "0", "Printer paper"),
        _line(2, "1000", "Cash in Hand", "0", "123.45", "Cash payment"),
    ])
    output = tmp_path / "voucher-v2.pdf"

    VoucherV2PdfService().generate(voucher, _company(), output)

    with pymupdf.open(output) as document:
        assert document.page_count == 1
        page = document[0]
        assert page.rect.width == pytest.approx(595, abs=1)
        assert page.rect.height == pytest.approx(842, abs=1)
        text = page.get_text()
        for expected in (
            "VSH NEWS TV",
            "PAYMENT VOUCHER",
            "PV-2026-000123",
            "01 Dec 2026",
            "INV-2026-77",
            "Office Supplies Co.",
            "Monthly office expenses",
            "Office Supplies",
            "Printer paper",
            "Debit",
            "Credit",
            "Total Debit",
            "Total Credit",
            "Total Amount",
            "123.45",
            "Prepared By",
            "Checked By",
            "Approved By",
        ):
            assert expected in text
        assert "accounts.example.test" not in text
        assert "Payee/Received From" in text


def test_paginates_and_places_totals_and_signatures_on_final_page(tmp_path):
    lines = []
    for index in range(6):
        lines.extend((
            _line(index * 2 + 1, f"D{index}", f"Debit {index}", "10", "0", ""),
            _line(index * 2 + 2, f"C{index}", f"Credit {index}", "0", "10", ""),
        ))
    output = tmp_path / "voucher-v2-multipage.pdf"

    VoucherV2PdfService().generate(_voucher(lines), _company(), output)

    with pymupdf.open(output) as document:
        assert document.page_count == 2
        assert "Page 1 of 2" in document[0].get_text()
        assert "Page 2 of 2" in document[1].get_text()
        assert "Total Amount" not in document[0].get_text()
        assert "Total Amount" in document[1].get_text()
        assert "Approved By" in document[1].get_text()


def test_refuses_unbalanced_voucher(tmp_path):
    voucher = _voucher([
        _line(1, "5400", "Office Supplies", "123.45", "0", "Printer paper"),
        _line(2, "1000", "Cash in Hand", "0", "100", "Cash payment"),
    ])

    with pytest.raises(VoucherV2PdfError, match="do not balance"):
        VoucherV2PdfService().generate(
            voucher,
            _company(),
            tmp_path / "unbalanced.pdf",
        )
