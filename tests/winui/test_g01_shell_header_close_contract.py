"""G01 owned window-tab callbacks must not invoke MainWindow after close."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
CPP=(ROOT/"app/winui/ShellHeader.xaml.cpp").read_text(encoding="utf-8")
HEADER=(ROOT/"app/winui/ShellHeader.xaml.h").read_text(encoding="utf-8")
MAIN=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")

class G01ShellHeaderCloseContract(unittest.TestCase):
    def test_disconnect_window_tab_delegates_before_xaml_timer_disposal(self):
        self.assertIn("void PrepareForClose() noexcept;",HEADER)
        self.assertIn("bool mClosing=false",HEADER)
        close=MAIN.split("void MainWindow::PrepareForClose() noexcept",1)[1].split(
            "MainWindow::~MainWindow()",1)[0]
        self.assertLess(close.index("mClosing=true;"),close.index("->PrepareForClose();"))
        self.assertLess(close.index("winrt::FlyExplorer::implementation::ShellHeader"),
                        close.index("mDetailColumnDragTimer.Stop();"))
        impl=CPP.split("void ShellHeader::PrepareForClose() noexcept",1)[1].split(
            "void ShellHeader::SetThemeCallback",1)[0]
        for literal in ("mClosing=true;","mHandler={};","mAddWindowTab={};",
                        "mActivateWindowTab={};","mCloseWindowTab={};"):
            self.assertIn(literal,impl)
        self.assertNotIn("WindowTabStrip()",impl)

    def test_queued_tab_add_close_check_close_at_dispatch_time(self):
        self.assertEqual(CPP.count("if(auto self=weak.get();self&&!self->mClosing)"),2)
        for callback in ("mAddWindowTab", "mCloseWindowTab"):
            self.assertIn("if(self->"+callback+")",CPP)
        self.assertIn("if(mClosing||mRestoringTabs)return",CPP)
        self.assertIn("if(mClosing||mRestoring)return;",CPP)
        self.assertIn("if(mClosing)return;\n mRestoringTabs=true;",CPP)
        self.assertIn("if(mClosing)return;\n mAddWindowTab=",CPP)

    def test_queued_close_resolves_original_workspace_after_indices_shift(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        close = CPP.split("void ShellHeader::OnWindowTabCloseRequested(", 1)[1].split(
            "void ShellHeader::OnThemeSelectionChanged(", 1)[0]
        wire = MAIN.split("titleHeader->SetWindowTabCallbacks(", 1)[1].split(
            "// TextBox may mark Down", 1)[0]
        signature = "std::uint64_t identity" if "std::uint64_t identity" in wire else "int index"
        close_cb = wire.rsplit("[nativeWeak](" + signature + ")", 1)[1].rsplit("});", 1)[0]
        code = r"""
#include <algorithm>
#include <cstdint>
#include <functional>
#include <iostream>
#include <iterator>
#include <optional>
#include <vector>
using std::size_t;
namespace Microsoft::UI::Dispatching {enum class DispatcherQueuePriority{Low};}
namespace winrt {template<class T> T unbox_value(std::uint64_t value){return static_cast<T>(value);}}
struct TabViewItem {
 std::uint64_t id=0;
 bool member=true;
 explicit operator bool() const{return member;}
 auto Tag()const{return id;}
 template<class T>T try_as()const{return {id};}
 bool operator==(const TabViewItem&) const=default;
};
struct Items {
 std::vector<TabViewItem> entries;
 auto Size()const{return entries.size();}
 TabViewItem GetAt(unsigned i)const{return entries.at(i);}
};
struct TabView {Items items;auto const& TabItems()const{return items;}};
struct TabViewTabCloseRequestedEventArgs {TabViewItem item;auto Tab()const{return item;}};
struct ShellHeader {
 bool mClosing=false,mRestoringTabs=false;
 std::function<void(""" + signature + r""")> mCloseWindowTab;
 std::vector<std::function<void()>> tasks;
 struct Weak{ShellHeader* self;auto get() const{return self;}};
 auto get_weak(){return Weak{this};}
 auto& DispatcherQueue(){return *this;}
 void TryEnqueue(Microsoft::UI::Dispatching::DispatcherQueuePriority,std::function<void()> call){
  tasks.push_back(std::move(call));
 }
 void OnWindowTabCloseRequested(TabView const&,TabViewTabCloseRequestedEventArgs const&);
};
void ShellHeader::OnWindowTabCloseRequested(""" + close + r"""
struct Parent {
 bool mClosing=false;
 struct Workspace {
  struct State{std::uint64_t identity;};
  std::vector<State> tabs{{11},{22},{33}};
  auto count()const{return tabs.size();}
  auto const& states()const{return tabs;}
 } mWorkspace;
 std::vector<std::uint64_t> closed;
 int whole=0,prepared=0;
 void PrepareXamlForClose(){++prepared;}
 void Close(){++whole;}
 void CloseWindowTab(std::size_t index){
  if(index>=mWorkspace.tabs.size())return;
  closed.push_back(mWorkspace.tabs[index].identity);
  mWorkspace.tabs.erase(mWorkspace.tabs.begin()+index);
 }
 auto callback(){
  struct Weak{Parent* self;auto get()const{return self;}} nativeWeak{this};
  return [nativeWeak](""" + signature + ")" + close_cb + r"""};
 }
};
int main(){
 int failed=0;
 auto check=[&](bool ok,const char* name){if(!ok){std::cerr<<name<<'\n';++failed;}};
 TabView view{{{{11},{22},{33}}}};
 Parent doubleTap;ShellHeader a;
 a.mCloseWindowTab=doubleTap.callback();
 a.OnWindowTabCloseRequested(view,{{22}});a.OnWindowTabCloseRequested(view,{{22}});
 for(auto& task:a.tasks)task();
 check(doubleTap.closed==std::vector<std::uint64_t>{22},"duplicate closes wrong adjacent tab");
 Parent shifted;ShellHeader b;
 b.mCloseWindowTab=shifted.callback();
 b.OnWindowTabCloseRequested(view,{{33}});
 shifted.CloseWindowTab(0);
 for(auto& task:b.tasks)task();
 check(shifted.closed==std::vector<std::uint64_t>{11,33},"shift loses intended surviving tab");
 Parent remaining;ShellHeader c;
 c.mCloseWindowTab=remaining.callback();
 c.OnWindowTabCloseRequested(view,{{11}});
 remaining.CloseWindowTab(0);remaining.CloseWindowTab(0);
 for(auto& task:c.tasks)task();
 check(remaining.whole==0&&remaining.prepared==0,"obsolete close shuts last unrelated tab");
 Parent last;ShellHeader d;
 last.mWorkspace.tabs={{11}};
 d.mCloseWindowTab=last.callback();
 d.OnWindowTabCloseRequested(view,{{11}});
 for(auto& task:d.tasks)task();
 check(last.whole==1&&last.prepared==1,"live last tab must still close window");
 Parent foreign;ShellHeader e;
 e.mCloseWindowTab=foreign.callback();
 e.OnWindowTabCloseRequested(view,{{99}});
 check(e.tasks.empty(),"nonmember tab should not enqueue");
 TabView withInitial{{{{0},{11}}}};
 Parent initial;ShellHeader f;
 initial.mWorkspace.tabs={{0},{11}};
 f.mCloseWindowTab=initial.callback();
 f.OnWindowTabCloseRequested(withInitial,{{0}});
 for(auto& task:f.tasks)task();
 check(initial.closed==std::vector<std::uint64_t>{0}&&initial.whole==0,
       "valid initial workspace with identity zero must close without closing its neighbor");
 TabView onlyInitial{{{{0}}}};
 Parent initialLast;ShellHeader g;
 initialLast.mWorkspace.tabs={{0}};
 g.mCloseWindowTab=initialLast.callback();
 g.OnWindowTabCloseRequested(onlyInitial,{{0,false}});
 check(g.tasks.empty(),"null tab cannot masquerade as initial workspace");
 g.OnWindowTabCloseRequested(onlyInitial,{{0}});
 for(auto& task:g.tasks)task();
 check(initialLast.whole==1&&initialLast.prepared==1,"live initial workspace can close the window");
 return failed!=0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-owned-window-close-") as folder:
            root = Path(folder)
            unit, binary = root / "close.cpp", root / "close.exe"
            unit.write_text(code, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-Wno-error=misleading-indentation",
                                    str(unit), "-o", str(binary)], capture_output=True, text=True, timeout=45)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_close_does_not_invoke_window_tab_callbacks(self):
        impl=CPP.split("void ShellHeader::PrepareForClose() noexcept",1)[1].split(
            "void ShellHeader::SetThemeCallback",1)[0]
        for forbidden in ("mActivateWindowTab(", "mCloseWindowTab(",
                          "mAddWindowTab(", "WindowTabStrip()"):
            self.assertNotIn(forbidden,impl)

if __name__=="__main__":
    unittest.main()
