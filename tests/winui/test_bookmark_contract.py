from pathlib import Path
import shutil
import subprocess
import sys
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
    def test_file_favorites_actual_store_and_open_owner(self):
        if not shutil.which("g++"):
            self.skipTest("host C++ compiler unavailable")
        runner = Path(__file__).with_name("run_file_favorites_host.py")
        with tempfile.TemporaryDirectory(prefix="fly-file-favorites-") as tmp:
            result = subprocess.run([sys.executable, str(runner), tmp],
                                    text=True, capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("RESULT 60/60 passed", result.stdout)

    def test_file_favorites_is_explicit_and_does_not_collect_history(self):
        xaml = read(APP / "MainWindow.xaml")
        actions = read(APP / "bookmark_features.cpp")
        main = read(APP / "MainWindow.xaml.cpp")
        panel = xaml.split('x:Name="BookmarkPanel"', 1)[1].split('x:Name="RecentActivityPanel"', 1)[0]
        for event in ("OnAddFileFavorite", "OnOpenFileFavorite", "OnRemoveFileFavorite"):
            self.assertIn('Click="' + event + '"', panel)
        initialize = actions.split("void MainWindow::InitializeBookmarks()", 1)[1].split(
            "bool MainWindow::EnsureBookmarkStoreWritable()", 1)[0]
        self.assertNotIn("mFileFavorites.reload()", initialize)
        opened = actions.split("void MainWindow::OnOpenFileFavorite(", 1)[1].split(
            "void MainWindow::InitializeBookmarks()", 1)[0]
        self.assertIn("mFileFavorites.current(ticket)", opened)
        self.assertIn("CanLaunchFileFromList(context)", opened)
        self.assertIn("mFileOpen.request", opened)
        self.assertNotIn("mRecentActivity", opened)
        self.assertNotIn("DeleteFile", opened)
        for method, after in (("OnLeftTabSelectionChanged", "OnRightTabSelectionChanged"),
                              ("OnRightTabSelectionChanged", "OpenSelectedFolder"),
                              ("SuspendActiveWindowTab", "ApplyPaneSplitLayout")):
            section = main.split("void MainWindow::"+method+"(", 1)[1].split(
                "void MainWindow::"+after+"(", 1)[0]
            self.assertIn("mFileFavorites.invalidateOpen();", section)
        close = main.split("void MainWindow::PrepareForClose() noexcept", 1)[1]
        self.assertIn("mFileFavorites.close();", close)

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
            self.assertEqual(result.stdout.count("PASS "),34,result.stdout)

    def test_private_store_rejects_stale_writes_through_actual_save_method(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source = read(BASE / "bookmark_store.cpp")
        atomic = source[source.index("bool profileMatches("):source.index("bool decodeLegacy(")]
        code = source[source.index("bool Store::erase("):
                      source.index("ImportResult Store::importLegacy")]
        fixture = Path(__file__).with_name("native_bookmark_store_conflict.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-bookmark-conflict-") as tmp:
            root = Path(tmp)
            (root / "bookmark-store-atomic.inc").write_text(atomic, encoding="utf-8")
            (root / "bookmark-store-conflict.inc").write_text(code, encoding="utf-8")
            exe = root / "probe"
            build = subprocess.run([compiler, "-std=c++17", "-I", str(BASE), "-I", str(root),
                                    str(fixture), "-o", str(exe)], capture_output=True,
                                   text=True, timeout=45)
            self.assertEqual(build.returncode, 0, build.stderr)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 22, result.stdout)

    def test_bookmark_read_rejects_size_changes_on_open_handle(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=read(BASE/"bookmark_store.cpp")
        read_bytes=source[source.index("bool readBytes("):source.index("bool utf8ToWide(")]
        fixture=r"""
#include <algorithm>
#include <cstddef>
#include <string>
#include <vector>
using DWORD=unsigned long;
using HANDLE=int;
struct LARGE_INTEGER {long long QuadPart=0;};
constexpr auto FALSE=0,INVALID_HANDLE_VALUE=-1,GENERIC_READ=1,FILE_SHARE_READ=2,
  FILE_SHARE_WRITE=4,FILE_SHARE_DELETE=8,OPEN_EXISTING=16,FILE_ATTRIBUTE_NORMAL=32;
int mode=0,closes=0,reads=0,sizes=0;
HANDLE CreateFileW(const wchar_t*,int,int,void*,int,int,void*) {return mode==7?-1:11;}
bool CloseHandle(HANDLE h){if(h==11)++closes;return true;}
bool GetFileSizeEx(HANDLE h,LARGE_INTEGER* out){
    if(h!=11)return false;
    ++sizes;
    if(mode==5&&sizes>1)return false;
    out->QuadPart=mode==3?(sizes==1?0:1):
        mode==6?17:mode==1&&sizes>1?9:mode==2&&sizes>1?6:8;
    return true;
}
bool ReadFile(HANDLE h,unsigned char* data,DWORD n,DWORD* used,void*){
    if(h!=11)return false;
    ++reads;
    *used=mode==4?n-1:n;
    std::fill(data,data+*used,42);
    return true;
}
"""+read_bytes+r"""
int main(){
    int failures=0;
    for(mode=0;mode<8;++mode){
        closes=reads=sizes=0;
        std::vector<unsigned char> bytes{99};
        const bool ok=readBytes(L"owned-only",16,bytes);
        if(ok!=(mode==0)||(mode==0&&(bytes.size()!=8||bytes[0]!=42))||
           closes!=(mode==7?0:1)||reads!=(mode==3||mode==6||mode==7?0:1))
            failures|=(1<<mode);
    }
    return failures;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-bookmark-read-size-") as tmp:
            root=Path(tmp)
            unit=root/"read.cpp"
            exe=root/"read.exe"
            unit.write_text(fixture,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++17","-Wall","-Wextra","-Werror",
                                  str(unit),"-o",str(exe)],capture_output=True,text=True,timeout=35)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,f"failed snapshot cases bitmask: {result.returncode}")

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
        self.assertIn("MOVEFILE_REPLACE_EXISTING", body)
        self.assertIn("FILE_ATTRIBUTE_REPARSE_POINT", body)
        self.assertNotIn(r"APPDATA\fxfile", body)

    def test_private_profiles_share_load_and_save_budget_and_boundaries(self):
        body = read(BASE / "bookmark_store.cpp")
        self.assertIn("readBytes(path, kBookmarkFileMaxBytes, bytes)", body)
        self.assertIn(r"text.back() != L'\n'", body)
        self.assertLess(body.index("utf8.size() > kBookmarkFileMaxBytes"),
                        body.index("return writeAtomic(path, utf8,"))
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
            'x:Name="BookmarkMoveUpButton"',
            'x:Name="BookmarkMoveDownButton"',
            'AutomationProperties.Name="선택한 북마크를 한 칸 위로 이동"',
            'AutomationProperties.Name="선택한 북마크를 한 칸 아래로 이동"',
            'x:Name="BookmarkImportPathBox"',
        ):
            self.assertIn(token, xaml)
        for handler in (
            "OnAddBookmark", "OnToggleBookmarks",
            "OnBookmarkSelectionChanged", "OnRenameBookmark",
            "OnDeleteBookmark", "OnImportBookmarks",
            "OnMoveBookmarkUp", "OnMoveBookmarkDown",
        ):
            self.assertIn(handler, header)

    def test_owned_gui_persistence_is_in_canonical_gui_stage(self):
        checks = read(ROOT / "tools" / "winui" / "run_checks.py")
        gui = read(ROOT / "tests" / "winui" / "test_bookmark_gui.py")
        self.assertIn("test_bookmark_gui.py", checks)
        for token in (
            "OWNED_BOOKMARK_ADD_RENAME_DELETE_IMPORT",
            "OWNED_BOOKMARK_RESTART_PERSISTENCE",
            "OWNED_BOOKMARK_REORDER_RESTART",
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
            self.assertEqual(run.stdout.count("PASS "), 17)

if __name__ == "__main__":
    unittest.main()
