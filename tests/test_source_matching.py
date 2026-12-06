"""Matching a loaded layout's saved CSVs ("slots") onto the open CSVs:
direct for one to one, otherwise in open order or as the user picks, with a
warning when fewer CSVs are open than the layout draws from."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
from PySide6.QtWidgets import QDialog, QMessageBox

from csv_plot_maker.data.column_store import ColumnStore
from csv_plot_maker.models.data_source import UNASSIGNED_SOURCE_ID, DataSource, SourceRef
from csv_plot_maker.models.project import ProjectState
from csv_plot_maker.models.serialization import LayoutFile, save_project, save_workspace
from csv_plot_maker.models.series import Series
from csv_plot_maker.models.source_matching import SourceSlot, duplicate_slots, layout_slots, order_mapping
from csv_plot_maker.ui.main_window import MainWindow
from csv_plot_maker.ui.source_match_dialog import NOT_USED_TEXT, SourceMatchDialog


def _store() -> ColumnStore:
    store = ColumnStore(row_count=3)
    for name, values in (("Sequential", [1.0, 2.0, 3.0]), ("a", [1.0, 5.0, 2.0]), ("b", [7.0, 8.0, 9.0])):
        store.columns[name] = np.array(values)
        store.numeric[name] = True
    return store


def _source(tmp_path: Path, source_id: str) -> DataSource:
    return DataSource(
        id=source_id, path=str(tmp_path / f"{source_id}.csv"), label=source_id, color="#dbeafe", store=_store()
    )


def _window(qtbot, tmp_path: Path, *source_ids: str) -> MainWindow:
    win = MainWindow()
    qtbot.addWidget(win)
    for source_id in source_ids:
        win._on_csv_loaded(_source(tmp_path, source_id))
    return win


def _project(name: str, slots: dict[str, str]) -> ProjectState:
    """A tab drawing column "a" from each saved CSV in `slots` (id -> nickname)."""
    project = ProjectState(grid_rows=1, grid_cols=1, name=name)
    project.build_default_grid()
    project.data_sources = [SourceRef(id=i, label=label, color="#111111") for i, label in slots.items()]
    for source_id in slots:
        project.subplots[0].add_series(Series(y_column="a", source_id=source_id, x_column="Sequential"))
    return project


def _drawn_sources(win: MainWindow) -> list[str]:
    return [s.source_id for s in win.project.subplots[0].series]


def _save_tab(tmp_path: Path, slots: dict[str, str]) -> str:
    path = tmp_path / "tab.json"
    save_project(_project("", slots), str(path))
    return str(path)


def _choose(*choices):
    """A SourceMatchDialog.exec stand-in: pick "Choose for each CSV", set
    each slot's combo to the given open CSV id (None = not used), then OK."""

    def run(dialog: SourceMatchDialog) -> int:
        dialog.custom_radio.setChecked(True)
        for combo, choice in zip(dialog.combos, choices):
            combo.setCurrentIndex(combo.findData(choice) if choice is not None else combo.count() - 1)
        assert dialog.ok_button.isEnabled()
        dialog.accept()
        return QDialog.DialogCode.Accepted

    return run


def _accept_in_order(dialog: SourceMatchDialog) -> int:
    assert dialog.order_radio.isChecked()
    return QDialog.DialogCode.Accepted


def _fail_if_asked(*_args, **_kwargs):
    raise AssertionError("no dialog expected")


# -- model -----------------------------------------------------------------


def test_layout_slots_are_the_used_saved_csvs_once_each_in_saved_order():
    first = _project("A", {"x": "flight_x", "y": "flight_y"})
    first.data_sources.append(SourceRef(id="unused", label="unused", color="#000000"))
    second = _project("B", {"y": "flight_y", "z": "flight_z"})

    assert layout_slots([first, second]) == [
        SourceSlot("x", "flight_x"),
        SourceSlot("y", "flight_y"),
        SourceSlot("z", "flight_z"),
    ]


def test_an_old_single_csv_tab_counts_as_one_unnamed_slot_and_an_empty_tab_as_none():
    old = ProjectState(grid_rows=1, grid_cols=1)
    old.build_default_grid()
    old.subplots[0].add_series(Series(y_column="a"))
    empty = ProjectState(grid_rows=1, grid_cols=1)
    empty.build_default_grid()

    assert layout_slots([old]) == [SourceSlot(UNASSIGNED_SOURCE_ID, "")]
    assert layout_slots([empty]) == []


def test_order_mapping_and_duplicates():
    slots = [SourceSlot("x", ""), SourceSlot("y", ""), SourceSlot("z", "")]
    assert order_mapping(slots, ["o1", "o2"]) == {"x": "o1", "y": "o2", "z": None}
    assert duplicate_slots({"x": "o1", "y": "o1", "z": "o2"}) == {"x", "y"}
    assert duplicate_slots({"x": None, "y": None, "z": "o2"}) == set()


def test_reconcile_with_a_mapping_moves_and_drops_series():
    project = _project("A", {"x": "", "y": ""})
    project.subplots[0].add_series(Series(y_column="b", source_id="live", x_column="Sequential"))

    dropped = project.reconcile_data_sources({}, {"x": "o2", "y": None})

    assert dropped == 1
    # "live" isn't in the mapping (an already-open file): kept as is.
    assert [s.source_id for s in project.subplots[0].series] == ["o2", "live"]


# -- dialog ----------------------------------------------------------------


def test_dialog_starts_in_open_order_with_the_choices_locked(qtbot, tmp_path):
    slots = [SourceSlot("x", "flight_x"), SourceSlot("y", "flight_y"), SourceSlot("z", "")]
    dialog = SourceMatchDialog(slots, [_source(tmp_path, "o1"), _source(tmp_path, "o2")], "Load Layout")
    qtbot.addWidget(dialog)

    assert dialog.order_radio.isChecked()
    assert not any(combo.isEnabled() for combo in dialog.combos)
    assert dialog.mapping() == {"x": "o1", "y": "o2", "z": None}
    assert dialog.combos[2].currentText() == NOT_USED_TEXT
    assert "flight_x" in dialog.slot_labels[0].text()


def test_dialog_blocks_ok_while_one_csv_fills_two_slots(qtbot, tmp_path):
    slots = [SourceSlot("x", ""), SourceSlot("y", "")]
    dialog = SourceMatchDialog(slots, [_source(tmp_path, "o1"), _source(tmp_path, "o2")], "Load Layout")
    qtbot.addWidget(dialog)
    dialog.custom_radio.setChecked(True)
    assert all(combo.isEnabled() for combo in dialog.combos)

    dialog.combos[1].setCurrentIndex(dialog.combos[1].findData("o1"))
    assert not dialog.ok_button.isEnabled()
    assert dialog.error_label.text()
    assert all("color" in label.styleSheet() for label in dialog.slot_labels)

    dialog.combos[1].setCurrentIndex(dialog.combos[1].count() - 1)  # (not used)
    assert dialog.ok_button.isEnabled()
    assert dialog.error_label.text() == ""
    assert all(label.styleSheet() == "" for label in dialog.slot_labels)
    assert dialog.mapping() == {"x": "o1", "y": None}


def test_going_back_to_open_order_resets_the_choices(qtbot, tmp_path):
    dialog = SourceMatchDialog(
        [SourceSlot("x", ""), SourceSlot("y", "")], [_source(tmp_path, "o1"), _source(tmp_path, "o2")], "t"
    )
    qtbot.addWidget(dialog)
    dialog.custom_radio.setChecked(True)
    dialog.combos[0].setCurrentIndex(dialog.combos[0].findData("o2"))
    dialog.order_radio.setChecked(True)
    assert dialog.mapping() == {"x": "o1", "y": "o2"}


# -- loading a tab or layout -------------------------------------------------


def test_one_saved_csv_onto_one_open_csv_loads_without_asking(qtbot, tmp_path):
    win = _window(qtbot, tmp_path, "o1")
    path = _save_tab(tmp_path, {"x": "flight_x"})

    with patch.object(SourceMatchDialog, "exec", _fail_if_asked), patch.object(QMessageBox, "warning", _fail_if_asked):
        win.layout_io.load_tab_from_path(path, new_tab=False)

    assert _drawn_sources(win) == ["o1"]


def test_one_saved_csv_with_several_open_lets_the_user_pick_which(qtbot, tmp_path):
    win = _window(qtbot, tmp_path, "o1", "o2")
    path = _save_tab(tmp_path, {"x": "flight_x"})

    with patch.object(SourceMatchDialog, "exec", _choose("o2")):
        win.layout_io.load_tab_from_path(path, new_tab=False)

    assert _drawn_sources(win) == ["o2"]


def test_more_saved_csvs_than_open_warns_then_lets_the_user_pick(qtbot, tmp_path):
    win = _window(qtbot, tmp_path, "o1")
    path = _save_tab(tmp_path, {"x": "flight_x", "y": "flight_y"})
    warned = []

    def warn(*args, **_kwargs):
        warned.append(args[2])
        return QMessageBox.StandardButton.Yes

    with patch.object(QMessageBox, "warning", warn), patch.object(SourceMatchDialog, "exec", _choose(None, "o1")):
        win.layout_io.load_tab_from_path(path, new_tab=False)

    assert "2 CSV" in warned[0] and "only 1" in warned[0]
    assert _drawn_sources(win) == ["o1"]


def test_cancelling_the_shortage_warning_or_the_dialog_loads_nothing(qtbot, tmp_path):
    win = _window(qtbot, tmp_path, "o1")
    path = _save_tab(tmp_path, {"x": "", "y": ""})

    with (
        patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Cancel),
        patch.object(SourceMatchDialog, "exec", _fail_if_asked),
    ):
        win.layout_io.load_tab_from_path(path, new_tab=True)
    assert win.layout_tabs.count() == 1

    with (
        patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Yes),
        patch.object(SourceMatchDialog, "exec", return_value=QDialog.DialogCode.Rejected),
    ):
        win.layout_io.load_tab_from_path(path, new_tab=True)
    assert win.layout_tabs.count() == 1


def test_two_saved_onto_two_open_in_order_or_swapped(qtbot, tmp_path):
    win = _window(qtbot, tmp_path, "o1", "o2")
    path = _save_tab(tmp_path, {"x": "", "y": ""})

    with patch.object(SourceMatchDialog, "exec", _accept_in_order):
        win.layout_io.load_tab_from_path(path, new_tab=False)
    assert _drawn_sources(win) == ["o1", "o2"]

    with patch.object(SourceMatchDialog, "exec", _choose("o2", "o1")):
        win.layout_io.load_tab_from_path(path, new_tab=False)
    assert _drawn_sources(win) == ["o2", "o1"]


def test_a_layout_file_asks_once_for_all_its_tabs(qtbot, tmp_path):
    win = _window(qtbot, tmp_path, "o1", "o2")
    path = tmp_path / "layout.json"
    tabs = [_project("A", {"x": ""}), _project("B", {"x": "", "y": ""})]
    save_workspace(LayoutFile(tabs=tabs, multi_tab=True), str(path))
    asked = []

    def choose(dialog):
        asked.append(len(dialog.combos))
        return _choose("o2", "o1")(dialog)

    with patch.object(SourceMatchDialog, "exec", choose):
        win.layout_io.load_layout_from_path(str(path), mode="replace")

    assert asked == [2]
    sources = [[s.source_id for s in win._projects[g].subplots[0].series] for g in win._grids()]
    assert sources == [["o2"], ["o2", "o1"]]
    assert win.layout_tabs.tab_names() == ["A", "B"]


def test_the_first_csvs_own_saved_layout_still_loads_in_order(qtbot, tmp_path):
    source = _source(tmp_path, "o1")
    layout = tmp_path / "o1.json"
    save_workspace(LayoutFile(tabs=[_project("A", {"x": "", "y": ""})], multi_tab=True), str(layout))
    win = MainWindow()
    qtbot.addWidget(win)

    with patch.object(SourceMatchDialog, "exec", _fail_if_asked), patch.object(QMessageBox, "warning", _fail_if_asked):
        win._on_csv_loaded(source)

    assert _drawn_sources(win) == ["o1"]
