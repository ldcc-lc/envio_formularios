"""Interfaz gráfica para preparar correos con los PDF de Envio_formularios."""

from __future__ import annotations

import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QFrame,
    QHeaderView,
    QLabel,
    QMainWindow,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QStyle,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QHBoxLayout,
    QWidget,
)

from .plantillas import obtener_plantilla
from .procesador import procesar_nombre_pdf
from .thunderbird import preparar_correo


STYLE = """
QWidget {
    color: #172033;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 10pt;
}
QMainWindow, QWidget#central {
    background: #f4f6fa;
}
QLabel#title {
    color: #15243a;
    font-size: 22pt;
    font-weight: 700;
}
QLabel#subtitle, QLabel#muted {
    color: #68758a;
}
QFrame#card {
    background: white;
    border: 1px solid #e2e7ef;
    border-radius: 12px;
}
QPushButton {
    background: #1f4e79;
    border: 0;
    border-radius: 8px;
    color: white;
    font-weight: 600;
    padding: 10px 16px;
}
QPushButton:hover { background: #173d60; }
QPushButton:disabled { background: #aab5c2; color: #f4f6fa; }
QPushButton#viewButton {
    padding: 4px 9px;
    min-height: 26px;
    max-width: 76px;
}
QPushButton#secondary {
    background: #e9eef5;
    color: #26364d;
}
QPushButton#secondary:hover { background: #dce5ef; }
QTableWidget {
    background: white;
    border: 0;
    gridline-color: #edf0f4;
    selection-background-color: #e8f1fb;
    selection-color: #172033;
    alternate-background-color: #fafbfd;
}
QHeaderView::section {
    background: #f7f9fc;
    border: 0;
    border-bottom: 1px solid #e5eaf1;
    color: #68758a;
    font-weight: 600;
    padding: 9px 7px;
}
QPlainTextEdit, QLineEdit {
    background: #fafbfd;
    border: 1px solid #e5eaf1;
    border-radius: 7px;
    padding: 8px;
}
QLabel#pagePreview {
    background: #eef1f5;
    border: 1px dashed #c7d0dc;
    border-radius: 8px;
    color: #68758a;
}
"""


class PdfTable(QTableWidget):
    """Tabla que acepta PDF arrastrados desde el Explorador de Windows."""

    filesDropped = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(0, 5, parent)
        self.setHorizontalHeaderLabels(
            ["Vista", "Archivo", "Trámite", "Destinatario", "Estado"]
        )
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(92)
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        header.setStretchLastSection(False)
        self.setColumnWidth(0, 76)
        self.setColumnWidth(4, 84)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event) -> None:  # noqa: N802 - Qt event name
        if event.mimeData().hasUrls():
            pdfs = [
                url
                for url in event.mimeData().urls()
                if url.isLocalFile() and url.toLocalFile().lower().endswith(".pdf")
            ]
            if pdfs:
                event.acceptProposedAction()
                return
        event.ignore()

    def dropEvent(self, event) -> None:  # noqa: N802 - Qt event name
        paths = [
            Path(url.toLocalFile())
            for url in event.mimeData().urls()
            if url.isLocalFile() and url.toLocalFile().lower().endswith(".pdf")
        ]
        if paths:
            self.filesDropped.emit(paths)
            event.acceptProposedAction()
        else:
            event.ignore()


class PdfDropZone(QFrame):
    """Zona visible que acepta PDF arrastrados desde el Explorador de Windows."""

    filesDropped = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(82)
        self.setMaximumHeight(92)
        self.setStyleSheet(
            "QFrame#dropZone { background: #f8fafd; border: 1px dashed #9aabc0; "
            "border-radius: 9px; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        title = QLabel("Arrastra aquí tus archivos PDF")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-weight: 600; color: #344b68;")
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        detail = QLabel("o usa «Seleccionar carpeta» para cargar varios a la vez")
        detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        detail.setStyleSheet("color: #68758a;")
        detail.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(title)
        layout.addWidget(detail)

    @staticmethod
    def _pdf_paths(event) -> list[Path]:
        if not event.mimeData().hasUrls():
            return []
        return [
            Path(url.toLocalFile())
            for url in event.mimeData().urls()
            if url.isLocalFile() and url.toLocalFile().lower().endswith(".pdf")
        ]

    def dragEnterEvent(self, event) -> None:  # noqa: N802 - Qt event name
        if self._pdf_paths(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802 - Qt event name
        if self._pdf_paths(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:  # noqa: N802 - Qt event name
        paths = self._pdf_paths(event)
        if paths:
            self.filesDropped.emit(paths)
            event.acceptProposedAction()
        else:
            event.ignore()


class MainWindow(QMainWindow):
    """Ventana principal; reutiliza la lógica existente de nombres, plantillas y Thunderbird."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Envio de Formularios")
        self.resize(1240, 790)
        self.setMinimumSize(980, 650)
        self.setStyleSheet(STYLE)
        self.setAcceptDrops(True)

        # Cada elemento guarda el resultado del procesador y su documento para la miniatura.
        self.entries: list[dict] = []
        self.pending: list[dict] = []
        self.pending_index = 0
        self.sent_count = 0
        self.error_count = 0
        self.central = QWidget()
        self.central.setObjectName("central")
        self.setCentralWidget(self.central)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self.central)
        root.setContentsMargins(26, 22, 26, 18)
        root.setSpacing(14)

        heading = QHBoxLayout()
        titles = QVBoxLayout()
        title = QLabel("Envio de Formularios")
        title.setObjectName("title")
        subtitle = QLabel("Revisa los PDF y prepara los correos en Thunderbird")
        subtitle.setObjectName("subtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        heading.addLayout(titles)
        heading.addStretch(1)
        self.add_button = QPushButton("Seleccionar carpeta")
        self.add_button.clicked.connect(self._choose_folder)
        heading.addWidget(self.add_button)
        self.remove_button = QPushButton("Quitar seleccionado")
        self.remove_button.setObjectName("secondary")
        self.remove_button.clicked.connect(self._remove_selected)
        heading.addWidget(self.remove_button)
        self.clear_button = QPushButton("Vaciar lista")
        self.clear_button.setObjectName("secondary")
        self.clear_button.clicked.connect(self._clear_files)
        heading.addWidget(self.clear_button)
        root.addLayout(heading)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        root.addWidget(split, 1)

        list_card = QFrame()
        list_card.setObjectName("card")
        list_layout = QVBoxLayout(list_card)
        self.list_layout = list_layout
        list_layout.setContentsMargins(16, 14, 16, 14)
        list_layout.setSpacing(8)
        list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        list_heading = QHBoxLayout()
        list_heading.addWidget(QLabel("Archivos cargados"))
        list_heading.addStretch(1)
        self.counter_label = QLabel("0 PDF")
        self.counter_label.setObjectName("muted")
        list_heading.addWidget(self.counter_label)
        list_layout.addLayout(list_heading)
        self.drop_zone = PdfDropZone()
        self.drop_zone.filesDropped.connect(self._add_files)
        list_layout.addWidget(self.drop_zone)
        self.table = PdfTable()
        self.table.filesDropped.connect(self._add_files)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        list_layout.addWidget(self.table, 1)
        list_layout.addStretch(0)
        split.addWidget(list_card)

        detail_card = QFrame()
        detail_card.setObjectName("card")
        detail_layout = QVBoxLayout(detail_card)
        detail_layout.setContentsMargins(16, 14, 16, 14)
        detail_layout.setSpacing(8)
        self.preview_title = QLabel("Vista previa del PDF")
        self.preview_title.setStyleSheet("font-size: 12pt; font-weight: 700;")
        detail_layout.addWidget(self.preview_title)
        self.page_preview = QLabel("Selecciona un archivo para ver su primera página")
        self.page_preview.setObjectName("pagePreview")
        self.page_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_preview.setMinimumSize(220, 240)
        self.page_preview.setMaximumHeight(410)
        detail_layout.addWidget(self.page_preview, 1)
        detail_layout.addWidget(QLabel("Asunto del correo"))
        self.subject_input = QLineEdit()
        self.subject_input.setPlaceholderText("Asunto del correo")
        self.subject_input.setEnabled(False)
        detail_layout.addWidget(self.subject_input)
        detail_layout.addWidget(QLabel("Mensaje"))
        self.body_preview = QPlainTextEdit()
        self.body_preview.setPlaceholderText(
            "El mensaje de la plantilla aparecerá aquí."
        )
        self.body_preview.setMaximumHeight(155)
        self.body_preview.setEnabled(False)
        detail_layout.addWidget(self.body_preview)
        self.subject_input.textChanged.connect(self._edit_selected_message)
        self.body_preview.textChanged.connect(self._edit_selected_message)
        split.addWidget(detail_card)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setSizes([760, 420])

        footer = QHBoxLayout()
        self.status_label = QLabel(
            "Puedes arrastrar PDF a la zona superior o seleccionar una carpeta."
        )
        self.status_label.setObjectName("muted")
        footer.addWidget(self.status_label, 1)
        self.prepare_button = QPushButton("Redactar Correos (Thunderbird)")
        self.prepare_button.setEnabled(False)
        self.prepare_button.clicked.connect(self._confirm_prepare)
        footer.addWidget(self.prepare_button)
        root.addLayout(footer)

        self.table.hide()
        self.remove_button.setEnabled(False)

    def _choose_folder(self) -> None:
        """Carga todos los PDF que estén directamente dentro de la carpeta elegida."""
        folder = QFileDialog.getExistingDirectory(
            self,
            "Seleccionar carpeta con formularios PDF",
            str(Path.cwd()),
        )
        if not folder:
            return

        try:
            pdf_paths = sorted(
                (
                    path
                    for path in Path(folder).iterdir()
                    if path.is_file() and path.suffix.lower() == ".pdf"
                ),
                key=lambda path: path.name.casefold(),
            )
        except OSError as error:
            self.status_label.setText(f"No se pudo leer la carpeta: {error}")
            return

        if not pdf_paths:
            self.status_label.setText(
                "La carpeta seleccionada no contiene archivos PDF."
            )
            return

        self._add_files(pdf_paths)

    def _add_files(self, paths: list[Path]) -> None:
        known = {entry["path"].resolve() for entry in self.entries}
        added = 0
        for path in paths:
            try:
                path = path.resolve()
            except OSError:
                continue
            if not path.is_file() or path.suffix.lower() != ".pdf" or path in known:
                continue

            # El mismo procesador del modo consola determina destinatario y tipo de trámite.
            try:
                form = procesar_nombre_pdf(path)
                validation_error = ""
            except ValueError as error:
                form = None
                validation_error = str(error)

            template = obtener_plantilla(form.tipo) if form else None

            entry = {
                "path": path,
                "form": form,
                "validation_error": validation_error,
                "subject": template.asunto if template else "",
                "body": template.cuerpo if template else "",
                "edited": False,
                "document": QPdfDocument(self),
                "thumbnail": None,
                "large_preview": None,
                "pdf_error": "",
            }
            entry["document"].statusChanged.connect(
                lambda status, item=entry: self._pdf_status_changed(item, status)
            )
            self.entries.append(entry)
            known.add(path)
            self._add_table_row(entry)
            added += 1

            # Cargar cada PDF para renderizar la miniatura de su primera página.
            load_error = entry["document"].load(str(path))
            if load_error != QPdfDocument.Error.None_:
                entry["pdf_error"] = "No se pudo leer la vista previa del PDF."
                self._update_row(entry)
            elif entry["document"].status() == QPdfDocument.Status.Ready:
                self._render_previews(entry)
            else:
                QTimer.singleShot(
                    100, lambda item=entry: self._check_pdf_status(item, 0)
                )

        self._refresh_counts()
        if added:
            self.status_label.setText(
                f"Se agregaron {added} archivo(s). Revisa destinatarios y plantillas antes de continuar."
            )
            self.table.selectRow(len(self.entries) - 1)
        elif paths:
            self.status_label.setText(
                "No se agregaron archivos nuevos; comprueba que sean PDF y que no estén ya en la lista."
            )
        self._update_actions()

    def _add_table_row(self, entry: dict) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setRowHeight(row, 92)

        thumb = QLabel("PDF")
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb.setStyleSheet("color: #68758a; background: #f2f4f7; border-radius: 5px;")
        self.table.setCellWidget(row, 0, thumb)
        file_item = QTableWidgetItem(entry["path"].name)
        file_item.setData(Qt.ItemDataRole.UserRole, str(entry["path"]))
        file_item.setToolTip(str(entry["path"]))
        self.table.setItem(row, 1, file_item)
        self.table.setItem(
            row, 2, QTableWidgetItem(entry["form"].tipo if entry["form"] else "—")
        )
        self.table.setItem(
            row,
            3,
            QTableWidgetItem(entry["form"].destinatario if entry["form"] else "—"),
        )
        if entry["form"]:
            action_cell = QWidget()
            action_layout = QHBoxLayout(action_cell)
            action_layout.setContentsMargins(2, 0, 2, 0)
            action_layout.setSpacing(0)
            action_layout.addStretch(1)
            open_button = QPushButton("Ver")
            open_button.setObjectName("viewButton")
            open_button.setIcon(
                self.style().standardIcon(
                    QStyle.StandardPixmap.SP_FileDialogContentsView
                )
            )
            open_button.setIconSize(QSize(15, 15))
            open_button.setToolTip("Abrir este PDF")
            open_button.setCursor(Qt.CursorShape.PointingHandCursor)
            open_button.clicked.connect(
                lambda checked=False, item=entry: self._open_pdf(item)
            )
            action_layout.addWidget(open_button)
            action_layout.addStretch(1)
            self.table.setCellWidget(row, 4, action_cell)
        else:
            status_item = QTableWidgetItem("Nombre no válido")
            status_item.setToolTip(entry["validation_error"])
            self.table.setItem(row, 4, status_item)
        self._refresh_thumbnail(entry)

    def _entry_status(self, entry: dict) -> str:
        return "Nombre no válido"

    def _update_row(self, entry: dict) -> None:
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 1)
            if item and item.data(Qt.ItemDataRole.UserRole) == str(entry["path"]):
                if not entry["form"]:
                    status_item = self.table.item(row, 4)
                    status_item.setText(self._entry_status(entry))
                    status_item.setToolTip(entry["validation_error"])
                self._refresh_thumbnail(entry)
                break

    def _pdf_status_changed(self, entry: dict, status) -> None:
        if status == QPdfDocument.Status.Ready:
            self._render_previews(entry)
        elif status == QPdfDocument.Status.Error:
            entry["pdf_error"] = "No se pudo leer la vista previa del PDF."
            self._update_row(entry)

    def _check_pdf_status(self, entry: dict, attempt: int) -> None:
        status = entry["document"].status()
        if status == QPdfDocument.Status.Ready:
            self._render_previews(entry)
        elif status == QPdfDocument.Status.Error:
            entry["pdf_error"] = "No se pudo leer la vista previa del PDF."
            self._update_row(entry)
        elif attempt >= 50:
            entry["pdf_error"] = "La vista previa tardó demasiado en cargar."
            self._update_row(entry)
        else:
            QTimer.singleShot(
                100,
                lambda item=entry, count=attempt + 1: self._check_pdf_status(
                    item, count
                ),
            )

    def _render_previews(self, entry: dict) -> None:
        if entry["thumbnail"] is not None:
            return
        document = entry["document"]
        if document.pageCount() < 1:
            entry["pdf_error"] = "El PDF no contiene páginas para mostrar."
            self._update_row(entry)
            return
        image = document.render(0, QSize(420, 560))
        if image.isNull():
            entry["pdf_error"] = "No se pudo generar la miniatura."
            self._update_row(entry)
            return
        entry["large_preview"] = QPixmap.fromImage(image)
        entry["thumbnail"] = entry["large_preview"].scaled(
            QSize(60, 78),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._refresh_thumbnail(entry)
        if self._selected_entry() is entry:
            self._show_entry(entry)

    def _refresh_thumbnail(self, entry: dict) -> None:
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 1)
            if item and item.data(Qt.ItemDataRole.UserRole) == str(entry["path"]):
                label = self.table.cellWidget(row, 0)
                if isinstance(label, QLabel) and entry["thumbnail"]:
                    label.setText("")
                    label.setPixmap(entry["thumbnail"])
                elif isinstance(label, QLabel) and entry["pdf_error"]:
                    label.setText("Sin vista")
                break

    def _selected_entry(self) -> dict | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        index = rows[0].row()
        if 0 <= index < len(self.entries):
            return self.entries[index]
        return None

    def _selection_changed(self) -> None:
        entry = self._selected_entry()
        if entry:
            self._show_entry(entry)
        else:
            self._show_placeholder()
        self._update_actions()

    def _show_entry(self, entry: dict) -> None:
        self.preview_title.setText(entry["path"].name)
        pixmap = entry["large_preview"]
        if pixmap:
            self.page_preview.setText("")
            self.page_preview.setPixmap(
                pixmap.scaled(
                    self.page_preview.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        elif entry["pdf_error"]:
            self.page_preview.setPixmap(QPixmap())
            self.page_preview.setText(entry["pdf_error"])
        else:
            self.page_preview.setPixmap(QPixmap())
            self.page_preview.setText("Cargando vista previa…")

        # Cambiar de selección carga los valores de ese PDF sin disparar el guardado de edición.
        self.subject_input.blockSignals(True)
        self.body_preview.blockSignals(True)
        self.subject_input.setText(entry["subject"] if entry["form"] else "")
        self.body_preview.setPlainText(
            entry["body"] if entry["form"] else entry["validation_error"]
        )
        self.subject_input.blockSignals(False)
        self.body_preview.blockSignals(False)
        editable = entry["form"] is not None and not self.pending
        self.subject_input.setEnabled(editable)
        self.body_preview.setEnabled(editable)

    def _show_placeholder(self) -> None:
        self.preview_title.setText("Vista previa del PDF")
        self.page_preview.setPixmap(QPixmap())
        self.page_preview.setText("Selecciona un archivo para ver su primera página")
        self.subject_input.blockSignals(True)
        self.body_preview.blockSignals(True)
        self.subject_input.clear()
        self.body_preview.clear()
        self.subject_input.blockSignals(False)
        self.body_preview.blockSignals(False)
        self.subject_input.setEnabled(False)
        self.body_preview.setEnabled(False)

    def _edit_selected_message(self) -> None:
        entry = self._selected_entry()
        if not entry or not entry["form"] or self.pending:
            return
        entry["subject"] = self.subject_input.text()
        entry["body"] = self.body_preview.toPlainText()
        entry["edited"] = True
        self._update_row(entry)
        self.status_label.setText(
            f"Asunto y mensaje personalizados para {entry['path'].name}."
        )

    def _refresh_counts(self) -> None:
        count = len(self.entries)
        valid = sum(entry["form"] is not None for entry in self.entries)
        self.counter_label.setText(f"{count} PDF · {valid} válido(s)")
        self.table.setVisible(count > 0)

        # Sin archivos, el espacio flexible va debajo de la zona de arrastre.
        # Con archivos, pasa a la tabla para que use el espacio disponible.
        self.list_layout.setStretch(2, 1 if count else 0)
        self.list_layout.setStretch(3, 0 if count else 1)

    def _update_actions(self) -> None:
        selected = bool(self.table.selectionModel().selectedRows())
        self.remove_button.setEnabled(selected and not self.pending)
        self.prepare_button.setEnabled(
            any(entry["form"] is not None for entry in self.entries)
            and not self.pending
        )
        entry = self._selected_entry()
        editable = entry is not None and entry["form"] is not None and not self.pending
        self.subject_input.setEnabled(editable)
        self.body_preview.setEnabled(editable)

    def _remove_selected(self) -> None:
        rows = sorted(
            {index.row() for index in self.table.selectionModel().selectedRows()},
            reverse=True,
        )
        if not rows:
            return
        for row in rows:
            entry = self.entries.pop(row)
            entry["document"].close()
            entry["document"].deleteLater()
            self.table.removeRow(row)
        self._refresh_counts()
        if self.entries:
            self.table.selectRow(min(rows[-1], len(self.entries) - 1))
        else:
            self._show_placeholder()
        self._update_actions()

    def _clear_files(self) -> None:
        if not self.entries:
            return
        for entry in self.entries:
            entry["document"].close()
            entry["document"].deleteLater()
        self.entries.clear()
        self.table.setRowCount(0)
        self._refresh_counts()
        self._show_placeholder()
        self._update_actions()
        self.status_label.setText("Lista vacía. Puedes cargar otros PDF.")

    def _open_pdf(self, entry: dict) -> None:
        """Abre el PDF solo cuando se pulsa el botón Ver de su fila."""
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(entry["path"])))

    def _confirm_prepare(self) -> None:
        valid_entries = [entry for entry in self.entries if entry["form"] is not None]
        if not valid_entries:
            QMessageBox.information(
                self,
                "Sin formularios válidos",
                "Carga al menos un PDF con nombre válido.",
            )
            return

        invalid_count = len(self.entries) - len(valid_entries)
        message = (
            f"Se abrirán {len(valid_entries)} borrador(es) en Thunderbird.\n\n"
            "Revisa y envía cada correo manualmente."
        )
        if invalid_count:
            message += (
                f"\n\nSe omitirán {invalid_count} archivo(s) con nombre no válido."
            )
        answer = QMessageBox.question(
            self,
            "Confirmar preparación",
            message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self.pending = valid_entries
        self.pending_index = 0
        self.sent_count = 0
        self.error_count = 0
        self._set_busy(True)
        self._prepare_next()

    def _prepare_next(self) -> None:
        if self.pending_index >= len(self.pending):
            self.status_label.setText(
                f"Preparación finalizada: {self.sent_count} borrador(es) abierto(s), "
                f"{self.error_count} error(es)."
            )
            self.pending = []
            self._set_busy(False)
            return

        entry = self.pending[self.pending_index]
        form = entry["form"]
        self.status_label.setText(
            f"Preparando {self.pending_index + 1} de {len(self.pending)}: {form.destinatario}…"
        )
        try:
            # La función existente imprime mensajes de consola; se capturan para que
            # la interfaz siga funcionando también en el ejecutable sin consola.
            with redirect_stdout(io.StringIO()):
                preparar_correo(
                    destinatario=form.destinatario,
                    asunto=entry["subject"],
                    cuerpo=entry["body"],
                    archivo_pdf=form.archivo,
                )
            self.sent_count += 1
        except (ValueError, FileNotFoundError, OSError) as error:
            self.error_count += 1
            self.status_label.setText(f"Error con {form.archivo.name}: {error}")

        self.pending_index += 1
        # Espacia la apertura de borradores sin congelar la ventana.
        QTimer.singleShot(2000, self._prepare_next)

    def _set_busy(self, busy: bool) -> None:
        self.add_button.setEnabled(not busy)
        self.remove_button.setEnabled(
            not busy and bool(self.table.selectionModel().selectedRows())
        )
        self.clear_button.setEnabled(not busy)
        self.table.setEnabled(not busy)
        self._update_actions()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt event name
        super().resizeEvent(event)
        entry = self._selected_entry()
        if entry and entry["large_preview"]:
            self._show_entry(entry)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Envio de Formularios")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
