"""PX10: delayed WinUI selection events may not activate stale pane rows.

Source contracts and C++ doubles do not replace interactive GUI acceptance.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]

def read(relative):
    return (ROOT/relative).read_text(encoding="utf-8-sig")


class Px10SelectionOwnerContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        main=read("app/winui/MainWindow.xaml.cpp")
        cls.handler=main.split(
            "void MainWindow::OnFileSelectionChanged(",1)[1].split(
            "void MainWindow::OnFileSelectionKeyUp(",1)[0]
        cls.fill=main.split(
            "void MainWindow::FillFiles(int side)",1)[1].split(
            "std::wstring MainWindow::WindowTabLabel(",1)[0]

    def test_restore_captures_only_live_selected_rows_with_numeric_tags(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        start=self.fill.index("        if(sameRenderedFolder&&!revealAfterRefresh)")
        end=self.fill.index("        view.Items().Clear();",start)
        fixture=Path(__file__).with_name("native_selection_restoration_rows.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-selection-restore-") as tmp:
            root=Path(tmp)
            (root/"selection-restoration.inc").write_text(self.fill[start:end],encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),
                                   "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),9)

    def test_delayed_selection_must_match_active_workspace_and_route(self):
        h=self.handler
        for guard in (
            "if(mClosing)return;",
            "if(mPopulatingFileLists)return;",
            "visible.visibleRoute!=pane.routeIds[pane.active]",
            "visible.visibleTab!=pane.active",
            "ownedPresentation=view.Tag()&&",
            "winrt::unbox_value<std::uint64_t>(view.Tag())==",
            "ActiveWindowTab().identity;",
            "if(!ownedPresentation)return;",
        ):
            self.assertIn(guard,h)
        self.assertLess(h.index("if(!ownedPresentation)return;"),
                        h.index("for(auto const& candidate:view.SelectedItems())"))
        self.assertLess(h.index("if(!ownedPresentation)return;"),
                        h.index("ActivatePane(side);"))

    def test_tapped_row_activates_only_its_live_file_list(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        row=self.fill.split("row.Tapped(",1)[1].split("row.KeyDown(",1)[0]
        body=row[row.index("if(auto ui=weak.get())"):row.rindex("});")]
        fixture=r"""
#include <cassert>
#include <cstdint>
#include <string>
#include <vector>

namespace winrt {
template<class T> T unbox_value(std::uint64_t value){ return value; }
}
struct Row {
    int id=1;
    int Tag() const { return id; }
    explicit operator bool() const { return true; }
};
struct Sender {
    int id=1;
    template<class T> T try_as() const { return T{id}; }
};
using ListViewItem=Row;
struct View {
    std::uint64_t identity=7;
    int member=1;
    std::uint64_t Tag() const { return identity; }
    const View& Items() const { return *this; }
    bool IndexOf(Sender const& item,std::uint32_t&) const { return item.id==member; }
};
struct Folder { std::wstring parsingName=L"owned"; const Folder& snapshot() const { return *this; } };
struct Pane {
    std::size_t active=0;
    std::vector<Folder> tabs{{}};
    std::vector<std::uint64_t> routeIds{5},pending{0};
};
struct ListState { std::uint64_t visibleRoute=5; std::size_t visibleTab=0; std::wstring renderedFolder=L"owned"; };
struct Model { int activePane=0; bool split=true; Pane panes[2]; };
struct Tab { std::uint64_t identity=7; Model model; ListState fileLists[2]; };
struct Window {
    bool mClosing=false,mPopulatingFileLists=false,accept=true;
    int calls=0,updates=0;
    Tab window;
    View view;
    const Tab& ActiveWindowTab() const { return window; }
    View LeftFiles() const { return view; }
    View RightFiles() const { return view; }
    void ActivatePane(int side) { ++calls; if(accept)window.model.activePane=side; }
    void QueueSelectionPresentationUpdate() { ++updates; }
    void tap(int side, [[maybe_unused]] Sender sender) {
        struct Weak { Window* p; Window* get() const { return p; } } weak{this};
""" + body + r"""
    }
};
int main() {
    auto check=[](auto setup,int side,int source,int calls,int updates){
        Window w;
        setup(w);
        w.tap(side,Sender{source});
        assert(w.calls==calls && w.updates==updates);
    };
    check([](auto&){},0,1,0,1); // Live row in active pane.
    check([](auto&){},1,1,1,1); // Live row activates other pane.
    check([](auto& w){w.view.member=2;},1,1,0,0); // Replaced row.
    check([](auto& w){w.window.model.split=false;},1,1,0,0);
    check([](auto& w){w.mClosing=true;},1,1,0,0);
    check([](auto& w){w.mPopulatingFileLists=true;},1,1,0,0);
    check([](auto& w){w.window.fileLists[1].visibleRoute=6;},1,1,0,0);
    check([](auto& w){w.window.fileLists[1].renderedFolder=L"old";},1,1,0,0);
    check([](auto& w){w.view.identity=6;},1,1,0,0);
    check([](auto& w){w.window.model.panes[1].pending[0]=2;},1,1,0,0);
    check([](auto& w){w.view.member=0;},1,0,0,0); // Untagged heading.
    check([](auto& w){w.accept=false;},1,1,1,0);
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-row-tapped-") as tmp:
            root=Path(tmp)
            src,exe=root/"probe.cpp",root/"probe.exe"
            src.write_text(fixture,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++20",str(src),"-o",str(exe)],
                                 text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],cwd=root,text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_list_tap_does_not_bypass_row_ownership(self):
        main=read("app/winui/MainWindow.xaml.cpp")
        block=main.split("void MainWindow::OnLeftPaneTapped(",1)[1].split(
            "bool MainWindow::FileListOwnsShortcutInput(",1)[0]
        for token in ("ActivatePaneFromListTap(0,sender,args);",
                      "ActivatePaneFromListTap(1,sender,args);",
                      "args.OriginalSource()", "node!=view", "view.Items().IndexOf(row,index)",
                      "shown.visibleRoute!=pane.routeIds[tab]", "if(side==1&&!window.model.split)return;"):
            self.assertIn(token,block)
        self.assertLess(block.index("view.Items().IndexOf(row,index)"),
                        block.index("ActivatePane(side);"))

    def test_list_tap_scope_on_synthetic_visual_tree(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main=read("app/winui/MainWindow.xaml.cpp")
        start=main.index("    void MainWindow::ActivatePaneFromListTap(")
        end=main.index("    bool MainWindow::FileListOwnsShortcutInput(",start)
        unit=r"""
#include <array>
#include <cassert>
#include <cstdint>
#include <string>
namespace winrt { template<class T> T unbox_value(unsigned value){return value;} }
struct Node { int kind{}; Node* parent=nullptr; Node* member=nullptr; unsigned tag=5; };
template<int Kind=0> struct Ref {
    static constexpr int kind=Kind;
    Node* node{};
    explicit operator bool() const {return node!=nullptr;}
    template<int K> bool operator==(Ref<K> other) const {return node==other.node;}
    template<class T> T try_as() const {
        return T{node && (!T::kind || node->kind==T::kind) ? node : nullptr};
    }
    unsigned Tag() const {return node->tag;}
    Ref Items() const {return *this;}
    template<int K> bool IndexOf(Ref<K> item,std::uint32_t&) const {
        return node->member==item.node;
    }
};
using DependencyObject=Ref<>;
using IInspectable=DependencyObject;
using ListView=Ref<1>;
using ListViewItem=Ref<2>;
namespace Microsoft::UI::Xaml::Media {
struct VisualTreeHelper {
    static DependencyObject GetParent(DependencyObject item){return {item.node->parent};}
};
}
namespace Input {
struct TappedRoutedEventArgs {
    Node* origin{};
    bool handled{};
    bool Handled() const {return handled;}
    IInspectable OriginalSource() const {return {origin};}
};
}
struct Folder { std::wstring parsingName=L"folder"; const Folder& snapshot() const {return *this;} };
struct Pane {
    unsigned active{};
    std::array<Folder,1> tabs{};
    std::array<unsigned,1> pending{0},routeIds{1};
};
struct ViewState { unsigned visibleRoute=1,visibleTab=0;std::wstring renderedFolder=L"folder"; };
struct Model { int activePane=0;bool split=true;Pane panes[2]; };
struct Window { unsigned identity=5;Model model;ViewState fileLists[2]; };
struct MainWindow {
    bool mClosing=false,mPopulatingFileLists=false;
    int activated=0,refreshes=0;
    Window window;
    Node left{1},right{1},row{2,&right},itemChild{0,&row},blank{0,&right},
        heading{2,&right,nullptr,0},stale{2,&right},foreign{1,&right},
        nested{0,&foreign},detached{0};
    MainWindow(){right.member=&row;}
    const Window& ActiveWindowTab() const {return window;}
    ListView LeftFiles(){return {&left};}
    ListView RightFiles(){return {&right};}
    void ActivatePane(int side){++activated;window.model.activePane=side;}
    void QueueSelectionPresentationUpdate(){++refreshes;}
    void ActivatePaneFromListTap(int,IInspectable const&,Input::TappedRoutedEventArgs const&);
};
""" + main[start:end] + r"""
int main(){
    auto check=[](auto source,auto setup,int calls){
        MainWindow w;
        setup(w);
        w.ActivatePaneFromListTap(1,{&w.right},{source(w)});
        assert(w.activated==calls && w.refreshes==calls);
    };
    auto none=[](auto&){};
    auto row=[](auto& w){return &w.itemChild;};
    check(row,none,1);
    check([](auto& w){return &w.blank;},none,1);
    check([](auto& w){return &w.right;},none,1);
    check([](auto& w){return &w.heading;},[](auto& w){w.right.member=&w.heading;},1);
    check([](auto& w){return &w.stale;},none,0);
    check([](auto& w){return &w.detached;},none,0);
    check([](auto& w){return &w.nested;},none,0);
    check(row,[](auto& w){w.right.tag=6;},0);
    check(row,[](auto& w){w.window.model.split=false;},0);
    check(row,[](auto& w){w.mClosing=true;},0);
    check(row,[](auto& w){w.window.model.panes[1].pending[0]=2;},0);
    MainWindow wrong;
    wrong.ActivatePaneFromListTap(1,{&wrong.left},{&wrong.itemChild});
    assert(wrong.activated==0 && wrong.refreshes==0);
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-list-tapped-") as directory:
            temp=Path(directory)
            fixture,exe=temp/"probe.cpp",temp/"probe.exe"
            fixture.write_text(unit,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++20",str(fixture),"-o",str(exe)],
                                 text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],cwd=temp,text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_only_a_current_rendered_file_can_activate_other_pane(self):
        h=self.handler
        self.assertIn("for(auto const& candidate:args.AddedItems())",h)
        self.assertIn("if(!row||!row.Tag())continue;",h)
        self.assertIn("view.Items().IndexOf(candidate,currentIndex)",h)
        self.assertLess(h.index("view.Items().IndexOf(candidate,currentIndex)"),
                        h.index("if(newlySelectedFile&&"))
        self.assertIn("if(newlySelectedFile&&ActiveWindowTab().model.activePane!=side)",h)
        # Group headings (without a file Tag) remain excluded.
        self.assertIn("if(row&&!row.Tag())nonFiles.push_back(candidate);",h)

    def test_rebuilt_selection_still_restores_identity_not_row_index(self):
        fill=self.fill
        for token in (
            "state.renderedFolder==snapshot.parsingName",
            "sameWindowTab=winrt::unbox_value<std::uint64_t>(view.Tag())",
            "for(auto const& old:view.SelectedItems())",
            "selected.push_back(renderedState.renderedPaths[position]);",
            "std::find(selected.begin(),selected.end(),itemParsing)",
            "view.SelectedItems().Append(row);",
            "view.Tag(winrt::box_value(ActiveWindowTab().identity));",
        ):
            self.assertIn(token,fill)
        self.assertLess(fill.index("mPopulatingFileLists=true;"),
                        fill.index("view.Items().Clear();"))
        self.assertLess(fill.index("view.Items().Clear();"),
                        fill.index("mPopulatingFileLists=false;"))

    def test_active_rebuild_updates_only_reduced_selection_presentation(self):
        fill=self.fill
        before="const auto previousSelectionCount=view.SelectedItems().Size();"
        self.assertLess(fill.index(before),fill.index("view.Items().Clear();"))
        tail=fill.split("mPopulatingFileLists=false;",1)[1]
        guard="if(!mClosing&&side==ActiveWindowTab().model.activePane&&"
        self.assertIn(guard,tail)
        self.assertLess(tail.index(guard),tail.index("retainedSelectionCount<previousSelectionCount"))
        self.assertLess(tail.index("retainedSelectionCount<previousSelectionCount"),
                        tail.index("UpdateFooterSummary();"))
        self.assertIn("if(retainedSelectionCount<=1)QueueTextPreview();",tail)


    def test_active_rebuild_publishes_reduced_selection_count(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        before = self.fill.split("auto view=side==0?LeftFiles():RightFiles();", 1)[1]
        capture = before.split("const auto& pane=", 1)[0]
        rebuild = self.fill.split("mPopulatingFileLists=false;", 1)[1].rsplit("    }", 1)[0]
        source = r'''
#include <iostream>
struct View {
    unsigned count;
    View const& SelectedItems() const { return *this; }
    unsigned Size() const { return count; }
};
struct Tab { struct Model { int activePane; } model; };
bool exercise(unsigned initial, unsigned retained, int side, bool closing,
              unsigned summary, bool preview, char const* description) {
    View view{initial};
    bool mClosing=closing, previewQueued=false;
    Tab tab{{0}};
    auto ActiveWindowTab=[&]() { return tab; };
    unsigned displayed=initial;
    auto UpdateFooterSummary=[&]() { displayed=view.Size(); };
    auto QueueTextPreview=[&]() { previewQueued=true; };
''' + capture + "    view.count=retained;\n" + rebuild + r'''
    if (displayed!=summary || previewQueued!=preview) {
        std::cerr << description << '\n';
        return false;
    }
    return true;
}
int main() {
    bool ok=true;
    ok &= exercise(2,1,0,false,1,true,"single surviving row did not get preview");
    ok &= exercise(3,2,0,false,2,false,"multiple surviving rows requested preview");
    ok &= exercise(1,1,0,false,1,false,"unchanged single row requested preview");
    ok &= exercise(2,0,0,false,0,true,"full loss did not clear the count and preview");
    ok &= exercise(2,2,0,false,2,false,"preserved selection changed");
    ok &= exercise(0,0,0,false,0,false,"empty rebuild queued work");
    ok &= exercise(2,1,1,false,2,false,"inactive pane rewrote active summary");
    ok &= exercise(2,0,0,true,2,false,"closing window painted stale state");
    return ok ? 0 : 1;
}
'''
        with tempfile.TemporaryDirectory(prefix="fly-selection-summary-") as folder:
            temp = Path(folder)
            unit = temp/"summary.cpp"
            exe = temp/"summary.exe"
            unit.write_text(source, encoding="utf-8")
            cc = subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",
                                 str(unit),"-o",str(exe)],
                                text=True,capture_output=True,timeout=45)
            self.assertEqual(cc.returncode,0,cc.stderr)
            result = subprocess.run([str(exe)],text=True,capture_output=True,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_selection_presentation_stops_when_window_closes(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        window = read("app/winui/MainWindow.xaml.cpp")
        queue = window.split("void MainWindow::QueueSelectionPresentationUpdate()", 1)[1].split(
            "void MainWindow::OnFileSelectionChanged(", 1)[0]
        event = self.handler.split("    {", 1)[1].split("        auto view=", 1)[0]
        source = r"""
#include <functional>
#include <iostream>
#include <utility>
struct Window {
 bool mClosing=false, mPopulatingFileLists=false, expired=false;
 int chrome=0, footer=0, enters=0, posts=0;
 std::function<void()> callback;
 struct Weak { Window& window; Window* get() const { return window.expired?nullptr:&window; } };
 Weak get_weak(){return {*this};}
 Window& DispatcherQueue(){return *this;}
 void TryEnqueue(std::function<void()> call){++posts;callback=std::move(call);}
 void UpdateSelectionChrome(){++chrome;}
 void UpdateFooterSummary(){++footer;}
 void QueueSelectionPresentationUpdate()
""" + queue + "void selectionEvent(){\n" + event + r"""
 ++enters;
 }
 void flush(){if(callback)callback();}
};
int main(){
 int failures=0;
 auto check=[&](bool valid,const char* name){
  if(!valid){std::cerr<<name<<'\n';++failures;}
 };
 Window live;live.selectionEvent();live.QueueSelectionPresentationUpdate();live.flush();
 check(live.chrome==1&&live.footer==1&&live.posts==1&&live.enters==1,"live selection and refresh");
 Window pending;pending.QueueSelectionPresentationUpdate();pending.mClosing=true;pending.flush();
 check(pending.chrome==0&&pending.footer==0,"callback drained after close rendered stale selection");
 Window closed;closed.mClosing=true;closed.QueueSelectionPresentationUpdate();closed.flush();
 check(closed.posts==0&&closed.chrome==0&&closed.footer==0,"closed window still queued refresh");
 closed.selectionEvent();
 check(closed.enters==0,"late SelectionChanged entered a closed window");
 Window populating;populating.mPopulatingFileLists=true;populating.selectionEvent();
 check(populating.enters==0,"populate must still mute reentrant SelectionChanged");
 Window expired;expired.QueueSelectionPresentationUpdate();expired.expired=true;expired.flush();
 check(expired.chrome==0&&expired.footer==0,"weak owner check lost");
 return failures!=0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-selection-close-") as tmp:
            path = Path(tmp)
            unit, binary = path / "close.cpp", path / "close.exe"
            unit.write_text(source, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                                    str(unit), "-o", str(binary)], capture_output=True, text=True, timeout=40)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_selection_activation_publishes_preview_only_once(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        window = read("app/winui/MainWindow.xaml.cpp")
        act = window.split("void MainWindow::ActivatePane(int side)", 1)[1].split(
            "void MainWindow::UpdateActivePaneChrome()", 1)[0]
        published = "UpdateSelectionChrome();" + act.rsplit("UpdateSelectionChrome();", 1)[1].split("Title(", 1)[0]
        published += "QueueTextPreview();"
        self.assertEqual(act.count("QueueTextPreview();"), 1)
        event = "if(newlySelectedFile&&" + self.handler.split(
            "if(newlySelectedFile&&", 1)[1]
        code = r"""
#include <iostream>
struct Window {
 struct Tab{struct Model{int activePane=0;} model;} tab;
 int chrome=0,footer=0,preview=0;
 bool accepted=true;
 auto& ActiveWindowTab(){return tab;}
 void UpdateSelectionChrome(){++chrome;}
 void UpdateFooterSummary(){++footer;}
 void QueueTextPreview(){++preview;}
 void ActivatePane(int side){
  if(!accepted)return;
  tab.model.activePane=side;
""" + published + r"""
 }
 void event(int side,bool newlySelectedFile){
""" + event + r"""
};
int main(){
 int errors=0;
 auto check=[&](bool ok,const char* name){if(!ok){std::cerr<<name<<'\n';++errors;}};
 Window switched; switched.event(1,true);
 check(switched.tab.model.activePane==1&&switched.preview==1&&switched.chrome==1&&switched.footer==1,
       "pane activation requested preview or summary more than once");
 Window declined; declined.accepted=false; declined.event(1,true);
 check(declined.tab.model.activePane==0&&declined.preview==0&&declined.chrome==1&&declined.footer==0,
       "declined activation still keeps selection chrome current");
 Window same; same.event(0,true);
 check(same.preview==1&&same.chrome==1&&same.footer==1,"live active pane still refreshes");
 Window inactive; inactive.event(1,false);
 check(inactive.preview==0&&inactive.chrome==1&&inactive.footer==0,"background clear cannot preview");
 return errors!=0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-selection-activation-") as temp:
            root=Path(temp)
            unit, binary=root/"event.cpp", root/"event.exe"
            unit.write_text(code,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",str(unit),"-o",str(binary)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(binary)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_late_added_item_must_still_be_selected(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        start = self.handler.index("        bool newlySelectedFile=false;")
        end = self.handler.index("        UpdateSelectionChrome();", start)
        fixture = Path(__file__).with_name("native_px10_selection_focus.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-selection-owner-") as tmp:
            folder = Path(tmp)
            (folder / "selection-focus.inc").write_text(self.handler[start:end], encoding="utf-8")
            exe = folder / "probe.exe"
            build = subprocess.run([compiler, "-std=c++20", "-I", str(folder), str(fixture),
                                    "-o", str(exe)], capture_output=True, text=True, timeout=40)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertEqual(run.stdout.count("PASS "), 7)


if __name__=="__main__":
    unittest.main()
