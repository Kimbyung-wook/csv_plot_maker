from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
)

from csv_plot_maker.models.project import ProjectState
from csv_plot_maker.models.source_matching import layout_slots, slot_columns


class PartialLoadDialog(QDialog):
    """For a CSV too large to load whole: pick which tabs of a layout file to
    draw (all checked at first) and, when those tabs draw from several CSVs,
    which one of them this file is. Only that CSV's columns in those tabs
    get read -- every row of them, nothing skipped."""

    def __init__(self, tabs: list[ProjectState], file_label: str, layout_name: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Load Only a Layout's Columns")
        self.setModal(True)
        self._tabs = tabs

        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                f"Draw these tabs of {layout_name} from {file_label}.\n"
                "Only the columns they use are loaded (every row of them)."
            )
        )
        self.tab_list = QListWidget()
        for tab in tabs:
            item = QListWidgetItem(tab.name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.tab_list.addItem(item)
        layout.addWidget(self.tab_list)

        slot_row = QHBoxLayout()
        self.slot_label = QLabel(f"{file_label} is:")
        self.slot_combo = QComboBox()
        self.slot_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.slot_combo.setMinimumContentsLength(24)
        slot_row.addWidget(self.slot_label)
        slot_row.addWidget(self.slot_combo, 1)
        layout.addLayout(slot_row)

        self.summary_label = QLabel("")
        layout.addWidget(self.summary_label)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.ok_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)

        self.tab_list.itemChanged.connect(self._on_tabs_changed)
        self.slot_combo.currentIndexChanged.connect(self._update_summary)
        self._on_tabs_changed()

    def selected_tabs(self) -> list[ProjectState]:
        return [
            tab
            for row, tab in enumerate(self._tabs)
            if self.tab_list.item(row).checkState() == Qt.CheckState.Checked
        ]

    def slot_id(self) -> str | None:
        """The saved CSV this file stands in for, or None if the chosen tabs
        draw nothing at all."""
        return self.slot_combo.currentData() if self.slot_combo.count() else None

    def columns(self) -> set[str]:
        return slot_columns(self.selected_tabs(), self.slot_id())

    def _on_tabs_changed(self, *_args) -> None:
        previous = self.slot_id()
        slots = layout_slots(self.selected_tabs())
        self.slot_combo.blockSignals(True)
        self.slot_combo.clear()
        for number, slot in enumerate(slots, 1):
            text = f"CSV {number}" + (f" (saved as '{slot.label}')" if slot.label else "")
            self.slot_combo.addItem(text, slot.id)
        index = self.slot_combo.findData(previous)
        self.slot_combo.setCurrentIndex(index if index >= 0 else 0)
        self.slot_combo.blockSignals(False)
        # With one saved CSV there's nothing to choose.
        self.slot_label.setVisible(len(slots) > 1)
        self.slot_combo.setVisible(len(slots) > 1)
        self._update_summary()

    def _update_summary(self, *_args) -> None:
        count = len(self.columns() - {"Sequential"})
        self.summary_label.setText(f"{count} column{'s' if count != 1 else ''} will be loaded.")
        self.ok_button.setEnabled(bool(self.selected_tabs()))
