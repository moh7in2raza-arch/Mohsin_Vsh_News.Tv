"""Role-aware VSH NEWS TV ERP dashboard (Theme 2: Newsroom Red & Obsidian Dark)."""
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

WORKSPACE_BG = "#F5EEE4"
SIDEBAR_BG = "#4B1018"
SIDEBAR_DARK = "#31090F"
CARD_BG = "#FFF9F1"
HEADER_BG = "#6B111B"
VSH_RED = "#B91C2B"
VSH_RED_DARK = "#7F1720"
GOLD = "#FACC15"
TEXT_DARK = "#23191A"
TEXT_MUTED = "#6F6260"
TEXT_WHITE = "#FFF9F1"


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
        {"title": "Master Data", "color": "#2563EB", "icon": "▦", "items": ["Accounts", "Employees", "Customers", "Suppliers"]},
        {"title": "Transactions", "color": "#16A34A", "icon": "⇄", "items": ["Payment", "Receipt", "Journal", "Sales"]},
        {"title": "Financial Reports", "color": "#7C3AED", "icon": "▤", "items": ["Ledger", "Trial Balance", "P&L Statement", "Balance Sheet"]},
        {"title": "Statements & Reconcile", "color": "#EA580C", "icon": "▧", "items": ["Statements", "Reconcile"]},
        {"title": "Attendance & Payroll", "color": "#0891B2", "icon": "♟", "items": ["Attendance", "Payroll", "Salary Reports"]},
        {"title": "Settings", "color": "#475569", "icon": "⚙", "items": ["Users & Roles", "System Settings", "Company Profile"]},
        {"title": "Backup & Restore", "color": "#DC2626", "icon": "▣", "items": ["Backup Database", "Restore Database"]},
        {"title": "Media & Broadcast", "color": "#0D9488", "icon": "▣", "items": ["Ad Schedules", "Program Logs", "Client Billing"]},
    ]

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
            "QScrollBar:vertical { width: 9px; background: #E8DCCB; }"
            f"QScrollBar::handle:vertical {{ background: {VSH_RED}; border-radius: 4px; }}"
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
        panel.setFixedWidth(238)
        panel.setStyleSheet(
            f"QFrame#profilePanel {{ background: {SIDEBAR_BG}; }}"
            f"QLabel {{ color: {TEXT_WHITE}; background: transparent; }}"
            f"QLabel#workspaceName {{ color: {GOLD}; font-size: 11px; }}"
            "QFrame#profileDivider { background: rgba(255,255,255,0.2); "
            "max-height: 1px; border: none; }"
        )
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 24, 20, 22)
        layout.setSpacing(12)

        logo_label = QLabel()
        logo_label.setObjectName("companyLogo")
        logo_label.setFixedSize(116, 100)
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_label.setStyleSheet(
            f"background: {CARD_BG}; color: {VSH_RED_DARK}; "
            f"border: 2px solid {GOLD}; border-radius: 12px; "
            "font-size: 16px; font-weight: 900;"
        )
        logo_pixmap = (
            _rounded_pixmap(self._logo_path, 104, 10)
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
        company.setStyleSheet(f"color: {TEXT_WHITE}; font-size: 10px;")
        layout.addWidget(company)

        divider = QFrame()
        divider.setObjectName("profileDivider")
        layout.addWidget(divider)

        photo_label = QLabel()
        photo_label.setObjectName("userPhoto")
        photo_label.setFixedSize(104, 104)
        photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        photo_label.setStyleSheet(
            f"background: {SIDEBAR_DARK}; color: {GOLD}; "
            f"border: 3px solid {GOLD}; border-radius: 52px; "
            "font-size: 13px; font-weight: bold;"
        )
        photo_path = getattr(self.session, "photo_path", None)
        photo_pixmap = (
            _rounded_pixmap(Path(photo_path), 98, 49)
            if photo_path and Path(photo_path).is_file()
            else None
        )
        if photo_pixmap is None and self._logo_path is not None:
            photo_pixmap = _rounded_pixmap(self._logo_path, 98, 49)
        if photo_pixmap is not None:
            photo_label.setPixmap(photo_pixmap)
        else:
            photo_label.setText("VSH\nNEWS")
        layout.addWidget(photo_label, 0, Qt.AlignmentFlag.AlignHCenter)

        name = QLabel(self.user_name)
        name.setObjectName("profileFullName")
        name.setWordWrap(True)
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name.setStyleSheet(
            f"color: {TEXT_WHITE}; font-size: 15px; font-weight: bold;"
        )
        layout.addWidget(name)

        role = QLabel(self.user_role)
        role.setAlignment(Qt.AlignmentFlag.AlignCenter)
        role.setStyleSheet(f"color: {GOLD}; font-size: 12px;")
        layout.addWidget(role)

        workspace_title = QLabel("WORKSPACE")
        workspace_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        workspace_title.setStyleSheet(
            "color: #E7C8BA; font-size: 9px; font-weight: bold; "
            "letter-spacing: 1px;"
        )
        layout.addWidget(workspace_title)
        workspace = QLabel(self.workspace_name)
        workspace.setObjectName("workspaceName")
        workspace.setWordWrap(True)
        workspace.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(workspace)
        layout.addStretch(1)

        tagline = QLabel("BALOCHISTAN  •  PROGRESS  •  PROSPERITY")
        tagline.setWordWrap(True)
        tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tagline.setStyleSheet("color: #E7C8BA; font-size: 9px;")
        layout.addWidget(tagline)
        return panel

    def _build_right_content(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet(f"background-color: {WORKSPACE_BG};")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(24, 22, 24, 24)
        layout.setSpacing(18)

        layout.addWidget(self._build_welcome_banner())
        layout.addWidget(self._build_metrics())

        quick_title = QLabel("Quick Access")
        quick_title.setStyleSheet(
            f"color: {TEXT_DARK}; font-size: 19px; font-weight: 800;"
        )
        layout.addWidget(quick_title)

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
            ("Total Debits", "Trial Balance", "#A81722"),
            ("Total Credits", "Trial Balance", "#26733D"),
            ("Total Vouchers", "Vouchers", "#7439A6"),
            ("Bank Balance", "Reconcile", "#B87510"),
        )
        for index, (title, destination, accent) in enumerate(metrics):
            row, column = divmod(index, 4)
            card = QFrame()
            card.setObjectName("metricCard")
            card.setMinimumHeight(98)
            card.setStyleSheet(
                f"QFrame#metricCard {{ background: {CARD_BG}; "
                f"border: 1px solid {accent}; border-radius: 11px; }}"
            )
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 11, 14, 10)
            title_label = QLabel(title)
            title_label.setStyleSheet(
                f"color: {accent}; font-size: 12px; font-weight: 800; "
                "background: transparent; border: none;"
            )
            card_layout.addWidget(title_label)
            value_label = QLabel("—")
            value_label.setStyleSheet(
                f"color: {TEXT_DARK}; font-size: 22px; font-weight: 900; "
                "background: transparent; border: none;"
            )
            card_layout.addWidget(value_label)
            action = QPushButton("Open report")
            action.setCursor(Qt.CursorShape.PointingHandCursor)
            action.setStyleSheet(
                f"QPushButton {{ color: {TEXT_DARK}; background: transparent; "
                "border: none; text-align: left; font-size: 15px; "
                "font-weight: bold; padding: 2px 0; }"
                f"QPushButton:hover {{ color: {accent}; }}"
            )
            action.clicked.connect(
                lambda checked=False, name=destination:
                self.module_requested.emit(name)
            )
            card_layout.addWidget(action)
            layout.addWidget(card, row, column)
        return container

    def _build_welcome_banner(self) -> QWidget:
        banner = QFrame()
        banner.setObjectName("welcomeBanner")
        banner.setMinimumHeight(142)
        banner.setStyleSheet(
            f"QFrame#welcomeBanner {{ background: qlineargradient(x1:0, y1:0, "
            f"x2:1, y2:0, stop:0 {CARD_BG}, stop:0.7 #F0D8C0, "
            f"stop:1 {VSH_RED_DARK}); border: 1px solid #D6B38B; "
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
            "Here's what's happening with your accounts today."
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
            f"font-size: 11px; color: {VSH_RED_DARK}; background: transparent;"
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
            f"color: {TEXT_WHITE}; font-size: 18px; font-weight: bold; "
            "background: transparent;"
        )
        self.date_label = QLabel()
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.date_label.setStyleSheet(
            f"color: #F7D58C; font-size: 11px; font-weight: 600; "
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
            f"border: 1px solid {data['color']}; border-radius: 10px; }}"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 15, 16, 13)
        card_layout.setSpacing(7)

        heading = QHBoxLayout()
        heading.setSpacing(10)
        icon = QLabel(data["icon"])
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setFixedSize(40, 40)
        icon.setStyleSheet(
            f"background: {data['color']}; color: white; border-radius: 20px; "
            "font-size: 19px; font-weight: bold;"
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
        line.setStyleSheet("color: #E8DCCB; background: transparent;")
        card_layout.addWidget(line)

        for item_name in data["items"]:
            item_button = QPushButton(f"›  {item_name}")
            item_button.setCursor(Qt.CursorShape.PointingHandCursor)
            item_button.setMinimumHeight(30)
            item_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            item_button.setStyleSheet(
                f"QPushButton {{ background: transparent; color: {TEXT_DARK}; "
                "border: none; text-align: left; padding: 4px 7px; "
                "font-size: 12px; font-weight: 600; }"
                f"QPushButton:hover {{ background: {VSH_RED}; "
                "color: #FFFFFF; border-radius: 5px; }}"
            )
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
        