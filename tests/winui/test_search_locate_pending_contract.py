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
enum class Visibility {Visible,Collapsed};
struct Control{int* calls;bool enabled=true;
 void Text(wchar_t const*){++*calls;}
 bool IsEnabled()const{return enabled;}
 void IsEnabled(bool){++*calls;}
};
struct Panel {bool visible;auto Visibility() const -> ::Visibility {
 return visible?::Visibility::Visible : ::Visibility::Collapsed;}};
struct SearchController {template<class T> static bool sameContext(T const& a,T const& b){
 return a.side==b.side&&a.tab==b.tab&&a.route==b.route;
}};
struct MainWindow {
 struct Operations {bool working=false;bool busy() const{return working;}int pendingConfirmationToken()const{return 0;}} mFileOperations;
 struct Context{int side=0;std::size_t tab=0;std::uint64_t route=5;} mSearchResultContext;
 struct Reveal{std::wstring target,folder;bool exactTarget=false;std::uint64_t route=0,navigationRequest=0;std::size_t tab=0;void clear(){*this={};}};
 struct List{Reveal fileCommandReveal;};
 struct Pane {std::vector<std::uint64_t> pending{0};std::size_t active=0;};
 struct Window {struct Model{std::array<Pane,2> panes;} model;std::array<List,2> fileLists;} window;
 Window& ActiveWindowTab(){return window;}
 int queued=0,closed=0,notice=0;
 bool mClosing=false,panelVisible=true,locateEnabled=true;
 Context current;
 Context SearchContext()const{return current;}
 Panel SearchPanel(){return {panelVisible};}
 std::wstring selection=L"synthetic";
 bool accepted=true;
 std::wstring SelectedSearchMatchPath(){return selection;}
 Control StatusText(){return {&notice};}
 Control SearchLocateButton(){return {&notice,locateEnabled};}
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
 fails+=check(noSelection.queued==0&&noSelection.closed==0&&noSelection.notice==0,"empty selection leaves current notice intact");
 MainWindow disabled;
 disabled.locateEnabled=false;
 disabled.OnLocateSearchMatch({},{});
 fails+=check(disabled.queued==0&&disabled.notice==0,"disabled locate does not queue a stale click");
 MainWindow staleBusy;
 staleBusy.selection.clear();
 staleBusy.mFileOperations.working=true;
 staleBusy.OnLocateSearchMatch({},{});
 fails+=check(staleBusy.notice==0&&staleBusy.queued==0,"empty stale click cannot replace the busy notice");
 MainWindow liveBusy;
 liveBusy.mFileOperations.working=true;
 liveBusy.OnLocateSearchMatch({},{});
 fails+=check(liveBusy.notice==1&&liveBusy.queued==0,"real selection keeps the file-operation warning");
 MainWindow refused;
 refused.accepted=false;
 refused.OnLocateSearchMatch({},{});
 fails+=check(refused.queued==1&&refused.closed==0,"refused request leaves results open");
 MainWindow staleTab;
 staleTab.current.tab=1;
 staleTab.selection.clear();
 staleTab.OnLocateSearchMatch({},{});
 fails+=check(staleTab.notice==0&&staleTab.queued==0,"stale tab has no new notice");
 MainWindow hiddenPanel;
 hiddenPanel.panelVisible=false;
 hiddenPanel.selection.clear();
 hiddenPanel.OnLocateSearchMatch({},{});
 fails+=check(hiddenPanel.notice==0&&hiddenPanel.queued==0,"closed panel has no new notice");
 MainWindow closing;
 closing.mClosing=true;
 closing.selection.clear();
 closing.OnLocateSearchMatch({},{});
 fails+=check(closing.notice==0&&closing.queued==0,"closing window has no new notice");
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
