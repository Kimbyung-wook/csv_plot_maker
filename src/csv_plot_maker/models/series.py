from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal

import numpy as np

from csv_plot_maker.models.data_source import UNASSIGNED_SOURCE_ID

if TYPE_CHECKING:
    from csv_plot_maker.models.data_source import DataSource

LineStyle = Literal["solid", "dash", "dot", "dashdot"]
Axis = Literal["primary", "secondary"]
# What a series plots on Y: its column's values, the change from the previous
# row ("difference", y[i] - y[i-1]), or that change per unit of X ("speed",
# (y[i] - y[i-1]) / (x[i] - x[i-1]) -- the rate over time when X is time).
YMode = Literal["value", "difference", "speed"]
Y_MODES: tuple[YMode, ...] = ("value", "difference", "speed")


@dataclass
class Series:
    """One plotted line: a Y column with an axis assignment and visual style.

    Identified by `id`, not by column name, so the same column can be added
    as multiple independent series (duplicate selection requirement).
    """

    y_column: str
    source_id: str = UNASSIGNED_SOURCE_ID
    # This series' own X data -- always a column from `source_id` (the same
    # file its Y data comes from), never a different one: pairing X/Y from
    # two different files almost never has matching row counts, so a subplot
    # mixing files needs each series to carry its own X, not one shared per
    # subplot (see ui/series_plotting.series_x_data).
    x_column: str = ""
    x_offset: float = 0.0
    axis: Axis = "primary"
    color: str = "#1f77b4"
    line_style: LineStyle = "solid"
    marker: str | None = None
    width: float = 1.5
    scale: float = 1.0
    offset: float = 0.0
    y_mode: YMode = "value"
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    @classmethod
    def for_column(cls, source: DataSource, column_name: str, color: str) -> Series:
        """A new series for a column dropped onto a subplot, X defaulting to
        the file's own default X column (see DataSource.default_x_column).

        A mostly-empty column (e.g. a rarely-updated periodic "echo" field)
        has its few real samples too far apart for a plain connecting line
        to ever draw between two of them -- it defaults to marker-only so
        it's visible immediately instead of looking like nothing was added.
        A connecting line would also be misleading here even on the rare
        occasion two real samples do land on adjacent rows: it implies a
        smooth transition between two far-apart timestamps that isn't
        actually in the data.
        """
        sparse = source.store.is_sparse(column_name)
        return cls(
            y_column=column_name,
            source_id=source.id,
            x_column=source.default_x_column() or "",
            color=color,
            marker="dot" if sparse else None,
            line_style="none" if sparse else "solid",
        )

    def is_ready(self, source: DataSource | None) -> bool:
        """False while this series has no X column chosen yet, or `source`
        (its own file, looked up by the caller from `source_id`) isn't open
        and fully loaded -- e.g. right after Load Layout queued an auto-
        reopen for a file that isn't open yet.
        """
        if not self.x_column:
            return False
        return source is not None and source.store is not None

    def x_data(self, source: DataSource) -> np.ndarray:
        """`source` must be this series' own, already-loaded source (see is_ready)."""
        return source.store.get(self.x_column) + self.x_offset

    def y_data(self, source: DataSource) -> np.ndarray:
        """`source` must be this series' own, already-loaded source (see
        is_ready). In "difference"/"speed" mode, scale and offset apply to
        the computed change, not to the raw values."""
        raw = source.store.get(self.y_column)
        if self.y_mode == "value":
            return raw * self.scale + self.offset
        x = source.store.get(self.x_column) if self.y_mode == "speed" else None
        return change_per_row(raw, x) * self.scale + self.offset

    def y_label(self) -> str:
        """The Y column's name as shown in the legend and series list,
        marked when it plots a change rather than the values."""
        if self.y_mode == "difference":
            return f"Δ{self.y_column}"
        if self.y_mode == "speed":
            return f"Δ{self.y_column}/Δ{self.x_column}"
        return self.y_column


def change_per_row(y: np.ndarray, x: np.ndarray | None = None) -> np.ndarray:
    """y[i] - y[i-1] for every row, divided by x[i] - x[i-1] if `x` is given.

    Computed in float64 (a column stored as unsigned integers would wrap
    around on a negative difference). Where there's no answer -- the first
    row (nothing before it), a row next to an empty (NaN) value, or a zero X
    step -- the result is 0 rather than a gap.
    """
    y = y.astype(np.float64, copy=False)
    result = np.zeros(len(y), dtype=np.float64)
    if len(y) > 1:
        step = np.diff(y)
        if x is not None:
            with np.errstate(divide="ignore", invalid="ignore"):
                step = step / np.diff(x.astype(np.float64, copy=False))
        result[1:] = step
    return np.nan_to_num(result, nan=0.0, posinf=0.0, neginf=0.0, copy=False)
