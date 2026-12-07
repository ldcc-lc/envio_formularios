"""Componentes para vista previa y carga de archivos."""

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)


class FileDropZone(QFrame):
    pathsDropped = Signal(list)

    def __init__(self, text: str = "Arrastra aquí archivos") -> None:
        super().__init__()
        self.setAcceptDrops(True)
        self.setMinimumHeight(48)
        self.setStyleSheet(
            "QFrame { background:#f5f8fc; border:1px dashed #93afd0; border-radius:7px; }"
            "QLabel { color:#52627a; border:0; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 5)
        label = QLabel(text)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.pathsDropped.emit(paths)
            event.acceptProposedAction()
        else:
            event.ignore()


class AttachmentManager(QWidget):
    def __init__(self, label: str, suffixes: set[str] | None = None) -> None:
        super().__init__()
        self.suffixes = {suffix.lower() for suffix in suffixes} if suffixes else None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        heading = QLabel(label)
        heading.setStyleSheet("font-weight:600;")
        layout.addWidget(heading)
        self.drop_zone = FileDropZone("Arrastra aquí los adjuntos o selecciónalos")
        self.drop_zone.pathsDropped.connect(self.add_paths)
        layout.addWidget(self.drop_zone)
        actions = QHBoxLayout()
        add = QPushButton("Seleccionar archivos")
        add.setObjectName("secondary")
        add.clicked.connect(self.choose_files)
        self.remove_button = QPushButton("Quitar adjunto")
        self.remove_button.setObjectName("secondary")
        self.remove_button.clicked.connect(self.remove_selected)
        clear = QPushButton("Vaciar adjuntos")
        clear.setObjectName("secondary")
        clear.clicked.connect(self.clear)
        actions.addWidget(add)
        actions.addWidget(self.remove_button)
        actions.addWidget(clear)
        layout.addLayout(actions)
        self.table = QTableWidget(0, 1)
        self.table.setHorizontalHeaderLabels(("Adjuntos que se incluirán",))
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setMaximumHeight(90)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.itemSelectionChanged.connect(
            lambda: self.remove_button.setEnabled(bool(self.table.selectionModel().selectedRows()))
        )
        layout.addWidget(self.table)
        self.remove_button.setEnabled(False)

    def choose_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Seleccionar adjuntos", "", "Todos los archivos (*.*)")
        self.add_paths(paths)

    def add_paths(self, paths: list[str | Path]) -> None:
        known = set(self.paths())
        for raw in paths:
            path = Path(raw)
            resolved = path.resolve()
            if not path.is_file() or resolved in known:
                continue
            if self.suffixes and path.suffix.lower() not in self.suffixes:
                continue
            row = self.table.rowCount()
            self.table.insertRow(row)
            item = QTableWidgetItem(path.name)
            item.setData(Qt.ItemDataRole.UserRole, str(resolved))
            self.table.setItem(row, 0, item)
            known.add(resolved)

    def paths(self) -> list[Path]:
        result = []
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item:
                result.append(Path(item.data(Qt.ItemDataRole.UserRole)))
        return result

    def remove_selected(self) -> None:
        rows = sorted({item.row() for item in self.table.selectionModel().selectedRows()}, reverse=True)
        for row in rows:
            self.table.removeRow(row)

    def clear(self) -> None:
        self.table.setRowCount(0)


class MailPreview(QFrame):
    resetRequested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("mailPreview")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(7)
        heading = QLabel("Previsualización del correo")
        heading.setStyleSheet("font-size:12pt; font-weight:700; color:#59340f;")
        layout.addWidget(heading)
        layout.addWidget(QLabel("Para"))
        self.to = QLineEdit()
        layout.addWidget(self.to)
        layout.addWidget(QLabel("Asunto"))
        self.subject = QLineEdit()
        layout.addWidget(self.subject)
        layout.addWidget(QLabel("Mensaje (editable)"))
        self.body = QTextEdit()
        self.body.setAcceptRichText(True)
        self.body.setMinimumHeight(250)
        layout.addWidget(self.body, 1)
        note = QLabel("Thunderbird puede añadir la firma configurada en la cuenta al abrir el borrador.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#795b3e; font-size:9pt;")
        layout.addWidget(note)
        controls = QHBoxLayout()
        self.reset = QPushButton("Restablecer sugerencia")
        self.reset.setObjectName("secondary")
        self.reset.clicked.connect(self.resetRequested.emit)
        controls.addWidget(self.reset)
        self.compose = QPushButton("Redactar correo en Thunderbird")
        controls.addWidget(self.compose)
        layout.addLayout(controls)

    def set_message(self, recipient: str, subject: str, body_html: str) -> None:
        self.to.setText(recipient)
        self.subject.setText(subject)
        self.body.setHtml(body_html)

    def message(self) -> tuple[str, str, str]:
        return self.to.text().strip(), self.subject.text().strip(), self.body.toHtml()

