from __future__ import annotations

import copy
import uuid
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from csv_plot_maker.models.data_source import UNASSIGNED_SOURCE_ID, DataSource, SourceRef
from csv_plot_maker.models.subplot import SubplotConfig

if TYPE_CHECKING:
    from csv_plot_maker.models.series import Series


@dataclass
class ProjectState:
    """One layout tab's state: its subplot grid and every series in it.

    Several of these can be open at once, one per layout tab (see
    MainWindow); the open CSV files themselves are shared by every tab.
    """

    csv_path: str | None = None
    # The layout tab's title. Only stored in a multi-tab layout file -- a
    # single-tab layout file is named after the file itself when loaded.
    name: str = ""
    grid_rows: int = 1
    grid_cols: int = 1
    active_subplot_id: str | None = None
    subplots: list[SubplotConfig] = field(default_factory=list)
    legend_font_size: int = 9
    # Every open file's identity (id/label/color; path is informational
    # only) at the time this project was saved, in open order, so
    # reconcile_data_sources() can remap every subplot/series' source_id
    # onto whichever files are open *now* by that same position -- see its
    # docstring. Absent (empty) for a single-CSV-era layout saved before
    # this existed.
    data_sources: list[SourceRef] = field(default_factory=list)

    def build_default_grid(self) -> None:
        self.subplots = [
            SubplotConfig(row=r, col=c)
            for r in range(self.grid_rows)
            for c in range(self.grid_cols)
        ]
        self.active_subplot_id = self.subplots[0].id if self.subplots else None

    def has_series(self) -> bool:
        return any(sp.series for sp in self.subplots)

    def clone_with_new_ids(self) -> ProjectState:
        """A deep copy whose subplots and series all get fresh ids, so the
        copy (a duplicated tab) never shares an id with the original."""
        clone = copy.deepcopy(self)
        for subplot in clone.subplots:
            old_id = subplot.id
            subplot.id = uuid.uuid4().hex
            if clone.active_subplot_id == old_id:
                clone.active_subplot_id = subplot.id
            for series in subplot.series:
                series.id = uuid.uuid4().hex
        return clone

    def get_active_subplot(self) -> SubplotConfig | None:
        return next((sp for sp in self.subplots if sp.id == self.active_subplot_id), None)

    def resize_grid(self, rows: int, cols: int) -> None:
        """Rebuild the grid, preserving existing subplot configs by (row, col) position."""
        old_by_pos = {(sp.row, sp.col): sp for sp in self.subplots}
        self.grid_rows = rows
        self.grid_cols = cols
        self.subplots = [
            old_by_pos.get((r, c), SubplotConfig(row=r, col=c))
            for r in range(rows)
            for c in range(cols)
        ]
        if self.active_subplot_id not in {sp.id for sp in self.subplots}:
            self.active_subplot_id = self.subplots[0].id if self.subplots else None

    def has_shared_x_axis(self) -> bool:
        """True when every subplot plots the exact same X data -- same file,
        same column, *and* same offset -- and each subplot is itself
        internally uniform (no mixed-file/mixed-column series within one
        subplot; see SubplotConfig.x_signature).
        """
        if not self.subplots:
            return False
        signatures = [sp.x_signature() for sp in self.subplots]
        first = signatures[0]
        if first is None or not first[1]:
            return False
        return all(sig == first for sig in signatures)

    def effective_x_label(self, subplot: SubplotConfig) -> str:
        """The bottom-axis title to actually show for `subplot`.

        When every subplot shares the same X data, only the bottom-most row
        needs its own axis title repeated -- every other row's is blanked
        out (not just left at its default) so pyqtgraph's AxisItem reserves
        no height for it, growing every subplot's plot area vertically. Once
        the subplots' X columns/offsets diverge again, every row gets its
        own title back automatically (this is recomputed on every replot,
        never stored as a one-off decision).
        """
        label = subplot.x_label or subplot.default_x_label()
        is_bottom_row = subplot.row == self.grid_rows - 1
        if self.has_shared_x_axis() and not is_bottom_row:
            return ""
        return label

    def find_series_to_move(
        self, target: SubplotConfig, source_id: str, column_name: str, series_id: str = ""
    ) -> tuple[SubplotConfig, Series] | None:
        """The series a move-drop onto `target` relocates, with the subplot
        it is in now, or None to add a new series instead. A column already
        plotted in a *different* subplot gets moved to the drop target
        instead of duplicated there -- dragging it onto another subplot
        reads as "move this series here", not "add a second copy". (A drag
        out of the Data tab's raw column list always adds instead; the
        window doesn't ask this then.)

        `series_id`, when given (a real drag from the series list always
        supplies it -- see column_drag.start_column_drag), picks out that
        *exact* series: unambiguous even if the same column is already
        plotted in more than one other subplot. Without it, falls back to
        matching by (source, column) together, which stays ambiguous -- and
        so leaves every copy alone -- once more than one other subplot has
        a match, since which one to move would otherwise be a guess.
        """
        if series_id:
            for sp in self.subplots:
                if sp.id == target.id:
                    continue
                series = sp.get_series(series_id)
                if series is not None:
                    return sp, series
            return None
        matches = [
            (sp, s)
            for sp in self.subplots
            if sp.id != target.id
            for s in sp.series
            if s.y_column == column_name and s.source_id == source_id
        ]
        return matches[0] if len(matches) == 1 else None

    def prune_invalid_series(self, open_sources: dict[str, DataSource]) -> int:
        """Remove any series that names a Y or X column not actually present
        in its own, already-loaded source -- e.g. a loaded layout was saved
        against a slightly different version of that file. A reference to a
        source that hasn't finished loading yet (or was never resolved to
        any open file at all) is left alone here -- it either resolves once
        that load finishes, or gets cleaned up once that load ultimately
        fails (see the caller).

        Returns how many series were dropped.
        """
        dropped = 0
        for subplot in self.subplots:
            kept = []
            for series in subplot.series:
                source = open_sources.get(series.source_id)
                if source is not None and source.store is not None:
                    names = source.store.numeric_column_names()
                    if series.y_column not in names or (series.x_column and series.x_column not in names):
                        dropped += 1
                        continue
                kept.append(series)
            subplot.series = kept
        return dropped

    def reconcile_data_sources(
        self, open_sources: dict[str, DataSource], mapping: dict[str, str | None] | None = None
    ) -> int:
        """After this project has just been loaded from a saved layout,
        remap every source it references (self.data_sources) onto whichever
        files are *currently* open. The saved file's path is never used to
        go reopen that original file: a layout is a reusable template
        ("this many files, arranged like this") applied to whatever's open.

        `mapping` (saved source id -> open source id, or None for "not
        used") is what the user chose when loading the layout (see
        source_matching). A source id missing from it is left as it is.

        Without `mapping`, saved sources map by position: the Nth file this
        layout was saved against maps onto the Nth file open now, in open
        order; ones beyond the open count are not used. A pre-multi-CSV
        layout (no data_sources) maps onto the first open file.

        Series of a source that isn't used can never resolve and are
        dropped outright (unlike prune_invalid_series, which assumes the
        source might just still be loading). Returns how many.
        """
        if mapping is None:
            mapping = positional_mapping(self.data_sources, open_sources)
        dropped = 0
        for subplot in self.subplots:
            kept = []
            for series in subplot.series:
                # A source the mapping doesn't mention (e.g. a copied tab's
                # series, already pointing at an open file) is kept as is.
                target = mapping.get(series.source_id, series.source_id)
                if target is None:
                    dropped += 1
                    continue
                series.source_id = target
                kept.append(series)
            subplot.series = kept
        return dropped


def positional_mapping(refs: list[SourceRef], open_sources: dict[str, DataSource]) -> dict[str, str | None]:
    """The default matching: the Nth saved source onto the Nth open file,
    and a pre-multi-CSV layout's bare references onto the first one."""
    open_ids = list(open_sources)
    if not refs:
        return {UNASSIGNED_SOURCE_ID: open_ids[0]} if open_ids else {}
    return {ref.id: (open_ids[i] if i < len(open_ids) else None) for i, ref in enumerate(refs)}
