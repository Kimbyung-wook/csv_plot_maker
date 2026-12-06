"""Turning a tab's series into plotted curves: each series' X/Y data from its
own open file, its legend name, and fitting subplot ranges to the data.

Also keeping subplot view ranges by grid position across a rebuild, and
capturing / restoring the saved Y ranges.

Plain functions that are handed the open files (`data_sources`, source id ->
DataSource) on every call, rather than keeping a reference to them: the
window replaces that dict outright when every file is closed, so a kept
reference would go stale. MainWindow calls these for the tab it's working on
(see MainWindow._tab_context).
"""

from __future__ import annotations

import numpy as np

from csv_plot_maker.models.data_source import DataSource
from csv_plot_maker.models.project import ProjectState
from csv_plot_maker.models.series import Series
from csv_plot_maker.models.subplot import SubplotConfig
from csv_plot_maker.plotting.plot_grid_widget import PlotGridWidget

DataSources = dict[str, DataSource]


def source_label(source_id: str, data_sources: DataSources) -> str:
    source = data_sources.get(source_id)
    return source.label if source is not None else "?"


def legend_prefix_for(subplot: SubplotConfig, series: Series, data_sources: DataSources) -> str:
    """A "label: " prefix for this series' legend/list entry, but only
    when the subplot actually mixes series from more than one source --
    the common single-file case stays exactly as before (no prefix).
    """
    if len({s.source_id for s in subplot.series}) <= 1:
        return ""
    return f"{source_label(series.source_id, data_sources)}: "


def series_ready(series: Series, data_sources: DataSources) -> bool:
    """Checked per series (not per subplot) so one file still loading
    only leaves that one series unplotted, not the whole subplot --
    other series in it from an already-loaded file still render
    normally. See Series.is_ready.
    """
    return series.is_ready(data_sources.get(series.source_id))


def series_x_data(series: Series, data_sources: DataSources) -> np.ndarray:
    return series.x_data(data_sources[series.source_id])


def series_y_data(series: Series, data_sources: DataSources) -> np.ndarray:
    return series.y_data(data_sources[series.source_id])


def push_series_data(view, subplot: SubplotConfig, series: Series, data_sources: DataSources) -> None:
    """Recompute `series`' plotted data from its source and resend it to
    `view`. Assumes `series` is already ready (see series_ready) --
    callers that iterate all series in a subplot (like replot_subplot)
    still need to check that themselves first.
    """
    x_data = series_x_data(series, data_sources)
    y_data = series_y_data(series, data_sources)
    view.set_series_data(series, x_data, y_data, legend_prefix_for(subplot, series, data_sources))


def sync_x_axis_titles(project: ProjectState, plot_grid: PlotGridWidget) -> None:
    for subplot in project.subplots:
        view = plot_grid.get_view(subplot.row, subplot.col)
        view.set_bottom_label(project.effective_x_label(subplot))


def replot_subplot(
    subplot: SubplotConfig, project: ProjectState, plot_grid: PlotGridWidget, data_sources: DataSources
) -> None:
    view = plot_grid.get_view(subplot.row, subplot.col)
    for series in subplot.series:
        if not series_ready(series, data_sources):
            # Its own file isn't open/loaded yet -- leave it undrawn for
            # now rather than the whole subplot; it appears the moment
            # that file's load finishes and this subplot is replotted
            # again (see MainWindow._on_csv_loaded).
            view.remove_series(series.id)
            continue
        push_series_data(view, subplot, series, data_sources)
    view.set_labels(
        project.effective_x_label(subplot),
        subplot.y_label_left,
        subplot.y_label_right,
    )
    # Whether every OTHER subplot's own bottom title should currently be
    # shown or blanked also depends on this subplot's X column/offset
    # (see ProjectState.has_shared_x_axis), so a change here can flip
    # their titles too, not just this one's.
    sync_x_axis_titles(project, plot_grid)
    # An empty subplot has nothing for a legend to label, so hide it
    # regardless of the show_legend toggle -- otherwise a bare legend
    # box with no entries sits in the corner of a blank plot.
    view.set_legend_visible(subplot.show_legend and bool(subplot.series))
    # Adding/clearing a Y-axis title changes how much width that axis
    # needs but doesn't touch the Y range, so it wouldn't otherwise
    # trigger the left-axis width re-sync -- leaving a newly-typed title
    # squeezed into whatever (too-narrow) width was pinned before it
    # existed, overlapping the tick numbers.
    plot_grid.schedule_axis_width_sync()


def autorange_all_views(project: ProjectState, plot_grid: PlotGridWidget, data_sources: DataSources) -> None:
    """Fit every subplot's X and Y range to its actual data, same as
    clicking each one's "A" (auto range) button.

    Deliberately computed directly from the underlying column data
    rather than by asking pyqtgraph's ViewBox to auto-fit (via
    enableAutoRange()/autoRange()/updateAutoRange()): all three were
    tried and, called immediately after a fresh replot, computed a bogus
    tiny range -- pyqtgraph's own auto-fit depends on the curve's
    on-screen downsampled/clipped representation, whose geometry hasn't
    actually propagated through Qt's scene graph yet at this point, and
    no amount of extra processEvents() after enabling it made that
    reliable. Computing the range ourselves from the raw column data has
    no such dependency on Qt's layout timing.
    """
    if not data_sources:
        return
    for subplot in project.subplots:
        ready = [s for s in subplot.series if series_ready(s, data_sources)]
        if not ready:
            continue
        view = plot_grid.get_view(subplot.row, subplot.col)
        # Each series can come from a different file with its own X data
        # (see Series.x_column), so the fit range spans the union of
        # every ready series' own X/Y, not one shared array.
        x_min = min(float(np.nanmin(series_x_data(s, data_sources))) for s in ready)
        x_max = max(float(np.nanmax(series_x_data(s, data_sources))) for s in ready)
        y_min = min(float(np.nanmin(series_y_data(s, data_sources))) for s in ready)
        y_max = max(float(np.nanmax(series_y_data(s, data_sources))) for s in ready)
        if x_max > x_min:
            view.set_x_range(x_min, x_max, padding=0.02)
        if y_max > y_min:
            view.set_y_range(y_min, y_max, padding=0.02)


# -- keeping view ranges across a rebuild / save ---------------------------

Position = tuple[int, int]


def snapshot_by_position(
    project: ProjectState, plot_grid: PlotGridWidget, getter, predicate=lambda sp: True
) -> dict[Position, object]:
    """Capture getter(view) for every subplot satisfying predicate, keyed
    by grid (row, col) position rather than subplot id/object -- a grid
    rebuild discards and recreates every SubplotView, but each surviving
    subplot keeps its own (row, col), so position is what a later
    apply_by_position() call can still look values back up by. Subplots
    failing predicate simply get no entry (not a None entry).
    """
    return {
        (sp.row, sp.col): getter(plot_grid.get_view(sp.row, sp.col))
        for sp in project.subplots
        if predicate(sp)
    }


def apply_by_position(project: ProjectState, plot_grid: PlotGridWidget, snapshot: dict[Position, object], setter) -> None:
    """Apply setter(view, value) for every subplot whose (row, col) has a
    non-None entry in `snapshot` -- see snapshot_by_position.
    """
    for sp in project.subplots:
        value = snapshot.get((sp.row, sp.col))
        if value is not None:
            setter(plot_grid.get_view(sp.row, sp.col), value)


def capture_y_ranges(project: ProjectState, plot_grid: PlotGridWidget) -> None:
    """Snapshot each subplot's on-screen Y range (primary + secondary,
    whatever the user last zoomed/panned to, or whatever autorange last
    computed) into the project so Save Layout persists it. An empty
    subplot has no meaningful view to capture, so it's reset to None
    rather than saving pyqtgraph's meaningless default (0, 1) range.
    """
    has_series = lambda sp: sp.series
    left = snapshot_by_position(project, plot_grid, lambda v: list(v.get_y_range()), has_series)
    right = snapshot_by_position(
        project,
        plot_grid,
        lambda v: list(v.get_y_range(secondary=True)) if v.has_secondary_series() else None,
        has_series,
    )
    for subplot in project.subplots:
        key = (subplot.row, subplot.col)
        subplot.y_range_left = left.get(key)
        subplot.y_range_right = right.get(key)


def restore_saved_y_ranges(project: ProjectState, plot_grid: PlotGridWidget) -> None:
    """Apply each subplot's saved Y range (see capture_y_ranges) on top of
    whatever autorange_all_views() just computed -- a subplot with no saved
    range (never saved before, or had none to capture) is left at that
    fresh autorange fit instead.
    """
    populated = [sp for sp in project.subplots if sp.series]
    left = {(sp.row, sp.col): sp.y_range_left for sp in populated}
    apply_by_position(project, plot_grid, left, lambda v, r: v.set_y_range(*r, padding=0))
    right = {
        (sp.row, sp.col): sp.y_range_right
        for sp in populated
        if plot_grid.get_view(sp.row, sp.col).has_secondary_series()
    }
    apply_by_position(project, plot_grid, right, lambda v, r: v.set_y_range(*r, secondary=True, padding=0))
