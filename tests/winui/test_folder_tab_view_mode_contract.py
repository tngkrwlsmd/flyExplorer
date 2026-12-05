"""B22: host-run real workspace tab state with an inert Shell boundary."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class FolderTabViewMode(unittest.TestCase):
    def test_native_view_ownership_and_workspace_replace(self):
        cc = shutil.which("g++") or shutil.which("clang++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        with tempfile.TemporaryDirectory(prefix="folder-tab-view-") as tmp:
            p = Path(tmp)
            (p / "windows.h").write_text(
                "#pragma once\nusing HRESULT=long;using HWND=void*;using DWORD=unsigned long;\n"
            )
            (p / "shlobj.h").write_text(
                "#pragma once\nstruct IShellFolder;struct IEnumIDList;\n"
                "using PCIDLIST_ABSOLUTE=const void*;using PIDLIST_ABSOLUTE=void*;\n"
                "using SFGAOF=unsigned;constexpr auto SFGAO_FOLDER=1u;\n"
                "constexpr auto SFGAO_FILESYSTEM=2u;constexpr auto SHCONTF_FOLDERS=32u;\n"
                "constexpr auto SHCONTF_NONFOLDERS=64u;\n"
            )
            stub = p / "stubs.cpp"
            stub.write_text(
                '#include "shell_navigation_core.h"\n'
                'namespace fxfile::shellnav {\n'
                'Location::~Location() noexcept=default;\n'
                'Location::Location(Location&&) noexcept=default;\n'
                'Location& Location::operator=(Location&&) noexcept=default;\n'
                '}\n'
            )
            for fixture, marker in (
                ("native_folder_tab_view_modes.cpp", "FOLDER_TAB_VIEW_MODE_RUNTIME_PASS"),
                ("native_workspace_replace_invariant.cpp", "WORKSPACE_REPLACE_INVARIANT_NATIVE_PASS"),
            ):
                binary = p / "test"
                build = subprocess.run(
                    [cc, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                     "-I", str(p), "-I", str(ROOT / "src/base"),
                     str(ROOT / "tests/winui" / fixture),
                     str(ROOT / "src/base/explorer_ui_state.cpp"),
                     str(ROOT / "app/winui/window_workspace_controller.cpp"),
                     str(stub), "-o", str(binary)],
                    capture_output=True, text=True, timeout=60,
                )
                self.assertEqual(build.returncode, 0, build.stderr)
                run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn(marker, run.stdout)

    def test_restore_projects_selected_view_and_f14_is_not_reset(self):
        coordinator = (ROOT / "app/winui/session_coordinator.cpp").read_text(encoding="utf-8")
        self.assertIn("i==pane.active?state.fileLists[side].viewMode:", coordinator)
        self.assertIn("state.tabViewModes[side][i]);", coordinator)
        self.assertIn("static_cast<fxfile::previewlist::FileViewMode>(savedTab.view)", coordinator)
        self.assertIn("state.tabViewModes[side][source.panes[side].selected];", coordinator)
        main = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        self.assertIn("!restoring&&mFolderViews.lookup(path,remembered)", main)
