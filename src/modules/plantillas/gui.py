"""Generación de comunicados gráficos a partir de plantillas de imagen."""

import base64
from pathlib import Path
import re
import tempfile
import unicodedata
from uuid import uuid4

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QKeySequence,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..segip.thunderbird import redactar


SYSTEMS = (
    "CÓDIGO TELEFÓNICO",
    "SEGIP",
    "SINTESIS",
    "BDP TE PRESTA",
    "RECUPERA",
    "CONECTA",
    "KOBO TOOLBOX",
    "CREDISEGURO",
    "TAIGA",
)
SYSTEM_IMAGES = {
    "CÓDIGO TELEFÓNICO": "01_codigo_telefonico.jpg",
    "SEGIP": "02_segip.jpg",
    "SINTESIS": "03_sintesis.jpg",
    "BDP TE PRESTA": "04_bdp_tepresta.jpg",
    "RECUPERA": "05_recupera.jpg",
    "CONECTA": "06_conecta.jpg",
    "KOBOTOOLBOX": "07_kobo.jpg",
    "CREDISEGURO": "08_crediseguro.jpg",
    "TAIGA": "09_taiga.jpg",
}
SYSTEM_FIELDS = {
    SYSTEMS[0]: ("nombre", "codigo"),
    **{system: ("nombre", "usuario", "contrasena") for system in SYSTEMS[1:]},
}
FIELD_LABELS = {
    "nombre": "NOMBRE",
    "codigo": "CÓDIGO",
    "usuario": "USUARIO",
    "contrasena": "CONTRASEÑA",
}

# Coordinates are proportional to each image: x, y, width, height.
# font size, foreground color and alignment follow each field.
TEXT_LAYOUTS = {
    "CÓDIGO TELEFÓNICO": {
        "nombre": (
            (0.075, 0.235, 0.40, 0.10),
            30,
            "#a5ff42",
            Qt.AlignmentFlag.AlignLeft,
        ),
        "codigo": (
            (0.485, 0.335, 0.26, 0.16),
            54,
            "#a5ff42",
            Qt.AlignmentFlag.AlignCenter,
        ),
    },
    "SEGIP": {
        "nombre": (
            (0.25, 0.2, 0.64, 0.075),
            30,
            "#ffffff",
            Qt.AlignmentFlag.AlignLeft,
        ),
        "usuario": (
            (0.25, 0.35, 0.64, 0.075),
            30,
            "#a5ff42",
            Qt.AlignmentFlag.AlignLeft,
        ),
        "contrasena": (
            (0.3, 0.50, 0.84, 0.1),
            36,
            "#a5ff42",
            Qt.AlignmentFlag.AlignLeft,
        ),
    },
    "SINTESIS": {
        "nombre": ((0.65, 0.26, 0.32, 0.07), 27, "#42b0ff", Qt.AlignmentFlag.AlignLeft),
        "usuario": (
            (0.63, 0.435, 0.34, 0.07),
            27,
            "#42b0ff",
            Qt.AlignmentFlag.AlignLeft,
        ),
        "contrasena": (
            (0.58, 0.60, 0.39, 0.07),
            30,
            "#42b0ff",
            Qt.AlignmentFlag.AlignLeft,
        ),
    },
    "BDP TE PRESTA": {
        "nombre": ((0.33, 0.30, 0.56, 0.07), 31, "#f7f2ff", Qt.AlignmentFlag.AlignLeft),
        "usuario": (
            (0.33, 0.45, 0.56, 0.07),
            31,
            "#f7f2ff",
            Qt.AlignmentFlag.AlignLeft,
        ),
        "contrasena": (
            (0.33, 0.65, 0.49, 0.07),
            31,
            "#f7f2ff",
            Qt.AlignmentFlag.AlignLeft,
        ),
    },
    "RECUPERA": {
        "nombre": (
            (0.27, 0.275, 0.69, 0.07),
            31,
            "#ebeee8",
            Qt.AlignmentFlag.AlignLeft,
        ),
        "usuario": (
            (0.23, 0.435, 0.72, 0.07),
            31,
            "#ebeee8",
            Qt.AlignmentFlag.AlignLeft,
        ),
        "contrasena": (
            (0.33, 0.565, 0.60, 0.07),
            30,
            "#ebeee8",
            Qt.AlignmentFlag.AlignLeft,
        ),
    },
    "CONECTA": {
        "nombre": (
            (0.46, 0.025, 0.51, 0.105),
            29,
            "#244d93",
            Qt.AlignmentFlag.AlignCenter,
        ),
        "usuario": (
            (0.46, 0.265, 0.51, 0.105),
            29,
            "#244d93",
            Qt.AlignmentFlag.AlignCenter,
        ),
        "contrasena": (
            (0.46, 0.495, 0.51, 0.105),
            29,
            "#244d93",
            Qt.AlignmentFlag.AlignCenter,
        ),
    },
    "KOBOTOOLBOX": {
        "nombre": (
            (0.405, 0.25, 0.42, 0.105),
            29,
            "#16476b",
            Qt.AlignmentFlag.AlignCenter,
        ),
        "usuario": (
            (0.41, 0.445, 0.41, 0.105),
            29,
            "#16476b",
            Qt.AlignmentFlag.AlignCenter,
        ),
        "contrasena": (
            (0.41, 0.67, 0.41, 0.105),
            29,
            "#16476b",
            Qt.AlignmentFlag.AlignCenter,
        ),
    },
    "CREDISEGURO": {
        "nombre": (
            (0.465, 0.20, 0.49, 0.14),
            30,
            "#21468c",
            Qt.AlignmentFlag.AlignCenter,
        ),
        "usuario": (
            (0.50, 0.465, 0.42, 0.15),
            30,
            "#21468c",
            Qt.AlignmentFlag.AlignCenter,
        ),
        "contrasena": (
            (0.76, 0.64, 0.22, 0.07),
            21,
            "#21468c",
            Qt.AlignmentFlag.AlignLeft,
        ),
    },
    "TAIGA": {
        "nombre": (
            (0.08, 0.22, 0.32, 0.09),
            28,
            "#3E2C55",
            Qt.AlignmentFlag.AlignCenter,
        ),
        "usuario": (
            (0.08, 0.40, 0.36, 0.09),
            28,
            "#3E2C55",
            Qt.AlignmentFlag.AlignCenter,
        ),
        "contrasena": (
            (0.08, 0.56, 0.55, 0.09),
            28,
            "#3E2C55",
            Qt.AlignmentFlag.AlignCenter,
        ),
    },
}


def _normalize_system_name(value: str) -> str:
    plain = unicodedata.normalize("NFKD", value)
    plain = "".join(
        character for character in plain if not unicodedata.combining(character)
    )
    return re.sub(r"[^a-z0-9]", "", plain.casefold())


def _config_for_system(mapping: dict, system: str):
    normalized = _normalize_system_name(system)
    for key, value in mapping.items():
        if _normalize_system_name(key) == normalized:
            return value
    raise KeyError(f"No hay configuración para la plantilla: {system}")


class PasteTable(QTableWidget):
    """Tabla editable que admite pegado de celdas desde hojas de cálculo."""

    def keyPressEvent(self, event) -> None:  # noqa: N802 - nombre de Qt
        if event.matches(QKeySequence.StandardKey.Paste):
            self._paste_clipboard_rows()
            return
        super().keyPressEvent(event)

    def _paste_clipboard_rows(self) -> None:
        rows = []
        for raw in QApplication.clipboard().text().splitlines():
            line = raw.strip()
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
            if len(values) >= 2 and values[0].casefold() in {"nombre", "nombres"}:
                continue
            rows.append(values[: self.columnCount()])
        if not rows:
            return

        start_row = max(0, self.currentRow())
        start_column = max(0, self.currentColumn())
        if start_column and max(map(len, rows)) + start_column > self.columnCount():
            start_column = 0
        while self.rowCount() < start_row + len(rows):
            self.insertRow(self.rowCount())
        for row_offset, values in enumerate(rows):
            for column_offset, value in enumerate(values):
                column = start_column + column_offset
                if column >= self.columnCount():
                    break
                self.setItem(start_row + row_offset, column, QTableWidgetItem(value))
        self.setCurrentCell(start_row, start_column)
        item = self.item(start_row, start_column)
        if item:
            self.scrollToItem(item)


class PlantillasWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._mail_queue: list[tuple[str, str, Path]] = []
        self._mail_total = 0
        self._mail_errors = 0
        self._generated_dir = (
            Path(tempfile.gettempdir()) / "GestorFormularios" / "comunicados"
        )
        self._generated_dir.mkdir(parents=True, exist_ok=True)
        self._image_path: Path | None = None
        self._active_system: str | None = None
        self._records_by_system: dict[str, list[list[str]]] = {}

        self.setStyleSheet("""
            QWidget#templatesPage { background:#f4f6fa; color:#172033; font-family:"Segoe UI", Arial; }
            QFrame#panel { background:white; border:1px solid #dce3ec; border-radius:9px; }
            QTableWidget, QComboBox { background:white; border:1px solid #dce3ec; border-radius:5px; padding:4px; }
            QPushButton { background:#1f4e79; color:white; border:0; border-radius:7px; padding:8px 12px; font-weight:600; }
            QPushButton#secondary { background:#e3ebf5; color:#26364d; }
            QHeaderView::section { background:#dce8f6; padding:7px; border:1px solid #d0dceb; color:#405674; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        heading = QLabel("Plantillas")
        heading.setStyleSheet("font-size:22pt; font-weight:700; color:#15243a;")
        root.addWidget(heading)
        root.addWidget(
            QLabel(
                "Selecciona un sistema, completa sus datos y prepara el borrador en Thunderbird."
            )
        )

        system_row = QHBoxLayout()
        system_row.addWidget(QLabel("Sistema"))
        self.system_combo = QComboBox()
        self.system_combo.addItems(SYSTEMS)
        system_row.addWidget(self.system_combo, 1)
        root.addLayout(system_row)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        self.data_panel = QFrame()
        self.data_panel.setObjectName("panel")
        data_layout = QVBoxLayout(self.data_panel)
        data_layout.setContentsMargins(14, 14, 14, 14)
        data_layout.addWidget(
            QLabel("Pega filas desde Excel o ingresa los datos directamente.")
        )
        self.table_slot = QVBoxLayout()
        data_layout.addLayout(self.table_slot, 1)
        self.table: PasteTable | None = None
        row_controls = QHBoxLayout()
        add_row = QPushButton("Agregar fila")
        add_row.clicked.connect(self._add_row)
        remove_row = QPushButton("Quitar seleccionada")
        remove_row.setObjectName("secondary")
        remove_row.clicked.connect(self._remove_rows)
        clear = QPushButton("Limpiar tabla")
        clear.setObjectName("secondary")
        clear.clicked.connect(self._clear_table)
        row_controls.addWidget(add_row)
        row_controls.addWidget(remove_row)
        row_controls.addWidget(clear)
        row_controls.addStretch(1)
        data_layout.addLayout(row_controls)
        split.addWidget(self.data_panel)

        preview_panel = QFrame()
        preview_panel.setObjectName("panel")
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(14, 14, 14, 14)
        preview_layout.addWidget(QLabel("Vista previa"))
        self.preview = QLabel("Selecciona o completa una fila para ver la imagen.")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(300, 300)
        self.preview.setStyleSheet(
            "background:#eef1f5; border:1px dashed #c7d0dc; border-radius:8px; color:#68758a;"
        )
        preview_layout.addWidget(self.preview, 1)
        split.addWidget(preview_panel)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setSizes([720, 470])
        root.addWidget(split, 1)

        footer = QHBoxLayout()
        self.status = QLabel()
        footer.addWidget(self.status, 1)
        self.compose_button = QPushButton("Redactar correos en Thunderbird")
        self.compose_button.clicked.connect(self._confirm_compose)
        footer.addWidget(self.compose_button)
        root.addLayout(footer)

        self._system_changed(self.system_combo.currentText())
        self.system_combo.currentTextChanged.connect(self._system_changed)

    def _find_template_image(self, system: str) -> Path | None:
        relative = Path("comunicados") / _config_for_system(SYSTEM_IMAGES, system)
        candidates = (
            Path(__file__).resolve().parents[3] / relative,
            Path(__file__).resolve().parent / relative,
            Path(__import__("sys").argv[0]).resolve().parent / relative,
            Path.cwd() / relative,
        )
        return next((path for path in candidates if path.is_file()), None)

    def _system_changed(self, system: str) -> None:
        if system != self._active_system:
            if self._active_system and self.table:
                self._records_by_system[self._active_system] = self._table_records()
            self._active_system = system
            self._image_path = self._find_template_image(system)
            self._build_table(system, self._records_by_system.get(system, []))

        supported = self._image_path is not None
        if self.table:
            self.table.setEnabled(supported)
        self.compose_button.setEnabled(supported)
        if not supported:
            image_name = _config_for_system(SYSTEM_IMAGES, system)
            self.status.setText(f"No se encontró la imagen de {image_name}.")
            self.preview.setPixmap(QPixmap())
            self.preview.setText("No se encontró la imagen de plantilla.")
        else:
            self.status.setText(
                "La imagen y el borrador se generarán por cada fila completa."
            )
            self._refresh_preview()

    def _build_table(self, system: str, rows: list[list[str]]) -> None:
        if self.table is not None:
            self.table_slot.removeWidget(self.table)
            self.table.deleteLater()
        fields = SYSTEM_FIELDS[system]
        table = PasteTable(max(1, len(rows)), len(fields))
        table.setHorizontalHeaderLabels(tuple(FIELD_LABELS[field] for field in fields))
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.verticalHeader().setVisible(False)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked
            | QTableWidget.EditTrigger.EditKeyPressed
            | QTableWidget.EditTrigger.AnyKeyPressed
        )
        table.itemSelectionChanged.connect(self._refresh_preview)
        table.itemChanged.connect(self._refresh_preview)
        table.blockSignals(True)
        for row_index, values in enumerate(rows):
            for column, value in enumerate(values[: len(fields)]):
                table.setItem(row_index, column, QTableWidgetItem(value))
        table.blockSignals(False)
        if not rows:
            table.setItem(0, 0, QTableWidgetItem())
        self.table = table
        self.table_slot.addWidget(table)
        self.table.setCurrentCell(0, 0)

    def _table_records(self) -> list[list[str]]:
        if not self.table:
            return []
        records = []
        for row in range(self.table.rowCount()):
            values = [
                self.table.item(row, column).text().strip()
                if self.table.item(row, column)
                else ""
                for column in range(self.table.columnCount())
            ]
            if any(values):
                records.append(values)
        return records

    def _add_row(self) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem())
        self.table.setCurrentCell(row, 0)
        self.table.editItem(self.table.item(row, 0))

    def _remove_rows(self) -> None:
        rows = {index.row() for index in self.table.selectionModel().selectedRows()}
        if not rows and self.table.currentRow() >= 0:
            rows.add(self.table.currentRow())
        for row in sorted(rows, reverse=True):
            self.table.removeRow(row)
        if not self.table.rowCount():
            self.table.insertRow(0)
        self.table.setCurrentCell(
            min(min(rows, default=0), self.table.rowCount() - 1), 0
        )
        self._refresh_preview()

    def _clear_table(self) -> None:
        self.table.clearContents()
        self.table.setRowCount(1)
        self.table.setItem(0, 0, QTableWidgetItem())
        self.table.clearSelection()
        self.table.setCurrentCell(0, 0)
        self.table.setFocus()
        self.table.scrollToItem(
            self.table.item(0, 0), QTableWidget.ScrollHint.PositionAtTop
        )
        self._refresh_preview()

    def _row_values(self, row: int) -> dict[str, str]:
        if not self.table or not self._active_system:
            return {}
        values = {}
        for column, field in enumerate(SYSTEM_FIELDS[self._active_system]):
            item = self.table.item(row, column)
            values[field] = item.text().strip() if item else ""
        return values

    def _render_template(self, system: str, values: dict[str, str]) -> QImage:
        image_path = self._find_template_image(system)
        if image_path is None:
            return QImage()
        image = QImage(str(image_path)).convertToFormat(QImage.Format.Format_ARGB32)
        if image.isNull():
            return image
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        layout = _config_for_system(TEXT_LAYOUTS, system)
        for field, (box, size, color, alignment) in layout.items():
            text = values.get(field, "")
            if text:
                self._draw_fit(painter, text, box, size, QColor(color), alignment)
        painter.end()
        return image

    @staticmethod
    def _draw_fit(
        painter: QPainter,
        text: str,
        box: tuple[float, float, float, float],
        base_size: int,
        color: QColor,
        alignment,
    ) -> None:
        from PySide6.QtCore import QRect

        x, y, w, h = box
        rect = QRect(
            round(x * painter.device().width()),
            round(y * painter.device().height()),
            round(w * painter.device().width()),
            round(h * painter.device().height()),
        )
        font = QFont("Arial", base_size, QFont.Weight.Bold)
        font.setPixelSize(base_size)
        while (
            font.pixelSize() > 13
            and QFontMetrics(font).horizontalAdvance(text) > rect.width()
        ):
            font.setPixelSize(font.pixelSize() - 1)
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(rect, alignment | Qt.AlignmentFlag.AlignVCenter, text)

    def _refresh_preview(self, *_args) -> None:
        system = self._active_system
        if not system or self._image_path is None or not self.table:
            return
        row = self.table.currentRow()
        if row < 0:
            row = 0
        values = self._row_values(row) if row < self.table.rowCount() else {}
        image = self._render_template(system, values)
        if image.isNull():
            self.preview.setPixmap(QPixmap())
            self.preview.setText("No se pudo cargar la imagen.")
            return
        self.preview.setText("")
        self.preview.setPixmap(
            QPixmap.fromImage(image).scaled(
                self.preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _prepare_row(self, system: str, values: dict[str, str]) -> Path:
        image = self._render_template(system, values)
        if image.isNull():
            raise OSError("No se pudo generar la imagen del comunicado.")
        token = uuid4().hex
        name = values.get("nombre", "registro")
        safe_name = (
            re.sub(r"[^\w-]+", "_", name, flags=re.UNICODE).strip("_")[:40]
            or "registro"
        )
        system_file = re.sub(r"[^\w-]+", "_", system, flags=re.UNICODE).strip("_")
        image_path = self._generated_dir / f"{system_file}_{safe_name}_{token}.jpg"
        if not image.save(str(image_path), "JPEG", 94):
            raise OSError(f"No se pudo guardar la imagen: {image_path}")
        image_data = base64.b64encode(image_path.read_bytes()).decode("ascii")
        html_path = self._generated_dir / f"cuerpo_{token}.html"
        html_path.write_text(
            '<!doctype html><html><body style="margin:0;padding:0;">'
            f'<img src="data:image/jpeg;base64,{image_data}" alt="{system}" '
            'style="display:block;max-width:100%;height:auto;">'
            "</body></html>",
            encoding="utf-8",
        )
        return html_path

    def _confirm_compose(self) -> None:
        if not self.table or not self._active_system:
            return
        # Redactar correos procesa todos los registros completos de la tabla,
        # independientemente de la fila que esté seleccionada.
        row_numbers = range(self.table.rowCount())
        records = []
        fields = SYSTEM_FIELDS[self._active_system]
        for row in row_numbers:
            values = self._row_values(row)
            if values and all(values.get(field) for field in fields):
                records.append(values)
        if not records:
            QMessageBox.information(
                self,
                "Sin datos",
                "Completa todos los campos en al menos una fila de la tabla.",
            )
            return
        if (
            QMessageBox.question(
                self,
                "Preparar borradores",
                f"Se abrirán {len(records)} borrador(es) de {self._active_system}. La imagen irá en el cuerpo y el destinatario quedará vacío.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        try:
            self._mail_queue = [
                (
                    self._active_system,
                    values.get("nombre", "registro"),
                    self._prepare_row(self._active_system, values),
                )
                for values in records
            ]
        except OSError as error:
            QMessageBox.critical(self, "No se pudo generar", str(error))
            return
        self._mail_total = len(self._mail_queue)
        self._mail_errors = 0
        self.compose_button.setEnabled(False)
        self._open_next_draft()

    def _open_next_draft(self) -> None:
        if not self._mail_queue:
            self.status.setText(
                f"Proceso finalizado: {self._mail_total - self._mail_errors} borrador(es) abierto(s), "
                f"{self._mail_errors} error(es)."
            )
            self.compose_button.setEnabled(self._image_path is not None)
            return
        system, name, html_path = self._mail_queue.pop(0)
        try:
            redactar(
                "",
                system,
                "",
                formato_html=True,
                archivo_cuerpo=html_path,
            )
        except (FileNotFoundError, OSError) as error:
            self._mail_errors += 1
            self.status.setText(f"Error al preparar {name}: {error}")
        else:
            self.status.setText(f"Borrador preparado para {name}.")
        if self._mail_queue:
            QTimer.singleShot(2000, self._open_next_draft)
        else:
            self._open_next_draft()

    def resizeEvent(self, event) -> None:  # noqa: N802 - evento Qt
        super().resizeEvent(event)
        self._refresh_preview()
