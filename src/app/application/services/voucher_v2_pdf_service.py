from __future__ import annotations

import math
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pymupdf

from src.app.application.dto import CompanyProfile, VoucherDetail

_PROTECTED_TEMPLATE = Path(
    "docs/templates/vouchers/Voucher New (2026_09_25 07_06_34 UTC).pdf"
)
_PAGE_WIDTH = 595
_PAGE_HEIGHT = 842
_LEFT = 40
_RIGHT = 555
_ROWS_PER_PAGE = 10
_ROW_HEIGHT = 29
_TABLE_TOP = 286
_COLUMNS = (40, 190, 385, 470, 555)


class VoucherV2PdfError(Exception):
    pass


def _resource_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[4]


def _amount(value) -> Decimal:
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as ex:
        raise VoucherV2PdfError("Voucher contains an invalid amount") from ex
    if not amount.is_finite() or amount < 0:
        raise VoucherV2PdfError("Voucher amounts must be finite and non-negative")
    return amount


def _formatted_amount(value: Decimal) -> str:
    return f"{value:,.2f}"


class VoucherV2PdfService:
    """Generates a standalone A4 voucher without using the approved PDF template."""

    def generate(
        self,
        voucher: VoucherDetail,
        company: CompanyProfile,
        output_path: Path,
    ) -> Path:
        output_path = Path(output_path)
        protected_template = _resource_root() / _PROTECTED_TEMPLATE
        if output_path.resolve() == protected_template.resolve():
            raise VoucherV2PdfError("The approved voucher template cannot be overwritten")
        if not voucher.lines:
            raise VoucherV2PdfError("Cannot generate a voucher PDF without line items")

        debits = sum((_amount(line.debit) for line in voucher.lines), Decimal("0.00"))
        credits = sum((_amount(line.credit) for line in voucher.lines), Decimal("0.00"))
        if debits != credits:
            raise VoucherV2PdfError("Voucher debit and credit totals do not balance")
        if debits == 0:
            raise VoucherV2PdfError("Voucher total cannot be zero")

        logo_path = self._resolve_logo(company.logo_path)
        page_count = math.ceil(len(voucher.lines) / _ROWS_PER_PAGE)
        try:
            with pymupdf.open() as document:
                for page_number in range(1, page_count + 1):
                    start = (page_number - 1) * _ROWS_PER_PAGE
                    lines = voucher.lines[start:start + _ROWS_PER_PAGE]
                    page = document.new_page(
                        width=_PAGE_WIDTH,
                        height=_PAGE_HEIGHT,
                    )
                    self._draw_page(
                        page,
                        voucher,
                        company,
                        logo_path,
                        lines,
                        debits,
                        credits,
                        page_number,
                        page_count,
                    )

                document.set_metadata({
                    "title": (
                        f"{voucher.header.voucher_type} Voucher "
                        f"{voucher.header.voucher_no} (V2)"
                    ),
                    "author": "",
                    "subject": "",
                    "keywords": "",
                    "creator": "VSH NEWS TV ERP",
                    "producer": "PyMuPDF",
                    "creationDate": "",
                    "modDate": "",
                })
                output_path.parent.mkdir(parents=True, exist_ok=True)
                document.save(output_path, garbage=4, deflate=True)
        except VoucherV2PdfError:
            raise
        except Exception as ex:
            raise VoucherV2PdfError(f"Could not generate voucher PDF V2: {ex}") from ex
        return output_path

    def _resolve_logo(self, logo_path: str | None) -> Path | None:
        if not logo_path:
            return None
        configured_path = Path(logo_path)
        candidates = (
            (configured_path,)
            if configured_path.is_absolute()
            else (
                _resource_root() / configured_path,
                Path.cwd() / configured_path,
            )
        )
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        raise VoucherV2PdfError(f"Configured company logo was not found: {logo_path}")

    def _draw_page(
        self,
        page,
        voucher: VoucherDetail,
        company: CompanyProfile,
        logo_path: Path | None,
        lines,
        total_debit: Decimal,
        total_credit: Decimal,
        page_number: int,
        page_count: int,
    ) -> None:
        page.draw_rect(
            pymupdf.Rect(0, 0, _PAGE_WIDTH, _PAGE_HEIGHT),
            color=(1, 1, 1),
            fill=(1, 1, 1),
        )
        if logo_path is not None:
            page.insert_image(
                pymupdf.Rect(40, 32, 108, 98),
                filename=str(logo_path),
                keep_proportion=True,
            )

        company_left = 120 if logo_path is not None else _LEFT
        self._insert_text(
            page,
            pymupdf.Rect(company_left, 34, _RIGHT, 56),
            company.company_name,
            15,
            10,
            bold=True,
        )
        details = [
            company.address,
            " | ".join(
                value for value in (company.phone, company.email) if value
            ),
            company.website,
        ]
        detail_y = 59
        for detail in details:
            if detail:
                self._insert_text(
                    page,
                    pymupdf.Rect(company_left, detail_y, _RIGHT, detail_y + 13),
                    detail,
                    8,
                    6,
                )
                detail_y += 14

        header = voucher.header
        self._insert_text(
            page,
            pymupdf.Rect(_LEFT, 106, _RIGHT, 132),
            f"{header.voucher_type.upper()} VOUCHER",
            15,
            12,
            bold=True,
            align=pymupdf.TEXT_ALIGN_CENTER,
        )
        page.draw_line((_LEFT, 137), (_RIGHT, 137), color=(0.12, 0.25, 0.38), width=1.2)

        self._section_title(page, "Voucher Information", 145)
        info = (
            ("Voucher Number", header.voucher_no, 40, 155, 290, 183),
            ("Voucher Date", header.voucher_date.strftime("%d %b %Y"), 305, 155, 555, 183),
            ("Reference Number", header.reference_no or "", 40, 187, 290, 215),
            ("Payee/Received From", header.party_name or "", 305, 187, 555, 215),
        )
        for label, value, x0, y0, x1, y1 in info:
            self._field(page, label, value, pymupdf.Rect(x0, y0, x1, y1))

        self._section_title(page, "Narration", 226)
        page.draw_rect(
            pymupdf.Rect(_LEFT, 236, _RIGHT, 272),
            color=(0.68, 0.73, 0.78),
            width=0.6,
        )
        self._insert_text(
            page,
            pymupdf.Rect(48, 243, 547, 267),
            header.narration or "",
            9,
            7,
        )

        self._section_title(page, "Ledger Entries", 277)
        table_header = pymupdf.Rect(_LEFT, _TABLE_TOP, _RIGHT, _TABLE_TOP + 24)
        page.draw_rect(
            table_header,
            color=(0.12, 0.25, 0.38),
            fill=(0.12, 0.25, 0.38),
        )
        for index, title in enumerate(
            ("Account Head", "Narration", "Debit", "Credit")
        ):
            self._insert_text(
                page,
                pymupdf.Rect(
                    _COLUMNS[index] + 5,
                    _TABLE_TOP + 6,
                    _COLUMNS[index + 1] - 5,
                    _TABLE_TOP + 21,
                ),
                title,
                8,
                7,
                bold=True,
                color=(1, 1, 1),
                align=(
                    pymupdf.TEXT_ALIGN_RIGHT
                    if title in {"Debit", "Credit"}
                    else pymupdf.TEXT_ALIGN_LEFT
                ),
            )

        row_top = _TABLE_TOP + 24
        for index, line in enumerate(lines):
            top = row_top + index * _ROW_HEIGHT
            bottom = top + _ROW_HEIGHT
            page.draw_rect(
                pymupdf.Rect(_LEFT, top, _RIGHT, bottom),
                color=(0.72, 0.76, 0.8),
                fill=(0.97, 0.98, 0.99) if index % 2 == 0 else (1, 1, 1),
                width=0.5,
            )
            for x in _COLUMNS[1:-1]:
                page.draw_line((x, top), (x, bottom), color=(0.72, 0.76, 0.8), width=0.5)

            self._insert_text(
                page,
                pymupdf.Rect(_COLUMNS[0] + 5, top + 4, _COLUMNS[1] - 5, bottom - 3),
                f"{line.account_code} | {line.account_name}",
                8,
                6,
            )
            self._insert_text(
                page,
                pymupdf.Rect(_COLUMNS[1] + 5, top + 4, _COLUMNS[2] - 5, bottom - 3),
                line.description or "",
                8,
                6,
            )
            for start, end, amount in (
                (_COLUMNS[2], _COLUMNS[3], _amount(line.debit)),
                (_COLUMNS[3], _COLUMNS[4], _amount(line.credit)),
            ):
                self._insert_text(
                    page,
                    pymupdf.Rect(start + 5, top + 4, end - 7, bottom - 3),
                    _formatted_amount(amount),
                    8,
                    6,
                    align=pymupdf.TEXT_ALIGN_RIGHT,
                )

        if page_number == page_count:
            self._draw_totals(page, total_debit, total_credit)
            self._draw_signatures(page)

        self._insert_text(
            page,
            pymupdf.Rect(40, 810, _RIGHT, 824),
            f"Voucher {header.voucher_no}  |  Page {page_number} of {page_count}",
            8,
            7,
            color=(0.35, 0.39, 0.43),
        )

    def _draw_totals(
        self,
        page,
        total_debit: Decimal,
        total_credit: Decimal,
    ) -> None:
        self._section_title(page, "Totals", 620)
        page.draw_rect(
            pymupdf.Rect(_LEFT, 632, _RIGHT, 669),
            color=(0.12, 0.25, 0.38),
            fill=(0.92, 0.95, 0.97),
            width=0.8,
        )
        values = (
            ("Total Debit", _formatted_amount(total_debit), 48, 215),
            ("Total Credit", _formatted_amount(total_credit), 225, 390),
            ("Total Amount", _formatted_amount(total_debit), 400, 548),
        )
        for label, value, x0, x1 in values:
            self._insert_text(
                page,
                pymupdf.Rect(x0, 637, x1, 650),
                label,
                8,
                7,
                color=(0.25, 0.3, 0.35),
            )
            self._insert_text(
                page,
                pymupdf.Rect(x0, 651, x1, 665),
                value,
                10,
                8,
                bold=True,
                align=pymupdf.TEXT_ALIGN_RIGHT,
            )

    def _draw_signatures(self, page) -> None:
        self._section_title(page, "Signatures", 682)
        positions = ((40, 197), (220, 377), (400, 555))
        for (x0, x1), label in zip(
            positions,
            ("Prepared By", "Checked By", "Approved By"),
        ):
            page.draw_line((x0, 731), (x1, 731), color=(0.25, 0.3, 0.35), width=0.7)
            self._insert_text(
                page,
                pymupdf.Rect(x0, 739, x1, 756),
                label,
                9,
                8,
                align=pymupdf.TEXT_ALIGN_CENTER,
            )

    def _section_title(self, page, title: str, top: float) -> None:
        self._insert_text(
            page,
            pymupdf.Rect(_LEFT, top, _RIGHT, top + 14),
            title,
            9,
            8,
            bold=True,
            color=(0.12, 0.25, 0.38),
        )

    def _field(self, page, label: str, value: str, rect) -> None:
        page.draw_rect(rect, color=(0.72, 0.76, 0.8), width=0.5)
        self._insert_text(
            page,
            pymupdf.Rect(rect.x0 + 6, rect.y0 + 3, rect.x1 - 6, rect.y0 + 13),
            label,
            7,
            6,
            color=(0.35, 0.39, 0.43),
        )
        self._insert_text(
            page,
            pymupdf.Rect(rect.x0 + 6, rect.y0 + 14, rect.x1 - 6, rect.y1 - 3),
            value,
            9,
            7,
            bold=True,
        )

    @staticmethod
    def _insert_text(
        page,
        rect,
        text: str,
        fontsize: float,
        min_fontsize: float,
        bold: bool = False,
        color=(0, 0, 0),
        align: int = pymupdf.TEXT_ALIGN_LEFT,
    ) -> None:
        text = str(text or "").strip()
        if not text:
            return
        fontname = "hebo" if bold else "helv"
        size = fontsize
        while size >= min_fontsize:
            remaining = page.insert_textbox(
                rect,
                text,
                fontname=fontname,
                fontsize=size,
                lineheight=1.0,
                align=align,
                color=color,
            )
            if remaining >= 0:
                return
            size -= 0.5
        raise VoucherV2PdfError(
            f"Voucher PDF V2 field does not fit its area: {text[:40]}"
        )
