from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from csv_plot_maker.data.column_store import ColumnStore

# A small, fixed sequence of muted background tints -- deliberately distinct
# from the saturated per-series line-color palette (style_map.next_default_color)
# so a "which file is this from" background tint never gets mistaken for a
# curve's own color. Cycles once more than 8 files are open.
SOURCE_COLOR_PALETTE = [
    "#dbeafe",  # blue
    "#dcfce7",  # green
    "#fef3c7",  # amber
    "#fce7f3",  # pink
    "#ede9fe",  # violet
    "#fee2e2",  # red
    "#e0f2fe",  # cyan
    "#f3f4f6",  # neutral gray
]


def color_for_index(index: int) -> str:
    return SOURCE_COLOR_PALETTE[index % len(SOURCE_COLOR_PALETTE)]


# Series.source_id's default -- also what a pre-multi-CSV-era saved layout's
# series always have, since source_id didn't exist yet when they were
# written (see ProjectState.reconcile_data_sources, which remaps this
# sentinel to whichever file is open in that fallback case). Named here
# instead of comparing to a bare "" at each call site, since both files rely
# on the same convention with no other structural link between them.
UNASSIGNED_SOURCE_ID = ""


@dataclass
class DataSource:
    """One loaded CSV file: its columns plus the identity needed to tell it
    apart from every other loaded file once more than one is open at a time.

    `id` (not `path`) is what `Series`/`SubplotConfig` reference, since the
    same path could in principle be reopened after being closed and should
    read as a fresh source rather than silently reattaching old series to it.
    """

    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    path: str = ""
    label: str = ""
    color: str = field(default_factory=lambda: color_for_index(0))
    store: ColumnStore | None = None
    # A file too large to load whole loads only these of its columns (the
    # file's own header names, see loader.original_column_names); None means
    # every column. Runtime-only, never saved.
    loaded_columns: list[str] | None = None

    @property
    def is_partial(self) -> bool:
        return self.loaded_columns is not None

    @property
    def display_label(self) -> str:
        """The label as the left panel shows it: marked when only some
        columns were loaded."""
        return f"{self.label} (partial)" if self.is_partial else self.label

    def default_x_column(self) -> str | None:
        """The X column a new series from this file starts with -- its
        timestamp column if it has one, else the synthetic row-index
        fallback every file always has. None while it hasn't finished
        loading (nothing to default to yet).
        """
        if self.store is None:
            return None
        names = self.store.numeric_column_names()
        if not names:
            return None
        return "timestamp" if "timestamp" in names else "Sequential"


@dataclass
class SourceRef:
    """A DataSource's identity as recorded in a saved layout: its id (what
    the layout's series point at), label and color -- without its
    `ColumnStore` (never serialized). `path` is runtime-only: it's left out
    of saved files, since a layout never reopens the file it was saved
    against (see serialization._project_to_dict), and is "" when loaded.
    """

    id: str
    label: str
    color: str
    path: str = ""

    @classmethod
    def from_source(cls, source: DataSource) -> SourceRef:
        return cls(id=source.id, path=source.path, label=source.label, color=source.color)
