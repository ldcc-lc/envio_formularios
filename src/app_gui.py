"""Ventana principal y selector lateral de módulos."""

import sys

from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QMainWindow, QPushButton, QStackedWidget,
    QVBoxLayout, QWidget,
)

from src.modules.envio_formularios.gui import MainWindow as EnvioFormulariosWindow
from src.modules.segip.gui import SegipWindow


class AplicacionWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Gestor de formularios")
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
        side.setContentsMargins(12, 20, 12, 12)
        self.send = QPushButton("Enviar formularios")
        self.segip = QPushButton("SEGIP")
        self.buttons = (self.send, self.segip)
        for button in self.buttons:
            button.setObjectName("nav")
            button.setCheckable(True)
            side.addWidget(button)
        side.addStretch(1)
        layout.addWidget(sidebar)
        self.pages = QStackedWidget()
        self.pages.addWidget(EnvioFormulariosWindow())
        self.pages.addWidget(SegipWindow())
        layout.addWidget(self.pages, 1)
        self.setCentralWidget(central)
        self.send.clicked.connect(lambda: self._show(0))
        self.segip.clicked.connect(lambda: self._show(1))
        self._show(0)

    def _show(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for position, button in enumerate(self.buttons):
            button.setChecked(position == index)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Gestor de formularios")
    window = AplicacionWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

