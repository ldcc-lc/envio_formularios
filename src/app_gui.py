"""Ventana principal y selector lateral de módulos."""

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.modules.envio_formularios.gui import MainWindow as EnvioFormulariosWindow
from src.modules.plantillas.gui import PlantillasWindow
from src.modules.segip.gui import SegipWindow


def _circular_logo(size: int = 100) -> QPixmap:
    logo_path = Path(__file__).resolve().parent.parent / "icono.jpg"
    source = QPixmap(str(logo_path))
    if source.isNull():
        return QPixmap()

    source = source.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    result = QPixmap(size, size)
    result.fill(Qt.GlobalColor.transparent)

    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    circle = QPainterPath()
    circle.addEllipse(1, 1, size - 2, size - 2)
    painter.setClipPath(circle)
    x = (size - source.width()) // 2
    y = (size - source.height()) // 2
    painter.drawPixmap(x, y, source)
    painter.setClipping(False)
    painter.setPen(QPen(QColor("#d6e3ef"), 2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(1, 1, size - 2, size - 2)
    painter.end()
    return result


class AplicacionWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Gestor de formularios y correos")
        self.resize(1480, 900)
        self.setMinimumSize(1180, 700)
        self.setStyleSheet("""
            QMainWindow { background: #f4f6fa; }
            QWidget#sidebar { background: #173d60; }
            QPushButton#nav { background: transparent; color: white; text-align: left; border: 0; border-radius: 7px; padding: 12px; font-weight: 600; }
            QPushButton#nav:hover { background: #24557f; }
            QPushButton#nav:checked { background: #2d6797; }
        """)
        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(190)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(12, 18, 12, 12)
        side.setSpacing(10)
        logo = QLabel()
        logo.setObjectName("sidebarLogo")
        logo.setFixedSize(104, 104)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setPixmap(_circular_logo())
        side.addWidget(logo, alignment=Qt.AlignmentFlag.AlignHCenter)
        side.addSpacing(8)
        self.send = QPushButton("Enviar formularios")
        self.segip = QPushButton("Correos Accesos")
        self.plantillas = QPushButton("Comunicados - Plantillas")
        self.buttons = (self.send, self.segip, self.plantillas)
        for button in self.buttons:
            button.setObjectName("nav")
            button.setCheckable(True)
            side.addWidget(button)
        side.addStretch(1)
        layout.addWidget(sidebar)
        self.pages = QStackedWidget()
        self.pages.addWidget(EnvioFormulariosWindow())
        self.pages.addWidget(SegipWindow())
        self.pages.addWidget(PlantillasWindow())
        layout.addWidget(self.pages, 1)
        self.setCentralWidget(central)
        self.send.clicked.connect(lambda: self._show(0))
        self.segip.clicked.connect(lambda: self._show(1))
        self.plantillas.clicked.connect(lambda: self._show(2))
        self._show(0)

    def _show(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for position, button in enumerate(self.buttons):
            button.setChecked(position == index)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Gestor de formularios y correos")
    window = AplicacionWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
