"""Execute the search-location command with a synthetic navigation slot."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class LocateDuringNavigation(unittest.TestCase):
    def test_locate_keeps_the_active_navigation_and_can_retry(self):
        cc = shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        src = (ROOT / "app/winui/m19_features.cpp").read_text(encoding="utf-8")
        a = src.index("void MainWindow::OnLocateSearchMatch(")
        b = src.index("void MainWindow::OnSelectSearchRecent(", a)
        function = src[a:b]
        a = function.index("    std::wstring containingFolder;")
        b = function.index("    // QueuePath", a)
        # Replace only Windows lexical path parsing, not the action's routing.
        function = function[:a] + '    std::wstring containingFolder=L"owned";\n' + function[b:]
        host = r"""
#include <string>
#include <vector>
#include <array>
#include <cstdint>
#include <iostream>
struct IInspectable{};
struct RoutedEventArgs{};
struct Control{void Text(wchar_t const*){}void IsEnabled(bool){}};
struct MainWindow {
 struct Operations {bool busy() const{return false;}int pendingConfirmationToken()const{return 0;}} mFileOperations;
 struct Context{int side=0;std::size_t tab=0;std::uint64_t route=5;} mSearchResultContext;
 struct Reveal{std::wstring target,folder;bool exactTarget=false;std::uint64_t route=0,navigationRequest=0;std::size_t tab=0;void clear(){*this={};}};
 struct List{Reveal fileCommandReveal;};
 struct Pane {std::vector<std::uint64_t> pending{0};std::size_t active=0;};
 struct Window {struct Model{std::array<Pane,2> panes;} model;std::array<List,2> fileLists;} window;
 Window& ActiveWindowTab(){return window;}
 int queued=0,closed=0;
 std::wstring selection=L"synthetic";
 bool accepted=true;
 std::wstring SelectedSearchMatchPath(){return selection;}
 Control StatusText(){return {};}
 Control SearchLocateButton(){return {};}
 std::uint64_t QueuePath(int side,std::wstring const&,bool){++queued;return accepted&&side>=0?42:0;}
 void CloseSearchPanel(){++closed;}
 void OnLocateSearchMatch(IInspectable const&,RoutedEventArgs const&);
};
""" + function + r"""
int main(){
 MainWindow w;
 auto check=[](bool ok,const char* stage){if(!ok)std::cout<<"FAIL "<<stage<<'\n';return !ok;};
 int fails=0;
 w.window.model.panes[0].pending[0]=8;
 w.OnLocateSearchMatch({},{});
 fails+=check(w.queued==0&&w.closed==0&&w.window.fileLists[0].fileCommandReveal.navigationRequest==0,"existing request remains live");
 w.window.model.panes[0].pending[0]=0;
 w.window.model.panes[1].pending[0]=17;
 w.OnLocateSearchMatch({},{});
 fails+=check(w.queued==1&&w.closed==1&&w.window.fileLists[0].fileCommandReveal.navigationRequest==42,"after settle retry works despite other pane busy");
 MainWindow noSelection;
 noSelection.selection.clear();
 noSelection.OnLocateSearchMatch({},{});
 fails+=check(noSelection.queued==0&&noSelection.closed==0,"empty selection");
 MainWindow refused;
 refused.accepted=false;
 refused.OnLocateSearchMatch({},{});
 fails+=check(refused.queued==1&&refused.closed==0,"refused request leaves results open");
 return fails?1:0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            unit = Path(tmp) / "main.cpp"
            exe = Path(tmp) / "check"
            unit.write_text(host, encoding="utf-8")
            build = subprocess.run([cc, "-std=c++17", str(unit), "-o", str(exe)],
                                   capture_output=True, text=True, timeout=30)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
