"""series_plotting: a series' data, legend prefix and fit ranges, checked
without a MainWindow (the logic moved out of it)."""

import numpy as np

from csv_plot_maker.data.column_store import ColumnStore
from csv_plot_maker.models.data_source import DataSource
from csv_plot_maker.models.project import ProjectState
from csv_plot_maker.models.series import Series
from csv_plot_maker.plotting.plot_grid_widget import PlotGridWidget
from csv_plot_maker.ui import series_plotting


def _source(source_id: str, offset: float = 0.0) -> DataSource:
    store = ColumnStore(row_count=3)
    for name, values in (("Sequential", [1.0, 2.0, 3.0]), ("a", [1.0, 5.0, 2.0])):
        store.set_column(name, np.array(values) + (offset if name == "a" else 0.0), is_numeric=True)
    return DataSource(id=source_id, path=f"{source_id}.csv", label=source_id, store=store)


def _project(*series: Series) -> ProjectState:
    project = ProjectState(grid_rows=1, grid_cols=1)
    project.build_default_grid()
    for s in series:
        project.subplots[0].add_series(s)
    return project


def test_legend_prefix_only_when_a_subplot_mixes_files():
    sources = {"f1": _source("f1"), "f2": _source("f2")}
    one = Series(y_column="a", x_column="Sequential", source_id="f1")
    project = _project(one, Series(y_column="a", x_column="Sequential", source_id="f1"))
    assert series_plotting.legend_prefix_for(project.subplots[0], one, sources) == ""
    project.subplots[0].add_series(Series(y_column="a", x_column="Sequential", source_id="f2"))
    assert series_plotting.legend_prefix_for(project.subplots[0], one, sources) == "f1: "
    assert series_plotting.source_label("gone", sources) == "?"


def test_a_series_whose_file_is_not_loaded_is_not_ready():
    loading = DataSource(id="f2", path="f2.csv", label="f2", store=None)
    sources = {"f1": _source("f1"), "f2": loading}
    assert series_plotting.series_ready(Series(y_column="a", x_column="Sequential", source_id="f1"), sources)
    assert not series_plotting.series_ready(Series(y_column="a", x_column="Sequential", source_id="f2"), sources)
    assert not series_plotting.series_ready(Series(y_column="a", x_column="Sequential", source_id="none"), sources)


def test_replot_draws_ready_series_and_autorange_spans_every_file(qtbot):
    grid = PlotGridWidget()
    qtbot.addWidget(grid)
    grid.rebuild(1, 1)
    sources = {"f1": _source("f1"), "f2": _source("f2", offset=100.0)}
    first = Series(y_column="a", x_column="Sequential", source_id="f1")
    second = Series(y_column="a", x_column="Sequential", source_id="f2")
    waiting = Series(y_column="a", x_column="Sequential", source_id="not_open")
    project = _project(first, second, waiting)

    series_plotting.replot_subplot(project.subplots[0], project, grid, sources)
    series_plotting.autorange_all_views(project, grid, sources)

    view = grid.get_view(0, 0)
    assert set(view._curves) == {first.id, second.id}
    y_min, y_max = view.get_y_range()
    assert y_min <= 1.0 and y_max >= 105.0
