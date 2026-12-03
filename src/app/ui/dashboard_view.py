"""Role-aware VSH NEWS TV ERP dashboard (Obsidian and champagne gold)."""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src.app.ui.module_shell import resolve_vsh_logo, session_role_label

WORKSPACE_BG = "#0B1118"
SIDEBAR_BG = "#0D141C"
SIDEBAR_DARK = "#080D12"
CARD_BG = "#141D27"
HEADER_BG = "#18232F"
GOLD = "#D6B875"
TEXT_DARK = "#F1F4F7"
TEXT_MUTED = "#9BA8B5"
TEXT_WHITE = "#F5F7FA"


def _logo_path() -> Path | None:
    resolved = resolve_vsh_logo()
    if resolved is not None:
        return resolved

    bases = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bases.append(Path(sys._MEIPASS))
    bases.append(Path(__file__).resolve().parents[3])
    candidates = (
        "assets/vsh_logo.png.png",
        "assets/vsh_logo.png",
        "assets/assets/vsh-logo.png",
    )
    for base in bases:
        for relative_path in candidates:
            path = base / relative_path
            if path.is_file():
                return path
    return None


def _rounded_pixmap(path: Path, size: int, radius: int) -> QPixmap | None:
    source = QPixmap(str(path))
    if source.isNull():
        return None
    scaled = source.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    x = max(0, (scaled.width() - size) // 2)
    y = max(0, (scaled.height() - size) // 2)
    cropped = scaled.copy(x, y, size, size)
    result = QPixmap(size, size)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(0, 0, size, size, radius, radius)
    painter.setClipPath(clip)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return result


class DashboardView(QWidget):
    module_requested = Signal(str)

    MODULES = [
        {"title": "Voucher Center", "color": "#D6B875", "icon": "↔", "items": ["Vouchers", "Payment", "Receipt", "Journal", "Sales"]},
        {"title": "Reports Center", "color": "#80A9D6", "icon": "▤", "items": ["Reports", "Ledger", "Trial Balance", "P&L Statement", "Balance Sheet"]},
        {"title": "Employee Management", "color": "#72B69A", "icon": "♙", "items": ["Employees", "Attendance", "Payroll", "Salary Reports"]},
        {"title": "Accounts & Parties", "color": "#A99BD2", "icon": "▦", "items": ["Accounts", "Customers", "Suppliers"]},
        {"title": "Banking & Reconciliation", "color": "#D19B68", "icon": "▧", "items": ["Statements", "Reconcile"]},
        {"title": "Administration", "color": "#9BA8B5", "icon": "⚙", "items": ["Users & Roles", "System Settings", "Company Profile"]},
        {"title": "Backup & Restore", "color": "#C77E83", "icon": "▣", "items": ["Backup Database", "Restore Database"]},
        {"title": "Media & Broadcast", "color": "#70B5B0", "icon": "◉", "items": ["Ad Schedules", "Program Logs", "Client Billing"]},
    ]

    NAVIGATION = (
        ("OVERVIEW", (("Dashboard", "Home"),)),
        (
            "ACCOUNTING",
            (
                ("Voucher Center", "Vouchers"),
                ("Payment Voucher", "Payment"),
                ("Receipt Voucher", "Receipt"),
                ("Journal Voucher", "Journal"),
                ("Chart of Accounts", "Accounts"),
            ),
        ),
        (
            "REPORTING",
            (
                ("Reports Center", "Reports"),
                ("General Ledger", "Ledger"),
                ("Trial Balance", "Trial Balance"),
                ("Profit & Loss", "P&L Statement"),
                ("Balance Sheet", "Balance Sheet"),
            ),
        ),
        (
            "PEOPLE",
            (
                ("Employee Management", "Employees"),
                ("Attendance", "Attendance"),
                ("Payroll", "Payroll"),
            ),
        ),
        (
            "OPERATIONS",
            (
                ("Reconciliation", "Reconcile"),
                ("Backup Database", "Backup Database"),
            ),
        ),
    )

    def __init__(self, session, parent=None) -> None:
        super().__init__(parent)
        self.session = session
        self.user_name = (
            getattr(session, "full_name", None)
            or getattr(session, "username", None)
            or "User"
        )
        self.user_role = session_role_label(session)
        self.workspace_name = (
            getattr(session, "workspace_name", None)
            or "VSH NEWS TV Office Management System"
        )
        self._logo_path = _logo_path()
        self.setObjectName("dashboardPage")
        self.setStyleSheet(
            f"QWidget#dashboardPage {{ background-color: {WORKSPACE_BG}; }}"
        )

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_profile_panel())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(
            f"QScrollArea {{ background: {WORKSPACE_BG}; border: none; }}"
            "QScrollBar:vertical { width: 8px; background: transparent; }"
            f"QScrollBar::handle:vertical {{ background: {HEADER_BG}; "
            "border-radius: 4px; }"
        )
        scroll.setWidget(self._build_right_content())
        outer.addWidget(scroll, 1)

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

    def _build_profile_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("profilePanel")
        panel.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Expanding,
        )
        panel.setStyleSheet(
            f"QFrame#profilePanel {{ background: {SIDEBAR_BG}; "
            "border-right: 1px solid #293744; }"
            f"QLabel {{ color: {TEXT_WHITE}; background: transparent; }}"
            f"QLabel#workspaceName {{ color: {GOLD}; font-size: 10px; }}"
            "QLabel#sidebarSection { color: #788695; font-size: 9px; "
            "font-weight: 800; letter-spacing: 1px; padding: 8px 8px 2px; }"
            "QFrame#profileDivider { background: rgba(255,255,255,0.2); "
            "max-height: 1px; border: none; }"
        )
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 20, 14, 14)
        layout.setSpacing(9)

        logo_label = QLabel()
        logo_label.setObjectName("companyLogo")
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_label.setStyleSheet(
            f"background: {SIDEBAR_DARK}; color: {GOLD}; "
            f"border: 1px solid {GOLD}; border-radius: 10px; "
            "font-size: 14px; font-weight: 900; padding: 7px;"
        )
        logo_pixmap = (
            _rounded_pixmap(self._logo_path, 72, 8)
            if self._logo_path is not None
            else None
        )
        if logo_pixmap is not None:
            logo_label.setPixmap(logo_pixmap)
        else:
            logo_label.setText("VSH\nNEWS")
        layout.addWidget(logo_label, 0, Qt.AlignmentFlag.AlignHCenter)

        brand = QLabel("VSH NEWS TV")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.setStyleSheet(
            f"color: {TEXT_WHITE}; font-size: 17px; font-weight: 900;"
        )
        layout.addWidget(brand)
        company = QLabel("Visionary Baluchistan Media Corporation")
        company.setWordWrap(True)
        company.setAlignment(Qt.AlignmentFlag.AlignCenter)
        company.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 9px;")
        layout.addWidget(company)

        divider = QFrame()
        divider.setObjectName("profileDivider")
        layout.addWidget(divider)

        photo_label = QLabel()
        photo_label.setObjectName("userPhoto")
        photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        photo_label.setStyleSheet(
            f"background: {SIDEBAR_DARK}; color: {GOLD}; "
            f"border: 2px solid {GOLD}; border-radius: 36px; "
            "font-size: 11px; font-weight: bold; padding: 5px;"
        )
        photo_path = getattr(self.session, "photo_path", None)
        photo_pixmap = (
            _rounded_pixmap(Path(photo_path), 68, 34)
            if photo_path and Path(photo_path).is_file()
            else None
        )
        if photo_pixmap is None and self._logo_path is not None:
            photo_pixmap = _rounded_pixmap(self._logo_path, 68, 34)
        if photo_pixmap is not None:
            photo_label.setPixmap(photo_pixmap)
        else:
            photo_label.setText("VSH")
        layout.addWidget(photo_label, 0, Qt.AlignmentFlag.AlignHCenter)

        name = QLabel(self.user_name)
        name.setObjectName("profileFullName")
        name.setWordWrap(True)
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name.setStyleSheet(
            f"color: {TEXT_WHITE}; font-size: 13px; font-weight: bold;"
        )
        layout.addWidget(name)

        role = QLabel(self.user_role)
        role.setAlignment(Qt.AlignmentFlag.AlignCenter)
        role.setStyleSheet(f"color: {GOLD}; font-size: 10px;")
        layout.addWidget(role)

        workspace_title = QLabel("WORKSPACE")
        workspace_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        workspace_title.setStyleSheet(
            f"color: {TEXT_MUTED}; font-size: 8px; font-weight: bold;"
        )
        layout.addWidget(workspace_title)
        workspace = QLabel(self.workspace_name)
        workspace.setObjectName("workspaceName")
        workspace.setWordWrap(True)
        workspace.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(workspace)

        divider = QFrame()
        divider.setObjectName("profileDivider")
        layout.addWidget(divider)

        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollBar:vertical { width: 6px; background: transparent; }"
            f"QScrollBar::handle:vertical {{ background: {HEADER_BG}; "
            "border-radius: 3px; }}"
        )
        nav_content = QWidget()
        nav_layout = QVBoxLayout(nav_content)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(3)
        for section, links in self.NAVIGATION:
            title = QLabel(section)
            title.setObjectName("sidebarSection")
            nav_layout.addWidget(title)
            for label, destination in links:
                nav_layout.addWidget(
                    self._build_nav_button(label, destination)
                )
        nav_layout.addStretch(1)
        nav_scroll.setWidget(nav_content)
        layout.addWidget(nav_scroll, 1)

        footer = QLabel("POSTGRESQL  •  DESKTOP ERP")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.setStyleSheet(
            f"color: {TEXT_MUTED}; font-size: 8px; font-weight: bold;"
        )
        layout.addWidget(footer)
        return panel

    def _build_nav_button(self, label: str, destination: str) -> QPushButton:
        button = QPushButton(label)
        button.setObjectName("dashboardNavButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        button.setStyleSheet(
            "QPushButton {"
            "color: #B9C4CF; background: transparent; border: none;"
            "border-radius: 6px; text-align: left; padding: 9px 10px;"
            "font-size: 11px; font-weight: 600;}"
            f"QPushButton:hover {{ color: {TEXT_WHITE}; "
            f"background: {HEADER_BG}; border-left: 2px solid {GOLD}; }}"
        )
        button.clicked.connect(
            lambda checked=False, name=destination:
            self.module_requested.emit(name)
        )
        return button

    def _build_right_content(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet(f"background-color: {WORKSPACE_BG};")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(18)

        layout.addWidget(self._build_welcome_banner())
        layout.addWidget(self._build_metrics())

        section_header = QVBoxLayout()
        section_header.setSpacing(3)
        eyebrow = QLabel("WORKSPACE MODULES")
        eyebrow.setStyleSheet(
            f"color: {GOLD}; font-size: 9px; font-weight: 800; "
            "letter-spacing: 1px;"
        )
        section_header.addWidget(eyebrow)
        quick_title = QLabel("Centers & Quick Access")
        quick_title.setStyleSheet(
            f"color: {TEXT_DARK}; font-size: 19px; font-weight: 800;"
        )
        section_header.addWidget(quick_title)
        layout.addLayout(section_header)

        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(16)
        cards_grid.setVerticalSpacing(16)
        for index, module in enumerate(self.MODULES):
            row, column = divmod(index, 2)
            cards_grid.addWidget(self._build_module_card(module), row, column)
        for column in range(2):
            cards_grid.setColumnStretch(column, 1)
        layout.addLayout(cards_grid)
        layout.addStretch(1)
        return page

    def _build_metrics(self) -> QWidget:
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        layout = QGridLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(12)
        layout.setVerticalSpacing(12)
        metrics = (
            ("TOTAL DEBITS", "Trial Balance", GOLD),
            ("TOTAL CREDITS", "Trial Balance", "#72B69A"),
            ("TOTAL VOUCHERS", "Vouchers", "#80A9D6"),
            ("BANK BALANCE", "Reconcile", "#D19B68"),
        )
        for index, (title, destination, accent) in enumerate(metrics):
            row, column = divmod(index, 4)
            layout.addWidget(
                self._build_kpi_card(title, destination, accent),
                row,
                column,
            )
        return container

    def _build_kpi_card(
        self,
        title: str,
        destination: str,
        accent: str,
    ) -> QFrame:
        card = QFrame()
        card.setObjectName("metricCard")
        card.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        card.setStyleSheet(
            f"QFrame#metricCard {{ background: {CARD_BG}; "
            "border: 1px solid #293744; border-radius: 10px; }"
            f"QFrame#metricCard:hover {{ border-color: {accent}; }}"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(5)
        title_label = QLabel(title)
        title_label.setStyleSheet(
            f"color: {accent}; font-size: 9px; font-weight: 800; "
            "background: transparent; border: none;"
        )
        card_layout.addWidget(title_label)
        value_label = QLabel("—")
        value_label.setStyleSheet(
            f"color: {TEXT_DARK}; font-size: 23px; font-weight: 800; "
            "background: transparent; border: none;"
        )
        card_layout.addWidget(value_label)
        caption = QLabel("Open report to view live totals")
        caption.setWordWrap(True)
        caption.setStyleSheet(
            f"color: {TEXT_MUTED}; font-size: 9px; "
            "background: transparent; border: none;"
        )
        card_layout.addWidget(caption)
        action = QPushButton("Open report")
        action.setCursor(Qt.CursorShape.PointingHandCursor)
        action.setStyleSheet(
            f"QPushButton {{ color: {accent}; background: transparent; "
            "border: none; text-align: left; font-size: 10px; "
            "font-weight: bold; padding: 3px 0; }"
            f"QPushButton:hover {{ color: {TEXT_WHITE}; }}"
        )
        action.clicked.connect(
            lambda checked=False, name=destination:
            self.module_requested.emit(name)
        )
        card_layout.addWidget(action)
        return card

    def _build_welcome_banner(self) -> QWidget:
        banner = QFrame()
        banner.setObjectName("welcomeBanner")
        banner.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        banner.setStyleSheet(
            f"QFrame#welcomeBanner {{ background: qlineargradient(x1:0, y1:0, "
            f"x2:1, y2:0, stop:0 {HEADER_BG}, stop:0.72 {CARD_BG}, "
            f"stop:1 {SIDEBAR_DARK}); border: 1px solid #344352; "
            "border-radius: 12px; }"
        )
        layout = QHBoxLayout(banner)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(18)

        text_box = QVBoxLayout()
        text_box.setSpacing(6)

        welcome = QLabel(f"Welcome Back, {self.user_name}")
        welcome.setWordWrap(True)
        welcome.setStyleSheet(
            f"font-size: 23px; font-weight: 900; color: {TEXT_DARK}; "
            "background: transparent;"
        )
        text_box.addWidget(welcome)

        company = QLabel(
            "Accounting operations and financial controls, in one workspace."
        )
        company.setWordWrap(True)
        company.setStyleSheet(
            f"font-size: 14px; font-weight: 600; color: {TEXT_MUTED}; "
            "background: transparent;"
        )
        text_box.addWidget(company)

        sub = QLabel(
            f"{self.workspace_name}  •  {self.user_role}"
        )
        sub.setWordWrap(True)
        sub.setStyleSheet(
            f"font-size: 10px; color: {GOLD}; background: transparent;"
        )
        text_box.addWidget(sub)
        layout.addLayout(text_box, 1)

        right = QVBoxLayout()
        right.setSpacing(4)
        self.time_label = QLabel()
        self.time_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.time_label.setStyleSheet(
            f"color: {GOLD}; font-size: 18px; font-weight: bold; "
            "background: transparent;"
        )
        self.date_label = QLabel()
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.date_label.setStyleSheet(
            f"color: {TEXT_MUTED}; font-size: 11px; font-weight: 600; "
            "background: transparent;"
        )
        right.addWidget(self.time_label)
        right.addWidget(self.date_label)
        layout.addLayout(right)
        return banner

    def _build_module_card(self, data: dict) -> QWidget:
        card = QFrame()
        card.setObjectName("moduleCard")
        card.setStyleSheet(
            f"QFrame#moduleCard {{ background: {CARD_BG}; "
            "border: 1px solid #293744; border-radius: 10px; }"
            f"QFrame#moduleCard:hover {{ border-color: {data['color']}; }}"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 15, 16, 13)
        card_layout.setSpacing(7)

        heading = QHBoxLayout()
        heading.setSpacing(10)
        icon = QLabel(data["icon"])
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(
            f"background: {data['color']}; color: {SIDEBAR_DARK}; "
            "border-radius: 17px; font-size: 16px; font-weight: bold; "
            "padding: 9px;"
        )
        heading.addWidget(icon)
        title = QLabel(data["title"])
        title.setWordWrap(True)
        title.setStyleSheet(
            f"color: {TEXT_DARK}; font-size: 14px; font-weight: bold; "
            "background: transparent;"
        )
        heading.addWidget(title, 1)
        card_layout.addLayout(heading)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #293744; background: #293744;")
        card_layout.addWidget(line)

        for item_name in data["items"]:
            item_button = QPushButton(f"›  {item_name}")
            item_button.setCursor(Qt.CursorShape.PointingHandCursor)
            item_button.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Preferred,
            )
            item_button.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: #B9C4CF;
                border: none;
                text-align: left;
                padding: 4px 7px;
                font-size: 12px;
                font-weight: 600;
            }}

            QPushButton:hover {{
                background: {HEADER_BG};
                color: {GOLD};
                border-radius: 5px;
            }}
            """)
            item_button.clicked.connect(lambda checked=False, name=item_name: self.module_requested.emit(name))
            card_layout.addWidget(item_button)

        card_layout.addStretch(1)
        return card

    def _update_clock(self) -> None:
        now = datetime.now()
        self.time_label.setText(now.strftime("%I:%M:%S %p"))
        self.date_label.setText(now.strftime("%d-%b-%Y"))

    def refresh(self) -> None:
        self._update_clock()
        