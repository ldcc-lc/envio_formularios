"""Interfaz SEGIP con áreas de trabajo, adjuntos y vista previa lateral."""

from datetime import date
from html import escape
from pathlib import Path
import re

from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QPixmap
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..envio_formularios.procesador import procesar_nombre_pdf, validar_correo
from .procesador import (
    convertir_fecha,
    generar_formulario,
    parsear_credenciales,
    parsear_personas,
)
from .thunderbird import redactar
from .visual import AttachmentManager, FileDropZone, MailPreview


ACTIVIDADES = ("ALTA USUARIO", "BAJA USUARIO", "RESETEO CONTRASEÑA")
ROLES = ("Usuario de consulta App", "Usuario administrador")
CREDENTIAL_CATEGORIES = ("Alta", "Reseteo")
HEADERS = (
    "N°",
    "Tipo actividad",
    "Tipo",
    "Número CI",
    "Complemento",
    "Nombres",
    "Primer apellido",
    "Segundo apellido",
    "Fecha nacimiento",
    "Cargo",
    "Correo",
    "Celular",
    "Celular referencia",
)
FIRMA_HTML = """<p>Estimad@,</p>
<p>Según requerimiento del SEGIP, previamente necesitamos el formulario adjunto. Por favor, remita una copia escaneada firmada en la primera y última hoja del documento, en formato PDF.</p>
<p>Saludos cordiales.</p>"""
CREDENTIAL_BEFORE = """<p>Estimado(s):</p>
<p>En atención a lo solicitado, se procedió al alta o restablecimiento de la contraseña del usuario, conforme al siguiente detalle:</p>"""
CREDENTIAL_AFTER = """<p>Por motivos de seguridad, se solicita que la contraseña temporal sea actualizada durante el transcurso del día, una vez realizado el ingreso al sistema.</p>
<p>Nota: Se recomienda verificar que la institución asociada al usuario sea la correcta, a fin de evitar inconvenientes en el acceso o uso del sistema.</p>
<p>Saludos cordiales.</p>"""


def _compact_credential_html(body: str) -> str:
    # Qt serializes paragraphs with 12px margins; Thunderbird may preserve them.
    # Use div blocks with explicit small spacing in the outgoing message.
    body = re.sub(
        r"<p\b[^>]*>",
        '<div style="margin:0 0 8px 0; padding:0; line-height:1.2;">',
        body,
        flags=re.IGNORECASE,
    )
    body = re.sub(r"</p\s*>", "</div>", body, flags=re.IGNORECASE)
    return body


def _compact_plain_email_html(text: str) -> str:
    blocks = []
    for line in text.splitlines():
        line = line.strip()
        if line:
            blocks.append(
                '<div style="margin:0 0 8px 0; padding:0; line-height:1.2;">'
                f"{escape(line)}</div>"
            )
    return "".join(blocks)


def _confirm(parent: QWidget, title: str, message: str) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(message)
    yes = box.addButton("Sí", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("No", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(yes)
    box.exec()
    return box.clickedButton() is yes


def _paragraphs(text: str) -> str:
    return "".join(
        f"<p>{escape(line) if line else '&nbsp;'}</p>" for line in text.splitlines()
    )


class ClipboardTable(QTableWidget):
    """Editable input table that accepts spreadsheet or pipe-delimited paste."""

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt event name
        if event.matches(QKeySequence.StandardKey.Paste):
            self._paste_rows()
            return
        super().keyPressEvent(event)

    def _paste_rows(self) -> None:
        text = QApplication.clipboard().text()
        rows = []
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if "\t" in line:
                values = [part.strip() for part in line.split("\t")]
            elif "|" in line:
                values = [part.strip() for part in line.strip("|").split("|")]
                if all(re.fullmatch(r":?-{3,}:?", value) for value in values):
                    continue
            else:
                values = [line]
            values = values[: self.columnCount()]
            if (
                len(values) >= 2
                and values[0].casefold() in {"login", "usuario"}
                and values[1].casefold()
                in {"nombre", "nombre completo", "contraseña", "contraseña temporal"}
            ):
                continue
            values = [
                re.sub(r"^\[([^\]]+)\]\(mailto:([^\)]+)\)$", r"\2", value, flags=re.I)
                for value in values
            ]
            rows.append(values)
        if not rows:
            return

        start_row = max(0, self.currentRow())
        start_column = max(0, self.currentColumn())
        if start_column and max(map(len, rows)) + start_column > self.columnCount():
            start_column = 0
        required_rows = start_row + len(rows)
        while self.rowCount() < required_rows:
            self.insertRow(self.rowCount())
        for row_offset, values in enumerate(rows):
            target_row = start_row + row_offset
            for column_offset, value in enumerate(values):
                target_column = start_column + column_offset
                if target_column >= self.columnCount():
                    break
                self.setItem(target_row, target_column, QTableWidgetItem(value))
        self.setCurrentCell(start_row, start_column)
        self.scrollToItem(self.item(start_row, start_column))


class SegipWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.generated_path: Path | None = None
        self.pdf_queue: list[tuple[Path, str, str, str, list[Path]]] = []
        self.credential_queue: list[tuple[str, str, str, str, str, str]] = []
        self._credential_preview_row: int | None = None
        self._loading_people = False
        self.setStyleSheet("""
            QWidget#segipPage { background:#f4f6fa; color:#172033; font-family:"Segoe UI", Arial; }
            QFrame#workPanel { background:#eef4fb; border:1px solid #dce6f1; border-radius:9px; }
            QFrame#mailPreview { background:#eef4fb; border:1px solid #dce6f1; border-radius:9px; }
            QPlainTextEdit, QTableWidget, QLineEdit, QTextEdit {
                background:white; border:1px solid #dce3ec; border-radius:5px; padding:4px;
            }
            QPushButton { background:#1f4e79; color:white; border:0; border-radius:7px; padding:7px 10px; font-weight:600; }
            QPushButton#secondary { background:#e3ebf5; color:#26364d; }
            QHeaderView::section { background:#dce8f6; padding:6px; border:0; color:#405674; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        heading = QLabel("Correo Accesos")
        heading.setStyleSheet("font-size:20pt; font-weight:700; color:#15243a;")
        root.addWidget(heading)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        self.work_panel = QFrame()
        self.work_panel.setObjectName("workPanel")
        work_layout = QVBoxLayout(self.work_panel)
        work_layout.setContentsMargins(12, 10, 12, 10)
        self.tabs = QTabWidget()
        work_layout.addWidget(self.tabs, 1)
        self._build_f512()
        self._build_signatures()
        self._build_credentials()
        self.preview = MailPreview()
        split.addWidget(self.work_panel)
        split.addWidget(self.preview)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setSizes([790, 390])
        root.addWidget(split, 1)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.preview.resetRequested.connect(self._reset_active_preview)
        self.preview.compose.clicked.connect(self._compose_active)
        self._last_tab_index = self.tabs.currentIndex()
        self._refresh_active_preview()

    def _editable_item(self, text: str, editable: bool = True) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        if editable:
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
        else:
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        return item

    def _remove_selected_rows(self, table: QTableWidget) -> None:
        rows = {item.row() for item in table.selectionModel().selectedRows()}
        if not rows and table.currentRow() >= 0:
            rows.add(table.currentRow())
        for row in sorted(rows, reverse=True):
            table.removeRow(row)
        if table is getattr(self, "people_table", None):
            for index in range(table.rowCount()):
                item = table.item(index, 0)
                if item:
                    item.setText(str(index + 1))

    def _build_f512(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        note = QLabel(
            "Ingresa una persona por fila y completa LOGIN, NOMBRE, CARNET, CORREO, OFICINA y CARGO."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        self.people_input_table = ClipboardTable(1, 6)
        self.people_input_table.setHorizontalHeaderLabels(
            ("LOGIN", "NOMBRE", "CARNET", "CORREO", "OFICINA", "CARGO")
        )
        self.people_input_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.people_input_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectItems
        )
        self.people_input_table.verticalHeader().setVisible(False)
        self.people_input_table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked
            | QTableWidget.EditTrigger.EditKeyPressed
            | QTableWidget.EditTrigger.AnyKeyPressed
        )
        self.people_input_table.setMaximumHeight(170)
        layout.addWidget(self.people_input_table)
        row_buttons = QHBoxLayout()
        add_row = QPushButton("Agregar fila")
        add_row.clicked.connect(self._add_people_input_row)
        row_buttons.addWidget(add_row)
        remove_row = QPushButton("Quitar fila")
        remove_row.setObjectName("secondary")
        remove_row.clicked.connect(self._remove_people_input_row)
        row_buttons.addWidget(remove_row)
        load = QPushButton("Cargar tabla")
        load.clicked.connect(self._load_people)
        clear_text = QPushButton("Limpiar tabla")
        clear_text.setObjectName("secondary")
        clear_text.clicked.connect(self._clear_people_input)
        row_buttons.addWidget(load)
        row_buttons.addWidget(clear_text)
        row_buttons.addStretch(1)
        layout.addLayout(row_buttons)

        action_buttons = QHBoxLayout()
        remove = QPushButton("Quitar fila seleccionada")
        remove.setObjectName("secondary")
        remove.clicked.connect(lambda: self._remove_selected_rows(self.people_table))
        clear = QPushButton("Vaciar filas")
        clear.setObjectName("secondary")
        clear.clicked.connect(self._clear_people)
        generate = QPushButton("Generar formulario F-512")
        generate.clicked.connect(self._generate)
        action_buttons.addStretch(1)
        action_buttons.addWidget(remove)
        action_buttons.addWidget(clear)
        action_buttons.addWidget(generate)
        layout.addLayout(action_buttons)
        self.people_table = QTableWidget(0, len(HEADERS))
        self.people_table.setHorizontalHeaderLabels(HEADERS)
        self.people_table.verticalHeader().setVisible(False)
        self.people_table.setAlternatingRowColors(True)
        self.people_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.people_table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked
            | QTableWidget.EditTrigger.EditKeyPressed
            | QTableWidget.EditTrigger.AnyKeyPressed
        )
        self.people_table.horizontalHeader().setStretchLastSection(True)
        self.people_table.itemSelectionChanged.connect(self._refresh_active_preview)
        layout.addWidget(self.people_table, 1)
        self.request_files = AttachmentManager(
            "Archivos que iran adjuntos al correo de SEGIP"
        )
        layout.addWidget(self.request_files)
        self.tabs.addTab(page, "Solicitud F-512 SEGIP")

    def _add_people_input_row(self) -> None:
        row = self.people_input_table.rowCount()
        self.people_input_table.insertRow(row)
        self.people_input_table.setItem(row, 0, QTableWidgetItem())
        self.people_input_table.setCurrentCell(row, 0)
        self.people_input_table.scrollToItem(self.people_input_table.item(row, 0))

    def _remove_people_input_row(self) -> None:
        row = self.people_input_table.currentRow()
        if row >= 0:
            self.people_input_table.removeRow(row)
        if self.people_input_table.rowCount() == 0:
            self.people_input_table.insertRow(0)
        self.people_input_table.setCurrentCell(0, 0)

    def _clear_people_input(self) -> None:
        self.people_input_table.clearContents()
        self.people_input_table.setRowCount(1)
        self.people_input_table.setItem(0, 0, QTableWidgetItem())
        self.people_input_table.setCurrentCell(0, 0)
        self.people_input_table.setFocus()
        self.people_input_table.scrollToItem(
            self.people_input_table.item(0, 0),
            QTableWidget.ScrollHint.PositionAtTop,
        )
        self.people_input_table.verticalScrollBar().setValue(
            self.people_input_table.verticalScrollBar().minimum()
        )
        self.people_input_table.horizontalScrollBar().setValue(
            self.people_input_table.horizontalScrollBar().minimum()
        )

    def _load_people(self) -> None:
        lines = []
        for row in range(self.people_input_table.rowCount()):
            values = []
            for column in range(6):
                item = self.people_input_table.item(row, column)
                values.append(item.text().strip() if item else "")
            if any(values):
                lines.append(" | ".join(values))
        records, errors = parsear_personas("\n".join(lines))
        if not records and not errors:
            QMessageBox.information(
                self, "Sin datos", "Completa al menos una fila de la tabla."
            )
            return
        existing_ci = {
            item.text().strip().casefold()
            for row in range(self.people_table.rowCount())
            if (item := self.people_table.item(row, 3)) is not None
            and item.text().strip()
        }
        loaded = 0
        duplicates = 0
        self._loading_people = True
        for record in records:
            ci_key = record["ci"].strip().casefold()
            if ci_key in existing_ci:
                duplicates += 1
                continue
            row = self.people_table.rowCount()
            self.people_table.insertRow(row)
            self.people_table.setItem(row, 0, self._editable_item(str(row + 1), False))
            activity = QComboBox()
            activity.addItems(ACTIVIDADES)
            activity.setCurrentText(record["actividad"])
            activity.currentTextChanged.connect(self._refresh_request_preview)
            self.people_table.setCellWidget(row, 1, activity)
            role = QComboBox()
            role.addItems(ROLES)
            role.setCurrentText(record["tipo"])
            self.people_table.setCellWidget(row, 2, role)
            values = (
                record["ci"],
                record["complemento"],
                record["nombres"],
                record["apellido1"],
                record["apellido2"],
                record["nacimiento"],
                record["cargo"],
                record["correo"],
                record["celular"],
                record["referencia"],
            )
            for column, value in enumerate(values, 3):
                self.people_table.setItem(row, column, self._editable_item(value))
            existing_ci.add(ci_key)
            loaded += 1
        self._loading_people = False
        self.people_table.resizeColumnsToContents()
        message = f"Se cargaron {loaded} persona(s)."
        if duplicates:
            message += (
                f"\nSe omitieron {duplicates} fila(s) porque su CI ya estaba cargado."
            )
        if errors:
            message += "\n\n" + "\n".join(errors[:10])
        QMessageBox.information(self, "Carga de datos", message)
        self._refresh_request_preview()

    def _clear_people(self) -> None:
        self.people_table.setRowCount(0)
        self._refresh_request_preview()

    def _read_people(self) -> list[dict]:
        result = []
        for row in range(self.people_table.rowCount()):

            def cell(column: int) -> str:
                item = self.people_table.item(row, column)
                return item.text().strip() if item else ""

            activity = self.people_table.cellWidget(row, 1)
            role = self.people_table.cellWidget(row, 2)
            record = {
                "actividad": activity.currentText()
                if isinstance(activity, QComboBox)
                else "",
                "tipo": role.currentText() if isinstance(role, QComboBox) else "",
                "ci": cell(3),
                "complemento": cell(4),
                "nombres": cell(5),
                "apellido1": cell(6),
                "apellido2": cell(7),
                "nacimiento": cell(8),
                "cargo": cell(9),
                "correo": cell(10),
                "celular": cell(11),
                "referencia": cell(12),
            }
            for key, label in (
                ("ci", "CI"),
                ("nombres", "nombres"),
                ("apellido1", "primer apellido"),
                ("nacimiento", "fecha de nacimiento"),
                ("correo", "correo"),
                ("celular", "celular"),
            ):
                if not record[key]:
                    raise ValueError(f"Fila {row + 1}: completa {label}.")
            if not validar_correo(record["correo"]):
                raise ValueError(f"Fila {row + 1}: el correo no tiene formato válido.")
            if not re.fullmatch(r"[67]\d{7}", record["celular"]):
                raise ValueError(
                    f"Fila {row + 1}: el celular debe tener 8 dígitos e iniciar con 6 o 7."
                )
            convertir_fecha(record["nacimiento"])
            result.append(record)
        if not result:
            raise ValueError("Agrega al menos una persona.")
        return result

    def _generate(self) -> None:
        try:
            people = self._read_people()
        except ValueError as error:
            QMessageBox.warning(self, "Revisar datos", str(error))
            return
        default_name = f"FORM512_SEGIP_{date.today():%Y%m%d}.xlsx"
        selected, _ = QFileDialog.getSaveFileName(
            self, "Guardar formulario F-512", default_name, "Excel (*.xlsx)"
        )
        if not selected:
            return
        destination = Path(selected)
        if destination.suffix.lower() != ".xlsx":
            destination = destination.with_suffix(".xlsx")
        try:
            self.generated_path = generar_formulario(people, destination)
            self.request_files.add_paths([self.generated_path])
        except (OSError, ValueError, RuntimeError, KeyError) as error:
            QMessageBox.critical(self, "No se pudo generar", str(error))
            return
        self._refresh_request_preview()
        QMessageBox.information(
            self, "F-512 generado", f"Saved and added to attachments:\n{destination}"
        )

    def _request_content(self) -> tuple[str, str, str]:
        activities = []
        labels = {
            "ALTA USUARIO": "ALTA",
            "BAJA USUARIO": "BAJA",
            "RESETEO CONTRASEÑA": "RESETEO",
        }
        try:
            people = self._read_people()
        except ValueError:
            people = []
        for activity, label in labels.items():
            if any(person["actividad"] == activity for person in people):
                activities.append(label)
        if not activities:
            activities = ["ALTA", "BAJA", "RESETEO"]
        action = " / ".join(activities)
        subject = f"{action} de contraseña {date.today():%d/%m/%Y}"
        body = (
            "<p>Buenas tardes estimados Sres. SEGIP:</p>"
            f"<p>Se solicita el trámite de {escape(action)} de los funcionarios detallados en el archivo adjunto.</p>"
            "<p>Se agradece la ayuda.</p><p>Saludos Cordiales</p></p>"
        )
        return "contactosegip@segip.gob.bo", subject, body

    def _refresh_request_preview(self, *_args) -> None:
        if hasattr(self, "preview") and self.tabs.currentIndex() == 0:
            self.preview.set_message(*self._request_content())

    def _build_signatures(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(
            QLabel(
                "Carga PDF sin firma. Se prepara un correo por cada PDF; su destinatario se obtiene del nombre del archivo."
            )
        )
        zone = FileDropZone("Arrastra aquí los PDF")
        zone.pathsDropped.connect(self._add_pdfs)
        layout.addWidget(zone)
        controls = QHBoxLayout()
        choose = QPushButton("Seleccionar PDF")
        choose.clicked.connect(self._select_pdfs)
        remove = QPushButton("Quitar fila seleccionada")
        remove.setObjectName("secondary")
        remove.clicked.connect(lambda: self._remove_selected_rows(self.pdf_table))
        clear = QPushButton("Vaciar filas")
        clear.setObjectName("secondary")
        clear.clicked.connect(self._clear_pdfs)
        controls.addWidget(choose)
        controls.addWidget(remove)
        controls.addWidget(clear)
        controls.addStretch(1)
        layout.addLayout(controls)
        self.pdf_table = QTableWidget(0, 5)
        self.pdf_table.setHorizontalHeaderLabels(
            ("Vista", "Archivo PDF", "Destinatario", "Estado", "Acción")
        )
        self.pdf_table.setColumnWidth(0, 78)
        self.pdf_table.setColumnWidth(2, 210)
        self.pdf_table.setColumnWidth(3, 105)
        self.pdf_table.setColumnWidth(4, 82)
        self.pdf_table.verticalHeader().setVisible(False)
        self.pdf_table.verticalHeader().setDefaultSectionSize(78)
        self.pdf_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.pdf_table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked
            | QTableWidget.EditTrigger.EditKeyPressed
        )
        header = self.pdf_table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.pdf_table.itemSelectionChanged.connect(self._refresh_signature_preview)
        self.pdf_table.itemChanged.connect(self._refresh_signature_preview)
        layout.addWidget(self.pdf_table, 1)
        self.tabs.addTab(page, "Solicitar Formulario Alta SEGIP")

    def _clear_pdfs(self) -> None:
        self.pdf_table.setRowCount(0)
        self._refresh_signature_preview()

    def _select_pdfs(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Seleccionar PDF", "", "PDF (*.pdf)"
        )
        self._add_pdfs(paths)

    def _add_pdfs(self, paths: list[str | Path]) -> None:
        existing = {
            Path(self.pdf_table.item(row, 1).data(Qt.ItemDataRole.UserRole)).resolve()
            for row in range(self.pdf_table.rowCount())
            if self.pdf_table.item(row, 1)
        }
        for raw in paths:
            path = Path(raw)
            if (
                not path.is_file()
                or path.suffix.lower() != ".pdf"
                or path.resolve() in existing
            ):
                continue
            row = self.pdf_table.rowCount()
            self.pdf_table.insertRow(row)
            self.pdf_table.setRowHeight(row, 78)
            thumbnail = QLabel("PDF")
            thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
            thumbnail.setStyleSheet(
                "background:#edf2f7; color:#62748a; border-radius:4px;"
            )
            document = QPdfDocument(self)
            if (
                document.load(str(path)) == QPdfDocument.Error.None_
                and document.pageCount() > 0
            ):
                image = document.render(0, QSize(52, 68))
                if not image.isNull():
                    thumbnail.setText("")
                    thumbnail.setPixmap(
                        QPixmap.fromImage(image).scaled(
                            QSize(52, 68),
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )
            document.close()
            document.deleteLater()
            self.pdf_table.setCellWidget(row, 0, thumbnail)
            file_item = self._editable_item(path.name, False)
            file_item.setData(Qt.ItemDataRole.UserRole, str(path.resolve()))
            file_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            try:
                email = procesar_nombre_pdf(path).destinatario
                status = "Listo"
            except ValueError:
                email, status = "", "Completa el correo"
            self.pdf_table.setItem(row, 1, file_item)
            email_item = self._editable_item(email)
            email_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            status_item = self._editable_item(status, False)
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.pdf_table.setItem(row, 2, email_item)
            self.pdf_table.setItem(row, 3, status_item)
            open_button = QPushButton("Ver")
            open_button.setObjectName("secondary")
            open_button.setFixedSize(58, 30)
            open_button.clicked.connect(
                lambda checked=False, file_path=path.resolve(): (
                    QDesktopServices.openUrl(QUrl.fromLocalFile(str(file_path)))
                )
            )
            action_cell = QWidget()
            action_layout = QHBoxLayout(action_cell)
            action_layout.setContentsMargins(0, 0, 0, 0)
            action_layout.addWidget(open_button, alignment=Qt.AlignmentFlag.AlignCenter)
            self.pdf_table.setCellWidget(row, 4, action_cell)
            existing.add(path.resolve())
        self._refresh_signature_preview()

    def _signature_selected(self) -> tuple[Path, str] | None:
        row = self.pdf_table.currentRow()
        if row < 0 and self.pdf_table.rowCount():
            row = 0
        if row < 0:
            return None
        file_item, email_item = self.pdf_table.item(row, 1), self.pdf_table.item(row, 2)
        if not file_item:
            return None
        path = Path(file_item.data(Qt.ItemDataRole.UserRole))
        email = email_item.text().strip() if email_item else ""
        return path, email

    def _refresh_signature_preview(self, *_args) -> None:
        if not hasattr(self, "preview") or self.tabs.currentIndex() != 1:
            return
        selected = self._signature_selected()
        recipient = selected[1] if selected else ""
        self.preview.set_message(recipient, "SEGIP - FORMULARIO", FIRMA_HTML)

    def _build_credentials(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(
            QLabel("Ingresa una fila por usuario con su contraseña temporal.")
        )
        self.credential_input_table = ClipboardTable(1, 2)
        self.credential_input_table.setHorizontalHeaderLabels(
            ("Usuario", "Contraseña temporal")
        )
        self.credential_input_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.credential_input_table.verticalHeader().setVisible(False)
        self.credential_input_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectItems
        )
        self.credential_input_table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked
            | QTableWidget.EditTrigger.EditKeyPressed
            | QTableWidget.EditTrigger.AnyKeyPressed
        )
        self.credential_input_table.setMaximumHeight(150)
        layout.addWidget(self.credential_input_table)
        input_controls = QHBoxLayout()
        add_input = QPushButton("Agregar fila")
        add_input.clicked.connect(self._add_credential_input_row)
        input_controls.addWidget(add_input)
        remove_input = QPushButton("Quitar fila")
        remove_input.setObjectName("secondary")
        remove_input.clicked.connect(self._remove_credential_input_row)
        input_controls.addWidget(remove_input)
        load = QPushButton("Cargar tabla")
        load.clicked.connect(self._load_credentials)
        input_controls.addWidget(load)
        clear_input = QPushButton("Limpiar tabla")
        clear_input.setObjectName("secondary")
        clear_input.clicked.connect(self._clear_credential_input)
        input_controls.addWidget(clear_input)
        input_controls.addStretch(1)
        layout.addLayout(input_controls)

        table_controls = QHBoxLayout()
        table_controls.addStretch(1)
        remove = QPushButton("Quitar fila seleccionada")
        remove.setObjectName("secondary")
        remove.clicked.connect(
            lambda: self._remove_selected_rows(self.credential_table)
        )
        clear = QPushButton("Vaciar filas")
        clear.setObjectName("secondary")
        clear.clicked.connect(self._clear_credentials)
        table_controls.addWidget(remove)
        table_controls.addWidget(clear)
        layout.addLayout(table_controls)

        self.credential_table = QTableWidget(0, 3)
        self.credential_table.setHorizontalHeaderLabels(
            ("Categoría", "Usuario", "Contraseña temporal")
        )
        self.credential_table.verticalHeader().setVisible(False)
        self.credential_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.credential_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.credential_table.itemSelectionChanged.connect(
            self._refresh_credential_preview
        )
        self.credential_table.itemChanged.connect(self._refresh_credential_preview)
        layout.addWidget(self.credential_table, 1)
        self.tabs.addTab(page, "Enviar Contraseñas")

    def _add_credential_input_row(self) -> None:
        row = self.credential_input_table.rowCount()
        self.credential_input_table.insertRow(row)
        self.credential_input_table.setItem(row, 0, QTableWidgetItem())
        self.credential_input_table.setCurrentCell(row, 0)
        self.credential_input_table.scrollToItem(
            self.credential_input_table.item(row, 0)
        )

    def _remove_credential_input_row(self) -> None:
        row = self.credential_input_table.currentRow()
        if row >= 0:
            self.credential_input_table.removeRow(row)
        if self.credential_input_table.rowCount() == 0:
            self.credential_input_table.insertRow(0)
        self.credential_input_table.setCurrentCell(0, 0)

    def _clear_credential_input(self) -> None:
        self.credential_input_table.clearContents()
        self.credential_input_table.setRowCount(1)
        self.credential_input_table.setItem(0, 0, QTableWidgetItem())
        self.credential_input_table.setCurrentCell(0, 0)
        self.credential_input_table.setFocus()
        self.credential_input_table.scrollToItem(
            self.credential_input_table.item(0, 0),
            QTableWidget.ScrollHint.PositionAtTop,
        )
        self.credential_input_table.verticalScrollBar().setValue(
            self.credential_input_table.verticalScrollBar().minimum()
        )
        self.credential_input_table.horizontalScrollBar().setValue(
            self.credential_input_table.horizontalScrollBar().minimum()
        )

    def _clear_credentials(self) -> None:
        self.credential_table.setRowCount(0)
        self._refresh_credential_preview()

    def _load_credentials(self) -> None:
        lines = []
        for row in range(self.credential_input_table.rowCount()):
            user_item = self.credential_input_table.item(row, 0)
            password_item = self.credential_input_table.item(row, 1)
            user = user_item.text().strip() if user_item else ""
            password = password_item.text().strip() if password_item else ""
            if user or password:
                lines.append(f"{user} | {password}")
        rows, errors = parsear_credenciales("\n".join(lines))
        existing_users = {
            item.text().strip().casefold()
            for row in range(self.credential_table.rowCount())
            if (item := self.credential_table.item(row, 1)) is not None
        }
        loaded = 0
        duplicates = 0
        for user, category, password in rows:
            user_key = user.strip().casefold()
            if user_key in existing_users:
                duplicates += 1
                continue
            index = self.credential_table.rowCount()
            self.credential_table.insertRow(index)
            user_item = self._editable_item(user)
            user_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.credential_table.setItem(index, 1, user_item)
            category_combo = QComboBox()
            category_combo.addItems(CREDENTIAL_CATEGORIES)
            category_combo.setCurrentText(category)
            category_combo.setEditable(True)
            category_combo.lineEdit().setReadOnly(True)
            category_combo.lineEdit().setAlignment(Qt.AlignmentFlag.AlignCenter)
            category_combo.currentTextChanged.connect(
                lambda value, item=user_item: self._on_credential_category_changed(
                    item.row(), value
                )
            )
            self.credential_table.setCellWidget(index, 0, category_combo)
            password_item = self._editable_item(password)
            password_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.credential_table.setItem(index, 2, password_item)
            existing_users.add(user_key)
            loaded += 1
        message = f"Se cargaron {loaded} fila(s)."
        if duplicates:
            message += f"\nSe omitieron {duplicates} usuario(s) duplicado(s)."
        if errors:
            message += "\n\n" + "\n".join(errors[:10])
        QMessageBox.information(self, "Carga de credenciales", message)
        self._refresh_credential_preview()

    def _credential_selected(self) -> tuple[str, str, str] | None:
        row = self.credential_table.currentRow()
        if row < 0 and self.credential_table.rowCount():
            row = 0
        if row < 0:
            return None
        user_item = self.credential_table.item(row, 1)
        password_item = self.credential_table.item(row, 2)
        category = self.credential_table.cellWidget(row, 0)
        return (
            user_item.text().strip() if user_item else "",
            category.currentText() if isinstance(category, QComboBox) else "Alta",
            password_item.text().strip() if password_item else "",
        )

    def _credential_table(self, user: str, password: str) -> str:
        return (
            '<table border="1" cellpadding="6" cellspacing="1" style="border-collapse:collapse;">'
            '<tr style="background-color:#e8f1fb;"><th>USUARIO</th><th>CONTRASEÑA</th></tr>'
            f"<tr><td>{escape(user)}</td><td>{escape(password)}</td></tr></table>"
        )

    def _credential_body_for_category(
        self, user: str, password: str, category: str
    ) -> str:
        action = "reseteo" if category == "Reseteo" else "Alta"
        before = CREDENTIAL_BEFORE.replace("alta o restablecimiento", action)
        return before + self._credential_table(user, password) + CREDENTIAL_AFTER

    def _set_credential_body_category(self, body: str, category: str) -> str:
        action = "reseteo" if category == "Reseteo" else "Alta"
        return re.sub(
            r"(se procedi[oó] al )(?:alta|reseteo|restablecimiento)( de la contraseña del usuario, conforme al siguiente detalle:)",
            lambda match: f"{match.group(1)}{action}{match.group(2)}",
            body,
            count=1,
            flags=re.IGNORECASE,
        )

    def _refresh_credential_preview(self, *_args) -> None:
        if not hasattr(self, "preview") or self.tabs.currentIndex() != 2:
            return

        row = self.credential_table.currentRow()
        if row < 0 and self.credential_table.rowCount():
            row = 0
        if row != self._credential_preview_row:
            self._save_credential_preview()

        self._credential_preview_row = row
        item = self.credential_table.item(row, 1) if row >= 0 else None
        state = item.data(Qt.ItemDataRole.UserRole + 1) if item else None
        category_combo = self.credential_table.cellWidget(row, 0) if row >= 0 else None
        category = (
            category_combo.currentText()
            if isinstance(category_combo, QComboBox)
            else "Alta"
        )
        if state:
            body = self._set_credential_body_category(state["body"], category)
            self.preview.set_message(state["to"], state["subject"], body)
            return

        selected = self._credential_selected()
        user, category, password = (
            selected if selected else ("USUARIO", "Alta", "CONTRASEÑA")
        )
        self.preview.set_message(
            "", "SEGIP", self._credential_body_for_category(user, password, category)
        )

    def _save_credential_preview(self) -> None:
        row = self._credential_preview_row
        if row is None or row < 0 or row >= self.credential_table.rowCount():
            return
        item = self.credential_table.item(row, 1)
        if item is None or not hasattr(self, "preview"):
            return
        item.setData(
            Qt.ItemDataRole.UserRole + 1,
            {
                "to": self.preview.to.text(),
                "subject": self.preview.subject.text(),
                "body": self.preview.body.toHtml(),
            },
        )

    def _on_tab_changed(self, index: int) -> None:
        if self._last_tab_index == 2:
            self._save_credential_preview()
            self._credential_preview_row = None
        self._last_tab_index = index
        self._refresh_active_preview()

    def _reset_active_preview(self) -> None:
        if self.tabs.currentIndex() == 2:
            row = self.credential_table.currentRow()
            if row < 0 and self.credential_table.rowCount():
                row = 0
            item = self.credential_table.item(row, 1) if row >= 0 else None
            if item:
                item.setData(Qt.ItemDataRole.UserRole + 1, None)
            self._credential_preview_row = row
            self._refresh_credential_preview()
        else:
            self._refresh_active_preview()

    def _on_credential_category_changed(self, row: int, category: str) -> None:
        if row < 0 or row >= self.credential_table.rowCount():
            return
        item = self.credential_table.item(row, 1)
        state = item.data(Qt.ItemDataRole.UserRole + 1) if item else None
        if state:
            state["body"] = self._set_credential_body_category(state["body"], category)
            item.setData(Qt.ItemDataRole.UserRole + 1, state)
        if self.tabs.currentIndex() == 2 and row == self._credential_preview_row:
            body = self._set_credential_body_category(
                self.preview.body.toHtml(), category
            )
            self.preview.set_message(
                self.preview.to.text(), self.preview.subject.text(), body
            )
            self._save_credential_preview()

    def _refresh_active_preview(self, *_args) -> None:
        if not hasattr(self, "preview"):
            return
        if self.tabs.currentIndex() == 0:
            self._refresh_request_preview()
        elif self.tabs.currentIndex() == 1:
            self._refresh_signature_preview()
        else:
            self._refresh_credential_preview()

    def _compose_active(self) -> None:
        index = self.tabs.currentIndex()
        if index == 0:
            self._compose_request()
        elif index == 1:
            self._compose_signatures()
        else:
            self._compose_credentials()

    def _compose_request(self) -> None:
        try:
            people = self._read_people()
            if not self.generated_path or not self.generated_path.is_file():
                raise ValueError("Primero genera el F-512.")
            # Actualiza el archivo para incluir las ediciones hechas después de guardarlo.
            generar_formulario(people, self.generated_path)
        except (OSError, ValueError, RuntimeError, KeyError) as error:
            QMessageBox.warning(self, "Revisar solicitud", str(error))
            return
        attachments = self.request_files.paths()
        if self.generated_path.resolve() not in {
            path.resolve() for path in attachments
        }:
            QMessageBox.information(
                self,
                "Adjunta el F-512",
                "Add the generated F-512 to the attachments area to continue.",
            )
            return
        to, subject, _body = self.preview.message()
        body = _compact_plain_email_html(self.preview.body.toPlainText())
        if not to or not subject:
            QMessageBox.warning(
                self, "Completa el correo", "Indica destinatario y asunto."
            )
            return
        if not _confirm(
            self,
            "Confirmar borrador",
            f"Se abrirá un borrador para {to} con {len(attachments)} adjunto(s).",
        ):
            return
        try:
            redactar(to, subject, body, attachments, formato_html=True)
        except (FileNotFoundError, OSError) as error:
            QMessageBox.critical(self, "No se pudo abrir Thunderbird", str(error))

    def _compose_signatures(self) -> None:
        selected = {
            item.row() for item in self.pdf_table.selectionModel().selectedRows()
        }
        rows = sorted(selected) if selected else list(range(self.pdf_table.rowCount()))
        if not rows:
            QMessageBox.information(
                self, "Sin PDF", "Carga los PDF para los que necesitas pedir firma."
            )
            return
        subject = self.preview.subject.text().strip()
        body = _compact_plain_email_html(self.preview.body.toPlainText())
        if not subject:
            QMessageBox.warning(self, "Completa el correo", "Indica el asunto.")
            return
        queue = []
        for row in rows:
            file_item, email_item = (
                self.pdf_table.item(row, 1),
                self.pdf_table.item(row, 2),
            )
            if not file_item:
                continue
            path = Path(file_item.data(Qt.ItemDataRole.UserRole))
            email = email_item.text().strip() if email_item else ""
            if not path.is_file() or not validar_correo(email):
                continue
            queue.append((path, email, subject, body, [path]))
        if not queue:
            QMessageBox.information(
                self, "Sin correos válidos", "Revisa destinatarios y archivos PDF."
            )
            return
        if not _confirm(
            self,
            "Confirmar preparación",
            f"Se abrirán {len(queue)} borrador(es), uno por PDF.",
        ):
            return
        self.pdf_queue = queue
        self._next_pdf()

    def _next_pdf(self) -> None:
        if not self.pdf_queue:
            return
        path, email, subject, body, attachments = self.pdf_queue.pop(0)
        try:
            redactar(email, subject, body, attachments, formato_html=True)
        except (FileNotFoundError, OSError) as error:
            QMessageBox.warning(self, "Error al abrir correo", f"{path.name}: {error}")
        if self.pdf_queue:
            QTimer.singleShot(1000, self._next_pdf)

    def _compose_credentials(self) -> None:
        self._save_credential_preview()
        selected = {
            item.row() for item in self.credential_table.selectionModel().selectedRows()
        }
        rows = (
            sorted(selected)
            if selected
            else list(range(self.credential_table.rowCount()))
        )
        if not rows:
            QMessageBox.information(
                self, "Sin credenciales", "Carga usuario y contraseña."
            )
            return
        queue = []
        for row in rows:
            user_item = self.credential_table.item(row, 1)
            password_item = self.credential_table.item(row, 2)
            category_combo = self.credential_table.cellWidget(row, 0)
            user = user_item.text().strip() if user_item else ""
            password = password_item.text().strip() if password_item else ""
            category = (
                category_combo.currentText()
                if isinstance(category_combo, QComboBox)
                else "Alta"
            )
            if not user or not password:
                continue
            state = user_item.data(Qt.ItemDataRole.UserRole + 1) if user_item else None
            if state:
                to = state["to"].strip()
                subject = state["subject"].strip()
                template = self._set_credential_body_category(state["body"], category)
            else:
                to = ""
                subject = "SEGIP"
                template = self._credential_body_for_category(user, password, category)
            if not subject:
                QMessageBox.warning(
                    self, "Completa el correo", f"Indica el asunto para {user}."
                )
                return
            body, matches = re.subn(
                r"<table\b.*?</table>",
                lambda _match: self._credential_table(user, password),
                template,
                count=1,
                flags=re.IGNORECASE | re.DOTALL,
            )
            if not matches:
                body = self._credential_body_for_category(user, password, category)
            body = _compact_credential_html(body)
            queue.append((to, subject, body, user, password, ""))
        if not queue:
            QMessageBox.information(
                self, "Sin datos válidos", "Completa usuario y contraseña."
            )
            return
        if not _confirm(
            self,
            "Confirmar preparación",
            f"Se abrirán {len(queue)} borrador(es), uno por usuario.",
        ):
            return
        self.credential_queue = queue
        self._next_credential()

    def _next_credential(self) -> None:
        if not self.credential_queue:
            return
        to, subject, body, user, _password, _unused = self.credential_queue.pop(0)
        try:
            redactar(to, subject, body, formato_html=True)
        except (FileNotFoundError, OSError) as error:
            QMessageBox.warning(self, "Error al abrir correo", f"{user}: {error}")
        if self.credential_queue:
            QTimer.singleShot(1000, self._next_credential)
