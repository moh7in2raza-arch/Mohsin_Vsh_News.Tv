from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QProgressBar,
    QFrame,
)
from pymupdf import layout

class ProjectStatusView(QWidget):
    def __init__(self, services=None, session=None):
        super().__init__()

        layout = QVBoxLayout(self)
    
        title = QLabel("VSH NEWS TV ERP")
        title.setStyleSheet(
            "font-size:24px;font-weight:bold;color:#DC2626;"
        )
        layout.addWidget(title)

        logo = QLabel()
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        pixmap = QPixmap("assets/branding/vsh-logo.png")

        if not pixmap.isNull():
            logo.setPixmap(
                pixmap.scaled(
                    120,
                    120,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
        )
    )

        layout.addWidget(logo)    

        subtitle = QLabel(
            "Project Status Center"
        )
        subtitle.setStyleSheet(
            "font-size:16px;color:#64748B;"
        )
        layout.addWidget(subtitle)

        layout.addSpacing(15)

        # Health Card
        card = QFrame()
        card.setStyleSheet("""
            QFrame{
                background:white;
                border:1px solid #E5E7EB;
                border-radius:10px;
                padding:10px;
            }
        """)

        card_layout = QVBoxLayout(card)

        card_layout.addWidget(
            QLabel("ERP Completion Status")
        )

        progress = QProgressBar()
        progress.setValue(85)
        card_layout.addWidget(progress)

        card_layout.addWidget(
            QLabel("Overall ERP Completion: 85%")
        )

        layout.addWidget(card)

        # Milestones
        milestones = QListWidget()
        milestones.addItems([
            "✅ PostgreSQL Migration",
            "✅ Authentication System",
            "✅ Dashboard System",
            "✅ Employee Management",
            "✅ Voucher Engine V1",
            "✅ ADR Protection",
            "✅ Security Review",
            "✅ Architecture Review",
            "🔄 Corporate Voucher V2",
            "⏳ Watermark Integration",
            "⏳ Live Voucher Preview",
        ])

        layout.addWidget(milestones)

        # Voucher V2 Preview
        preview = QFrame()
        preview.setStyleSheet("""
            QFrame{
                border:1px solid #CBD5E1;
                border-radius:10px;
                background:#F8FAFC;
                padding:15px;
            }
        """)

        p = QVBoxLayout(preview)

        p.addWidget(QLabel("Corporate Voucher V2 Preview"))

        p.addWidget(QLabel(
            """
RECEIPT VOUCHER

Voucher No: RV-2026-0001
Party: Demo Customer
Amount: 250,000

Status:
CORPORATE V2 PREVIEW
            """
        ))

        layout.addWidget(preview)

        layout.addStretch()
        