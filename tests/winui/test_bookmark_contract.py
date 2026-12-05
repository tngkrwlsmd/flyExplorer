from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app" / "winui"
BASE = ROOT / "src" / "base"

def read(path):
    return path.read_text(encoding="utf-8-sig")

def recovery_handlers(source):
    slices=(("void MainWindow::InitializeBookmarks()", "bool MainWindow::OpenBookmarkFolder("),
            ("void MainWindow::OnAddBookmark(", "void MainWindow::OnToggleBookmarks("),
            ("void MainWindow::OnBookmarkSelectionChanged(", "} // namespace winrt::"))
    return "\n".join(source[source.index(a):source.index(b,source.index(a))] for a,b in slices)


class BookmarkContracts(unittest.TestCase):
    def test_bookmark_mutations_require_recovered_store_and_current_editor(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=read(APP/"bookmark_features.cpp")
        fixture=Path(__file__).with_name("native_bookmark_storage_recovery.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-bookmark-recovery-") as tmp:
            root=Path(tmp)
            (root/"bookmark-recovery-actions.inc").write_text(recovery_handlers(source),
                                                              encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                   "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),26,result.stdout)

    def test_private_store_rejects_stale_writes_through_actual_save_method(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        code = read(BASE / "bookmark_store.cpp")
        code = code[code.index("bool Store::load() noexcept"):
                    code.index("ImportResult Store::importLegacy")]
        fixture = Path(__file__).with_name("native_bookmark_store_conflict.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-bookmark-conflict-") as tmp:
            root = Path(tmp)
            (root / "bookmark-store-conflict.inc").write_text(code, encoding="utf-8")
            exe = root / "probe"
            build = subprocess.run([compiler, "-std=c++17", "-I", str(BASE), "-I", str(root),
                                    str(fixture), "-o", str(exe)], capture_output=True,
                                   text=True, timeout=45)
            self.assertEqual(build.returncode, 0, build.stderr)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 14, result.stdout)

    def test_native_store_is_built_into_product(self):
        project = read(APP / "flyExplorer.project-template.xml")
        for path in ("bookmark_features.cpp",
                     r"..\..\src\base\bookmark_store.cpp",
                     r"..\..\src\base\bookmark_store.h"):
            self.assertIn(path, project)

    def test_store_is_bounded_private_and_atomic(self):
        header = read(BASE / "bookmark_store.h")
        body = read(BASE / "bookmark_store.cpp")
        self.assertIn("kMaxItems = 100", header)
        self.assertIn("kMaxName = 256", header)
        self.assertIn("bookmarks-v1.txt", body)
        self.assertIn("MOVEFILE_WRITE_THROUGH |", body)
        self.assertIn("(replaceExisting ? MOVEFILE_REPLACE_EXISTING : 0)", body)
        self.assertIn("saveToImpl(path, mProfileExists)", body)
        self.assertIn("FILE_ATTRIBUTE_REPARSE_POINT", body)
        self.assertNotIn(r"APPDATA\fxfile", body)

    def test_private_profiles_share_load_and_save_budget_and_boundaries(self):
        body = read(BASE / "bookmark_store.cpp")
        self.assertIn("readBytes(path, kBookmarkFileMaxBytes, bytes)", body)
        self.assertIn(r"text.back() != L'\n'", body)
        self.assertLess(body.index("utf8.size() > kBookmarkFileMaxBytes"),
                        body.index("return writeAtomic(path, utf8, replaceExisting);"))
        fixture = read(ROOT / "tests" / "winui" / "m20" / "m20_native_fixture.cpp")
        for case in ("bookmark_unterminated_path_cannot_replace_loaded_model",
                     "bookmark_complete_lf_profile_remains_readable",
                     "bookmark_exact_file_budget_roundtrips",
                     "bookmark_oversized_save_preserves_previous_readable_file"):
            self.assertIn(case, fixture)

    def test_legacy_import_is_explicit_read_only_source(self):
        body = read(BASE / "bookmark_store.cpp")
        self.assertIn('L"bookmark.item" + std::to_wstring(i)', body)
        self.assertIn('L".name"', body)
        self.assertIn('L".path"', body)
        self.assertIn("SHGetKnownFolderPath", body)
        self.assertNotIn("TypeBookmark", body)

    def test_winui_has_bookmark_bar_and_management_actions(self):
        xaml = read(APP / "MainWindow.xaml")
        header = read(APP / "MainWindow.xaml.h")
        for token in (
            'x:Name="BookmarkButtonsPanel"',
            'x:Name="AddBookmarkButton"',
            'x:Name="BookmarkManagerButton"',
            'x:Name="BookmarkPanel"',
            'x:Name="BookmarkManagerBox"',
            'x:Name="BookmarkNameEdit"',
            'x:Name="BookmarkImportPathBox"',
        ):
            self.assertIn(token, xaml)
        for handler in (
            "OnAddBookmark", "OnToggleBookmarks",
            "OnBookmarkSelectionChanged", "OnRenameBookmark",
            "OnDeleteBookmark", "OnImportBookmarks",
        ):
            self.assertIn(handler, header)

    def test_owned_gui_persistence_is_in_canonical_gui_stage(self):
        checks = read(ROOT / "tools" / "winui" / "run_checks.py")
        gui = read(ROOT / "tests" / "winui" / "test_bookmark_gui.py")
        self.assertIn("test_bookmark_gui.py", checks)
        for token in (
            "OWNED_BOOKMARK_ADD_RENAME_DELETE_IMPORT",
            "OWNED_BOOKMARK_RESTART_PERSISTENCE",
            "ORIGINAL_BOOKMARK_TEST_USER_CONFIG_SHA256_IDENTICAL",
        ):
            self.assertIn(token, gui)

    def test_detached_bookmark_button_cannot_navigate(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        body = read(APP / "bookmark_features.cpp")
        start = body.index("        button.Click([weak, target")
        end = body.index("        children.Append(button);", start)
        fixture = Path(__file__).with_name("native_bookmark_button.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-bookmark-button-") as temp:
            temp = Path(temp)
            (temp / "bookmark-click.inc").write_text(body[start:end], encoding="utf-8")
            opening = body.index("bool MainWindow::OpenBookmarkFolder(")
            opening_end = body.index("void MainWindow::RefreshBookmarks()", opening)
            (temp / "bookmark-open.inc").write_text(body[opening:opening_end], encoding="utf-8")
            closing = body.index("void MainWindow::RefreshBookmarkManager(", opening_end)
            (temp / "bookmark-refresh.inc").write_text(body[opening_end:closing], encoding="utf-8")
            exe = temp / "probe.exe"
            build = subprocess.run([compiler, "-std=c++20", "-I", str(temp),
                                    str(fixture), "-o", str(exe)], capture_output=True,
                                   text=True, timeout=40)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertEqual(run.stdout.count("PASS "), 16)

if __name__ == "__main__":
    unittest.main()
