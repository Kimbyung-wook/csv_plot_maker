"""Matching a loaded layout's saved CSVs ("slots") onto the open CSVs.

A layout file doesn't keep the paths of the CSVs it was drawn from -- only
each one's id, nickname and color (a "slot"). When it's loaded, every slot
is matched onto one of the CSVs open now, either in open order or as the
user picks (ui/source_match_dialog.py). The resulting mapping goes to
ProjectState.reconcile_data_sources for every tab being loaded.
"""

from __future__ import annotations

from dataclasses import dataclass

from csv_plot_maker.models.data_source import UNASSIGNED_SOURCE_ID
from csv_plot_maker.models.project import ProjectState


@dataclass(frozen=True)
class SourceSlot:
    id: str
    label: str


def layout_slots(projects: list[ProjectState]) -> list[SourceSlot]:
    """The saved CSVs that the given tabs actually draw from, in saved
    order and each once (the tabs of one layout file share their ids). A
    saved CSV that no series uses is not a slot -- there's nothing to
    match. A tab from before multi-CSV layouts (no data_sources) counts as
    one unnamed CSV."""
    slots: list[SourceSlot] = []
    seen: set[str] = set()
    for project in projects:
        used = {series.source_id for subplot in project.subplots for series in subplot.series}
        if not project.data_sources:
            candidates = [SourceSlot(UNASSIGNED_SOURCE_ID, "")] if UNASSIGNED_SOURCE_ID in used else []
        else:
            candidates = [SourceSlot(ref.id, ref.label) for ref in project.data_sources if ref.id in used]
        for slot in candidates:
            if slot.id not in seen:
                seen.add(slot.id)
                slots.append(slot)
    return slots


def order_mapping(slots: list[SourceSlot], open_ids: list[str]) -> dict[str, str | None]:
    """The Nth slot onto the Nth open CSV; slots beyond the open count get
    none."""
    return {slot.id: (open_ids[i] if i < len(open_ids) else None) for i, slot in enumerate(slots)}


def duplicate_slots(mapping: dict[str, str | None]) -> set[str]:
    """Slots that share their open CSV with another slot (one CSV can fill
    only one slot). Slots matched to none never clash."""
    by_target: dict[str, list[str]] = {}
    for slot_id, target in mapping.items():
        if target is not None:
            by_target.setdefault(target, []).append(slot_id)
    return {slot_id for ids in by_target.values() if len(ids) > 1 for slot_id in ids}


def slot_columns(projects: list[ProjectState], slot_id: str | None) -> set[str]:
    """Every column (Y and X) the given tabs draw from one saved CSV -- what
    a file too large to load whole needs to read to draw just those tabs.
    "Sequential" is always included (every file has it, see load_csv)."""
    columns = {"Sequential"}
    if slot_id is None:
        return columns
    for project in projects:
        for subplot in project.subplots:
            for series in subplot.series:
                if series.source_id == slot_id:
                    columns.add(series.y_column)
                    if series.x_column:
                        columns.add(series.x_column)
    return columns
