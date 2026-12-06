"""Saving and loading layout / tab files for the main window.

"Layout" = every tab at once (the multi-tab file format); "Tab" = one tab
(the single-tab format every layout file had before tabs existed). Also the
"Load Only a Layout's Columns" plan for a CSV too large to load whole.

LayoutIO holds the window and reads its state through it on every call
(the window replaces its `data_sources` dict outright when every file is
closed, so a kept reference would go stale). Drawing a loaded tab uses the
window's own tab machinery (MainWindow._add_tab, _show_project_in_tab,
_layout_progress ...).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QDialog, QFileDialog, QInputDialog, QMessageBox

from csv_plot_maker.models.data_source import DataSource
from csv_plot_maker.models.project import ProjectState
from csv_plot_maker.models.serialization import (
    LayoutFile,
    config_path_for_csv,
    load_layout_file,
    save_project,
    save_workspace,
)
from csv_plot_maker.models.source_matching import layout_slots
from csv_plot_maker.plotting.plot_grid_widget import PlotGridWidget
from csv_plot_maker.ui import series_plotting
from csv_plot_maker.ui.partial_load_dialog import PartialLoadDialog
from csv_plot_maker.ui.source_match_dialog import SourceMatchDialog

if TYPE_CHECKING:
    from csv_plot_maker.ui.main_window import MainWindow

# Characters Windows doesn't allow in a file name (Save Tab As's default name).
_FILENAME_UNSAFE = re.compile(r'[<>:"/\|?*]')


@dataclass
class PartialLoadPlan:
    """What to draw once a partially loaded file finishes (see
    LayoutIO.plan_partial_load): the chosen tabs, how their saved CSVs map
    onto open files, and "replace" or "append" the open tabs."""

    layout: LayoutFile
    mapping: dict[str, str | None]
    mode: str
    layout_name: str


class LayoutIO:
    def __init__(self, window: MainWindow) -> None:
        self._win = window
        # Source id -> tabs to draw once that partially loaded file finishes.
        self._plans: dict[str, PartialLoadPlan] = {}

    def take_partial_load_plan(self, source_id: str) -> PartialLoadPlan | None:
        """The plan made for this file (see plan_partial_load), forgotten
        once taken -- also called when the file is closed before it loads."""
        return self._plans.pop(source_id, None)

    # -- saving ------------------------------------------------------------

    def capture_tab_for_saving(self, grid: PlotGridWidget) -> ProjectState:
        with self._win._tab_context(grid):
            series_plotting.capture_y_ranges(self._win.project, self._win.plot_grid)
            self._win._capture_data_source_refs()
            return self._win.project

    def collect_layout(self) -> LayoutFile:
        return LayoutFile(
            tabs=[self.capture_tab_for_saving(grid) for grid in self._win._grids()],
            active_tab=self._win.layout_tabs.currentIndex(),
            legend_font_size=self._win._legend_font_size,
            multi_tab=True,
        )

    def on_save_config(self) -> None:
        if not self._win._layout_csv_path:
            self._win.statusBar().showMessage("Load a CSV first")
            return
        config_path = config_path_for_csv(self._win._layout_csv_path)
        save_workspace(self.collect_layout(), str(config_path))
        self._win.statusBar().showMessage(f"Saved layout ({self._win.layout_tabs.count()} tabs) to {config_path.name}")

    def on_save_config_as(self) -> None:
        if not self._win._layout_csv_path:
            self._win.statusBar().showMessage("Load a CSV first")
            return
        default_path = str(config_path_for_csv(self._win._layout_csv_path))
        path, _ = QFileDialog.getSaveFileName(self._win, "Save Layout As", default_path, "JSON Files (*.json)")
        if not path:
            return
        save_workspace(self.collect_layout(), path)
        self._win.statusBar().showMessage(f"Saved layout ({self._win.layout_tabs.count()} tabs) to {Path(path).name}")

    def default_tab_file_path(self) -> str:
        """Beside the CSV, named after the current tab."""
        name = _FILENAME_UNSAFE.sub("_", self._win.project.name).strip(" .") or "layout"
        return str(Path(self._win._layout_csv_path).parent / f"{name}.json")

    def on_save_tab_as(self) -> None:
        if not self._win._layout_csv_path:
            self._win.statusBar().showMessage("Load a CSV first")
            return
        path, _ = QFileDialog.getSaveFileName(
            self._win, "Save Tab As", self.default_tab_file_path(), "JSON Files (*.json)"
        )
        if not path:
            return
        self.save_tab_to_path(path)

    def save_tab_to_path(self, path: str) -> None:
        save_project(self.capture_tab_for_saving(self._win.plot_grid), path)
        self._win.statusBar().showMessage(f"Saved tab '{self._win.project.name}' to {Path(path).name}")

    # -- loading -----------------------------------------------------------

    def warn_load_csv_first(self) -> None:
        # A layout is applied onto the currently open CSV(s) and never opens
        # files by itself, so without one there is nothing for it to map onto.
        QMessageBox.warning(self._win, "Load Layout", "Load a CSV file first, then load the layout.")

    def on_load_config(self) -> None:
        if not self._win._layout_csv_path:
            self.warn_load_csv_first()
            return
        config_path = config_path_for_csv(self._win._layout_csv_path)
        if not config_path.exists():
            self._win.statusBar().showMessage(f"No saved layout found at {config_path.name}")
            return
        self.load_layout_from_path(str(config_path))

    def on_load_config_as(self) -> None:
        if not self._win._layout_csv_path:
            self.warn_load_csv_first()
            return
        path, _ = QFileDialog.getOpenFileName(self._win, "Load Layout As", "", "JSON Files (*.json)")
        if not path:
            return
        self.load_layout_from_path(path)

    def read_layout_file(self, path: str) -> LayoutFile | None:
        try:
            return load_layout_file(path)
        except Exception as exc:
            self._win.statusBar().showMessage(f"Failed to load layout: {exc}")
            return None

    def ask_replace_or_append(self, layout: LayoutFile, file_name: str) -> str:
        """"replace", "append" or "" (cancelled)."""
        box = QMessageBox(self._win)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Load Layout")
        count = len(layout.tabs)
        box.setText(
            f"{file_name} has {count} tab{'s' if count != 1 else ''}.\n"
            "Replace the open tabs with them, or add them after the open tabs?"
        )
        replace_button = box.addButton("Replace", QMessageBox.ButtonRole.AcceptRole)
        append_button = box.addButton("Append", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(replace_button)
        box.exec()
        clicked = box.clickedButton()
        if clicked is replace_button:
            return "replace"
        if clicked is append_button:
            return "append"
        return ""

    def load_layout_from_path(self, path: str, mode: str = "ask") -> None:
        """Load every tab in a layout file. `mode`: "replace" the open tabs,
        "append" after them, or "ask" the user which."""
        layout = self.read_layout_file(path)
        if layout is None:
            return
        if mode == "ask":
            mode = self.ask_replace_or_append(layout, Path(path).name)
        if mode not in ("replace", "append"):
            return
        mapping = self.ask_source_mapping(layout.tabs, "Load Layout")
        if mapping is None:
            return
        with self._win._layout_progress(f"Loading layout {Path(path).name}...", layout.tabs):
            if mode == "replace":
                dropped = self.replace_all_tabs(layout, mapping)
            else:
                dropped = self.append_tabs(layout, mapping)
        self._win._refresh_selector_and_controls()

        count = len(layout.tabs)
        message = f"Loaded layout ({count} tab{'s' if count != 1 else ''}) from {Path(path).name}"
        if dropped:
            message += f" ({dropped} series dropped: no longer valid)"
        self._win.statusBar().showMessage(message)

    def replace_all_tabs(self, layout: LayoutFile, mapping: dict[str, str | None] | None = None) -> int:
        """Swap every open tab for the layout's tabs, its legend text size
        included. `mapping`: see MainWindow._show_project_in_tab. Returns how many
        series were dropped as no longer valid."""
        old_grids = self._win._grids()
        self._win._legend_font_size = layout.legend_font_size
        new_grids = [self._win._add_tab(project) for project in layout.tabs]
        for grid in old_grids:
            self._win._remove_tab(grid)
        dropped = sum(
            self._win._show_project_in_tab(grid, project, restore_saved_ranges=True, mapping=mapping)
            for grid, project in zip(new_grids, layout.tabs)
        )
        self._win.layout_tabs.setCurrentIndex(layout.active_tab)
        self._win._sync_legend_font_menu()
        return dropped

    def append_tabs(self, layout: LayoutFile, mapping: dict[str, str | None] | None = None) -> int:
        """Add the layout's tabs after the open ones (the app-wide legend
        text size stays as it is)."""
        dropped = 0
        first_new = self._win.layout_tabs.count()
        for project in layout.tabs:
            project.name = self._win._unique_tab_name(project.name)
            grid = self._win._add_tab(project)
            dropped += self._win._show_project_in_tab(grid, project, restore_saved_ranges=True, mapping=mapping)
        self._win.layout_tabs.setCurrentIndex(first_new + layout.active_tab)
        return dropped

    def plan_partial_load(self, source: DataSource, csv_path: str) -> set[str] | None:
        """For a CSV too large to load whole (see CsvPanel.load_path): ask
        which tabs of a layout/tab file to draw from it, which of the
        layout's saved CSVs it is, and -- before the long load, not after --
        how to place the tabs and match their other saved CSVs to the files
        already open. Remembers the answers for MainWindow._on_csv_loaded and returns
        the columns to load, or None if the user cancelled anywhere."""
        title = "Load Only a Layout's Columns"
        layout_path, _ = QFileDialog.getOpenFileName(
            self._win, f"{title}: choose a layout or tab file", str(Path(csv_path).parent), "JSON Files (*.json)"
        )
        if not layout_path:
            return None
        layout = self.read_layout_file(layout_path)
        if layout is None:
            return None
        dialog = PartialLoadDialog(layout.tabs, source.label, Path(layout_path).name, self._win)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        tabs = dialog.selected_tabs()
        slot_id = dialog.slot_id()

        mode = "replace"
        others: dict[str, str | None] = {}
        if self._win.data_sources:
            mode = self.ask_replace_or_append(LayoutFile(tabs=tabs), Path(layout_path).name)
            if not mode:
                return None
            other_slots = [slot for slot in layout_slots(tabs) if slot.id != slot_id]
            if other_slots:
                match = SourceMatchDialog(other_slots, list(self._win.data_sources.values()), title, self._win)
                if match.exec() != QDialog.DialogCode.Accepted:
                    return None
                others = match.mapping()
        else:
            others = {slot.id: None for slot in layout_slots(tabs) if slot.id != slot_id}

        mapping = dict(others)
        if slot_id is not None:
            mapping[slot_id] = source.id
        self._plans[source.id] = PartialLoadPlan(
            layout=LayoutFile(tabs=tabs, legend_font_size=layout.legend_font_size, multi_tab=True),
            mapping=mapping,
            mode=mode,
            layout_name=Path(layout_path).name,
        )
        return dialog.columns()

    def draw_partial_load_plan(self, source: DataSource, plan: PartialLoadPlan) -> None:
        """A partially loaded file just finished: draw the tabs chosen for it
        in plan_partial_load."""
        if not self._win.data_sources:
            # Like the first file opened normally: Save Layout goes beside it.
            self._win._layout_csv_path = source.path
        self._win.data_sources[source.id] = source
        count = len(plan.layout.tabs)
        with self._win._layout_progress(f"Loading layout {plan.layout_name}...", plan.layout.tabs):
            if plan.mode == "replace":
                dropped = self.replace_all_tabs(plan.layout, plan.mapping)
            else:
                dropped = self.append_tabs(plan.layout, plan.mapping)
        self._win._refresh_selector_and_controls()
        store = source.store
        message = (
            f"{store.row_count:,} rows, {len(store.columns) - 1} columns loaded from {source.path} "
            f"in {store.load_time_ms:.0f} ms ({store.total_nbytes() / (1024 * 1024):,.0f} MB in memory)"
            f" -- drew {count} tab{'s' if count != 1 else ''} from {plan.layout_name}"
        )
        if dropped:
            message += f" ({dropped} series dropped: no longer valid)"
        self._win.statusBar().showMessage(message)

    def ask_source_mapping(self, projects: list[ProjectState], title: str) -> dict[str, str | None] | None:
        """Which open CSV each saved CSV of the tabs being loaded is drawn
        from (see models/source_matching.py), or None if the user cancelled.

        One saved CSV and one open CSV are matched without asking. If fewer
        CSVs are open than the tabs draw from, a warning comes first; then,
        as in every other case, the user matches them in SourceMatchDialog.
        """
        slots = layout_slots(projects)
        open_sources = list(self._win.data_sources.values())
        if not slots or not open_sources:
            return {}
        if len(slots) == 1 and len(open_sources) == 1:
            return {slots[0].id: open_sources[0].id}
        if len(open_sources) < len(slots):
            answer = QMessageBox.warning(
                self._win,
                title,
                f"Not enough CSV files open: these tabs draw from {len(slots)} CSV files, "
                f"but only {len(open_sources)} {'are' if len(open_sources) != 1 else 'is'} open.\n"
                "Series of a CSV left unmatched will not be drawn.\n\n"
                "Continue and choose which CSV files to use?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Yes,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return None
        dialog = SourceMatchDialog(slots, open_sources, title, self._win)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return dialog.mapping()

    def pick_tab(self, layout: LayoutFile, title: str) -> ProjectState | None:
        """The one tab to load from a layout file -- asked for when the
        file holds several."""
        if len(layout.tabs) == 1:
            return layout.tabs[0]
        names = [tab.name for tab in layout.tabs]
        name, ok = QInputDialog.getItem(
            self._win, title, "This file has several tabs. Load which one?", names, layout.active_tab, False
        )
        if not ok:
            return None
        return layout.tabs[names.index(name)]

    def ask_tab_file(self, title: str) -> str:
        if not self._win._layout_csv_path:
            self.warn_load_csv_first()
            return ""
        path, _ = QFileDialog.getOpenFileName(self._win, title, "", "JSON Files (*.json)")
        return path

    def on_load_tab_as(self) -> None:
        path = self.ask_tab_file("Load Tab As")
        if path:
            self.load_tab_from_path(path, new_tab=False)

    def on_load_tab_as_new(self) -> None:
        path = self.ask_tab_file("Load Tab As New")
        if path:
            self.load_tab_from_path(path, new_tab=True)

    def load_tab_from_path(self, path: str, new_tab: bool) -> None:
        """Load one tab from a layout file into the current tab (replacing
        it) or into a new tab. A single-tab file's tab is named after the
        file; a multi-tab file's keeps its saved name."""
        layout = self.read_layout_file(path)
        if layout is None:
            return
        title = "Load Tab As New" if new_tab else "Load Tab As"
        project = self.pick_tab(layout, title)
        if project is None:
            return
        mapping = self.ask_source_mapping([project], title)
        if mapping is None:
            return
        with self._win._layout_progress(f"Loading tab from {Path(path).name}...", [project]):
            if new_tab:
                project.name = self._win._unique_tab_name(project.name)
                grid = self._win._add_tab(project, self._win.layout_tabs.currentIndex() + 1)
            else:
                grid = self._win.plot_grid
                project.name = self._win._unique_tab_name(project.name, ignore=grid)
            dropped = self._win._show_project_in_tab(grid, project, restore_saved_ranges=True, mapping=mapping)
        self._win._refresh_selector_and_controls()

        message = f"Loaded tab '{project.name}' from {Path(path).name}"
        if dropped:
            message += f" ({dropped} series dropped: no longer valid)"
        self._win.statusBar().showMessage(message)
