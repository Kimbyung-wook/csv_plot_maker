"""A series' Y data mode: Value, Difference (y[i] - y[i-1]) or Speed
(difference per X step)."""

import json

import numpy as np

from csv_plot_maker.data.column_store import ColumnStore
from csv_plot_maker.models.data_source import DataSource
from csv_plot_maker.models.project import ProjectState
from csv_plot_maker.models.serialization import load_project, save_project
from csv_plot_maker.models.series import Series, change_per_row
from csv_plot_maker.plotting.subplot_view import _legend_name
from csv_plot_maker.ui.main_window import MainWindow


def _source(**columns: np.ndarray) -> DataSource:
    store = ColumnStore(row_count=len(next(iter(columns.values()))))
    for name, values in columns.items():
        store.set_column(name, values, is_numeric=True)
    return DataSource(id="src", path="src.csv", label="src", store=store)


# -- calculation -------------------------------------------------------------


def test_difference_is_the_change_from_the_previous_row_and_zero_at_the_first():
    assert list(change_per_row(np.array([1.0, 4.0, 2.0]))) == [0.0, 3.0, -2.0]


def test_speed_divides_by_the_x_step():
    y = np.array([0.0, 10.0, 40.0])
    t = np.array([0.0, 2.0, 5.0])
    assert list(change_per_row(y, t)) == [0.0, 5.0, 10.0]


def test_empty_values_and_a_zero_x_step_give_zero():
    y = np.array([1.0, np.nan, 3.0, 5.0, 6.0])
    t = np.array([0.0, 1.0, 2.0, 2.0, 3.0])
    assert list(change_per_row(y)) == [0.0, 0.0, 0.0, 2.0, 1.0]
    assert list(change_per_row(y, t)) == [0.0, 0.0, 0.0, 0.0, 1.0]


def test_unsigned_integer_columns_go_negative_instead_of_wrapping():
    assert list(change_per_row(np.array([5, 3], dtype=np.uint8))) == [0.0, -2.0]


def test_single_row_and_empty_columns():
    assert list(change_per_row(np.array([7.0]))) == [0.0]
    assert list(change_per_row(np.array([]))) == []


def test_scale_and_offset_apply_to_the_change():
    source = _source(t=np.array([0.0, 1.0, 3.0]), a=np.array([1.0, 3.0, 7.0]))
    series = Series(y_column="a", x_column="t", scale=10.0, offset=1.0, y_mode="difference")
    assert list(series.y_data(source)) == [1.0, 21.0, 41.0]
    series.y_mode = "speed"
    assert list(series.y_data(source)) == [1.0, 21.0, 21.0]
    series.y_mode = "value"
    assert list(series.y_data(source)) == [11.0, 31.0, 71.0]


def test_legend_and_list_name_show_the_mode():
    series = Series(y_column="alt", x_column="time")
    assert series.y_label() == "alt"
    series.y_mode = "difference"
    assert _legend_name(series) == "Δalt"
    series.y_mode = "speed"
    series.scale = 2.0
    assert _legend_name(series) == "Δalt/Δtime (×2)"


# -- saving ----------------------------------------------------------------


def test_mode_is_saved_and_older_files_load_as_value(tmp_path):
    path = tmp_path / "layout.json"
    project = ProjectState(grid_rows=1, grid_cols=1)
    project.build_default_grid()
    project.subplots[0].add_series(Series(y_column="a", x_column="t", y_mode="speed"))
    save_project(project, str(path))
    assert load_project(str(path)).subplots[0].series[0].y_mode == "speed"

    data = json.loads(path.read_text(encoding="utf-8"))
    del data["subplots"][0]["series"][0]["y_mode"]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert load_project(str(path)).subplots[0].series[0].y_mode == "value"


# -- style panel -------------------------------------------------------------


def test_choosing_a_mode_in_the_style_panel_replots_the_selected_series(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    source = _source(
        Sequential=np.array([0.0, 1.0, 2.0, 3.0]),
        t=np.array([0.0, 2.0, 4.0, 5.0]),
        a=np.array([1.0, 3.0, 7.0, 8.0]),
    )
    win._on_csv_loaded(source)
    subplot = win._active_subplot()
    win._on_column_dropped(subplot.row, subplot.col, source.id, "a", move=False)
    series = subplot.series[-1]
    series.x_column = "t"
    win._on_series_selection_changed(series.id)
    panel = win.style_panel
    assert [panel.y_mode_combo.itemText(i) for i in range(panel.y_mode_combo.count())] == [
        "Value",
        "Difference",
        "Speed",
    ]

    panel.y_mode_combo.setCurrentIndex(panel.y_mode_combo.findData("difference"))
    assert series.y_mode == "difference"
    _x, y = win._active_view()._curves[series.id].getData()
    assert list(y) == [0.0, 2.0, 4.0, 1.0]
    assert win.series_panel.selected_series_id() == series.id

    panel.y_mode_combo.setCurrentIndex(panel.y_mode_combo.findData("speed"))
    _x, y = win._active_view()._curves[series.id].getData()
    assert list(y) == [0.0, 1.0, 2.0, 1.0]

    # Selecting the series again shows its saved mode.
    win._on_series_selection_changed(series.id)
    assert panel.current_y_mode() == "speed"
