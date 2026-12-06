"""A CSV too large to load whole: load only the columns chosen layout tabs
draw from it (every row of them), then draw those tabs."""

from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFileDialog

from csv_plot_maker.data.loader import load_csv, original_column_names
from csv_plot_maker.models.data_source import DataSource, SourceRef
from csv_plot_maker.models.project import ProjectState
from csv_plot_maker.models.serialization import LayoutFile, save_workspace
from csv_plot_maker.models.series import Series
from csv_plot_maker.models.source_matching import slot_columns
from csv_plot_maker.ui.csv_panel import CsvPanel
from csv_plot_maker.ui.layout_io import LayoutIO
from csv_plot_maker.ui.main_window import MainWindow
from csv_plot_maker.ui.partial_load_dialog import PartialLoadDialog
from csv_plot_maker.ui.source_match_dialog import SourceMatchDialog

FIXTURE = Path(__file__).parent / "fixtures" / "small.csv"  # t, a, b, label; 5 rows


def _tab(name: str, draws: dict[str, list[tuple[str, str]]]) -> ProjectState:
    """A tab drawing (y, x) columns from each saved CSV id in `draws`."""
    tab = ProjectState(grid_rows=1, grid_cols=1, name=name)
    tab.build_default_grid()
    tab.data_sources = [SourceRef(id=slot, label=f"saved_{slot}", color="#111111") for slot in draws]
    for slot, columns in draws.items():
        for y, x in columns:
            tab.subplots[0].add_series(Series(y_column=y, x_column=x, source_id=slot))
    return tab


def _save_layout(tmp_path: Path, *tabs: ProjectState) -> str:
    path = tmp_path / "view.json"
    save_workspace(LayoutFile(tabs=list(tabs), multi_tab=True), str(path))
    return str(path)


# -- loader ----------------------------------------------------------------


def test_load_csv_with_columns_reads_only_those_and_every_row():
    full = load_csv(str(FIXTURE))
    store = load_csv(str(FIXTURE), None, ["a"])
    assert set(store.columns) == {"Sequential", "a"}
    assert store.row_count == full.row_count
    assert list(store.get("a")) == list(full.get("a"))


def test_columns_are_matched_by_their_trimmed_names():
    assert original_column_names(str(FIXTURE), {"el", "t", "missing"}, ["lab"]) == ["t", "label"]
    store = load_csv(str(FIXTURE), ["lab"], ["label"])
    assert "el" in store.dtypes and "label" not in store.dtypes


def test_slot_columns_are_the_y_and_x_columns_of_that_saved_csv():
    tabs = [_tab("A", {"x": [("a", "t")], "y": [("b", "Sequential")]}), _tab("B", {"x": [("b", "Sequential")]})]
    assert slot_columns(tabs, "x") == {"Sequential", "a", "t", "b"}
    assert slot_columns(tabs, "y") == {"Sequential", "b"}
    assert slot_columns(tabs, None) == {"Sequential"}


# -- dialog ----------------------------------------------------------------


def test_dialog_checks_every_tab_and_hides_the_slot_choice_for_one_csv(qtbot):
    tabs = [_tab("A", {"x": [("a", "t")]}), _tab("B", {"x": [("b", "t")]})]
    dialog = PartialLoadDialog(tabs, "big", "view.json")
    qtbot.addWidget(dialog)

    assert dialog.selected_tabs() == tabs
    assert dialog.slot_combo.isHidden()
    assert dialog.columns() == {"Sequential", "a", "b", "t"}
    assert "3 columns" in dialog.summary_label.text()

    dialog.tab_list.item(1).setCheckState(Qt.CheckState.Unchecked)
    assert dialog.columns() == {"Sequential", "a", "t"}
    dialog.tab_list.item(0).setCheckState(Qt.CheckState.Unchecked)
    assert not dialog.ok_button.isEnabled()


def test_dialog_asks_which_saved_csv_this_file_is(qtbot):
    dialog = PartialLoadDialog([_tab("A", {"x": [("a", "t")], "y": [("b", "t")]})], "big", "view.json")
    qtbot.addWidget(dialog)

    assert not dialog.slot_combo.isHidden()
    assert "saved_x" in dialog.slot_combo.itemText(0)
    assert dialog.columns() == {"Sequential", "a", "t"}
    dialog.slot_combo.setCurrentIndex(1)
    assert dialog.slot_id() == "y"
    assert dialog.columns() == {"Sequential", "b", "t"}


# -- CSV panel -------------------------------------------------------------


def test_panel_loads_only_the_planned_columns_and_marks_the_file_partial(qtbot):
    panel = CsvPanel()
    qtbot.addWidget(panel)
    panel.partial_load_planner = lambda source, path: {"Sequential", "a"}

    with patch.object(CsvPanel, "_confirm_memory_headroom", return_value="partial"):
        with qtbot.waitSignal(panel.csv_loaded, timeout=5000) as blocker:
            panel.load_path(str(FIXTURE))

    source = blocker.args[0]
    assert set(source.store.columns) == {"Sequential", "a"}
    names = [panel.column_list.item(i).text() for i in range(panel.column_list.count())]
    assert names[1:] == ["Sequential", "a"]
    assert "(partial)" in names[0] and "(partial)" in panel.path_label.text()


def test_cancelling_the_warning_or_the_plan_leaves_no_file_open(qtbot):
    panel = CsvPanel()
    qtbot.addWidget(panel)
    panel.partial_load_planner = lambda source, path: None
    closed = []
    panel.csv_closed.connect(closed.append)

    for choice in ("", "partial"):
        with patch.object(CsvPanel, "_confirm_memory_headroom", return_value=choice):
            panel.load_path(str(FIXTURE))
        assert panel._sources == {}
        assert panel.column_list.count() == 0
    assert len(closed) == 2


# -- main window -------------------------------------------------------------


def _open_partially(qtbot, win: MainWindow, layout_path: str, choose=None) -> None:
    def run(dialog):
        if choose:
            choose(dialog)
        dialog.accept()
        return QDialog.DialogCode.Accepted

    with (
        patch.object(CsvPanel, "_confirm_memory_headroom", return_value="partial"),
        patch.object(QFileDialog, "getOpenFileName", return_value=(layout_path, "")),
        patch.object(PartialLoadDialog, "exec", run),
        qtbot.waitSignal(win.csv_panel.csv_loaded, timeout=5000),
    ):
        win.csv_panel.load_path(str(FIXTURE))


def test_first_file_draws_the_chosen_tabs_from_only_their_columns(qtbot, tmp_path):
    win = MainWindow()
    qtbot.addWidget(win)
    layout = _save_layout(
        tmp_path, _tab("Speed", {"x": [("a", "t")]}), _tab("Skip", {"x": [("b", "t")]}), _tab("Temp", {})
    )

    _open_partially(qtbot, win, layout, lambda d: d.tab_list.item(1).setCheckState(Qt.CheckState.Unchecked))

    source = next(iter(win.data_sources.values()))
    assert set(source.store.columns) == {"Sequential", "a", "t"}
    assert win.layout_tabs.tab_names() == ["Speed", "Temp"]
    series = win._projects[win._grids()[0]].subplots[0].series
    assert [(s.y_column, s.source_id) for s in series] == [("a", source.id)]
    assert win.layout_tabs.currentIndex() == 0
    assert series[0].id in win.plot_grid.get_view(0, 0)._curves
    assert win._layout_csv_path == str(FIXTURE)
    assert "drew 2 tabs" in win.statusBar().currentMessage()


def test_with_a_file_already_open_it_asks_how_to_add_tabs_and_matches_other_csvs(qtbot, tmp_path):
    win = MainWindow()
    qtbot.addWidget(win)
    with qtbot.waitSignal(win.csv_panel.csv_loaded, timeout=5000):
        win.csv_panel.load_path(str(FIXTURE))
    first = next(iter(win.data_sources))
    layout = _save_layout(tmp_path, _tab("Both", {"x": [("a", "t")], "y": [("b", "t")]}))

    def pick_second_slot(dialog):
        dialog.slot_combo.setCurrentIndex(1)  # this file is saved CSV "y"

    with (
        patch.object(LayoutIO, "ask_replace_or_append", return_value="append") as ask,
        patch.object(SourceMatchDialog, "exec", return_value=QDialog.DialogCode.Accepted) as match,
    ):
        _open_partially(qtbot, win, layout, pick_second_slot)

    assert ask.called and match.called
    second = [sid for sid in win.data_sources if sid != first][0]
    assert set(win.data_sources[second].store.columns) == {"Sequential", "b", "t"}
    assert win.layout_tabs.tab_names()[-1] == "Both"
    series = win._projects[win._grids()[-1]].subplots[0].series
    # "x" matched (in open order) to the file already open, "y" is this one.
    assert {(s.y_column, s.source_id) for s in series} == {("a", first), ("b", second)}


def test_closing_a_file_before_it_finishes_loading_forgets_its_plan(qtbot, tmp_path):
    win = MainWindow()
    qtbot.addWidget(win)
    layout = _save_layout(tmp_path, _tab("Speed", {"x": [("a", "t")]}))
    with (
        patch.object(QFileDialog, "getOpenFileName", return_value=(layout, "")),
        patch.object(PartialLoadDialog, "exec", return_value=QDialog.DialogCode.Accepted),
    ):
        columns = win.layout_io.plan_partial_load(_big(), str(FIXTURE))
    assert columns == {"Sequential", "a", "t"}

    win._on_csv_closed("big")
    assert win.layout_io.take_partial_load_plan("big") is None


def _big() -> DataSource:
    return DataSource(id="big", path=str(FIXTURE), label="big", store=None)
