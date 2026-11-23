from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QRadioButton,
    QVBoxLayout,
)

from csv_plot_maker.models.data_source import DataSource
from csv_plot_maker.models.source_matching import SourceSlot, duplicate_slots, order_mapping

NOT_USED_TEXT = "(not used)"
DUPLICATE_COLOR = "#dc2626"


class SourceMatchDialog(QDialog):
    """Pick which open CSV each of a layout's saved CSVs ("slots") is drawn
    from: in open order, or one by one. One open CSV can fill only one
    slot -- slots sharing one are shown in red and OK stays disabled until
    that's fixed. A slot left "(not used)" loses its series."""

    def __init__(self, slots: list[SourceSlot], open_sources: list[DataSource], title: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self._slots = slots
        self._open_ids = [source.id for source in open_sources]

        layout = QVBoxLayout(self)
        count = len(slots)
        layout.addWidget(
            QLabel(
                f"This layout draws from {count} CSV file{'s' if count != 1 else ''}. "
                f"{len(open_sources)} {'are' if len(open_sources) != 1 else 'is'} open now.\n"
                "Choose which open CSV to draw each one from."
            )
        )

        self.order_radio = QRadioButton("Match in open order")
        self.custom_radio = QRadioButton("Choose for each CSV")
        group = QButtonGroup(self)
        group.addButton(self.order_radio)
        group.addButton(self.custom_radio)
        layout.addWidget(self.order_radio)
        layout.addWidget(self.custom_radio)

        grid = QGridLayout()
        self.slot_labels: list[QLabel] = []
        self.combos: list[QComboBox] = []
        for row, slot in enumerate(slots):
            text = f"CSV {row + 1}"
            if slot.label:
                text += f" (saved as '{slot.label}')"
            label = QLabel(text)
            combo = QComboBox()
            # Don't let a long file name widen the dialog without bound.
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(24)
            for source in open_sources:
                combo.addItem(source.label, source.id)
                combo.setItemData(combo.count() - 1, source.path, Qt.ItemDataRole.ToolTipRole)
            combo.addItem(NOT_USED_TEXT, None)
            grid.addWidget(label, row, 0)
            grid.addWidget(combo, row, 1)
            self.slot_labels.append(label)
            self.combos.append(combo)
        layout.addLayout(grid)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet(f"color: {DUPLICATE_COLOR};")
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.ok_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)

        for combo in self.combos:
            combo.currentIndexChanged.connect(self._validate)
        self.order_radio.toggled.connect(self._on_mode_changed)
        self.order_radio.setChecked(True)
        self._on_mode_changed()

    def _on_mode_changed(self, *_args) -> None:
        in_order = self.order_radio.isChecked()
        if in_order:
            for combo, target in zip(self.combos, order_mapping(self._slots, self._open_ids).values()):
                combo.setCurrentIndex(combo.findData(target) if target is not None else combo.count() - 1)
        for combo in self.combos:
            combo.setEnabled(not in_order)
        self._validate()

    def mapping(self) -> dict[str, str | None]:
        """Slot id -> chosen open CSV id, or None for "(not used)"."""
        return {slot.id: combo.currentData() for slot, combo in zip(self._slots, self.combos)}

    def _validate(self, *_args) -> None:
        clashing = duplicate_slots(self.mapping())
        for slot, label in zip(self._slots, self.slot_labels):
            label.setStyleSheet(f"color: {DUPLICATE_COLOR}; font-weight: bold;" if slot.id in clashing else "")
        self.error_label.setText(
            "The same open CSV is chosen for more than one CSV (shown in red). "
            "Choose a different CSV, or (not used)."
            if clashing
            else ""
        )
        self.ok_button.setEnabled(not clashing)
