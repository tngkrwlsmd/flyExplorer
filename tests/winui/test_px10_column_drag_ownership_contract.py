"""PX10 exact workspace/pane/PanTab ownership of Details resize drags.

Source-only, deliberately does not claim native build or pointer GUI acceptance.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2] / "app" / "winui"


def read(name):
    return (ROOT / name).read_text(encoding="utf-8-sig")


class DetailColumnDragOwnershipContracts(unittest.TestCase):
    def test_press_records_originating_window_and_folder_tab(self):
        source = read("MainWindow.xaml.cpp")
        header = read("MainWindow.xaml.h")
        press = source.split(
            "void MainWindow::OnDetailColumnResizePointerPressed(", 1
        )[1].split("void MainWindow::ApplyDetailColumnPointerPosition()", 1)[0]
        self.assertIn("std::uint64_t mDetailColumnPointerWindowIdentity=0;", header)
        self.assertIn("std::size_t mDetailColumnPointerPaneTab=0;", header)
        self.assertIn(
            "mDetailColumnPointerWindowIdentity=ActiveWindowTab().identity;", press
        )
        self.assertIn("mDetailColumnPointerPaneTab=pane.active;", press)
        self.assertIn("mDetailColumnPointerRoute=pane.routeIds[pane.active];", press)
        self.assertLess(press.index("pane.active>=pane.routeIds.size()"),
                        press.index("mDetailColumnPointerRoute="))
        self.assertLess(
            press.index("mDetailColumnPointerWindowIdentity="),
            press.index("mDetailColumnPointerDrag=true;"),
        )
        self.assertLess(
            press.index("mDetailColumnPointerId=args.Pointer().PointerId();"),
            press.index("mDetailColumnPointerDrag=true;"),
        )
        # The established 16ms timer and explicit release-tail flush remain.
        self.assertIn("std::chrono::milliseconds(16)", press)
        self.assertIn("ui->ApplyDetailColumnPointerPosition();", press)

    def test_invalid_context_is_canceled_before_any_width_mutation(self):
        source = read("MainWindow.xaml.cpp")
        body = source.split(
            "void MainWindow::ApplyDetailColumnPointerPosition()", 1
        )[1].split("void MainWindow::OnDetailColumnResizePointerMoved(", 1)[0]
        for predicate in (
            "if(mClosing||",
            "mDetailColumnPointerSide<0||mDetailColumnPointerSide>1",
            "mDetailColumnPointerColumn<0||mDetailColumnPointerColumn>2",
            "ActiveWindowTab().identity!=mDetailColumnPointerWindowIdentity",
            "ActiveWindowTab().model.activePane!=mDetailColumnPointerSide",
            "ActiveWindowTab().model.panes[mDetailColumnPointerSide].active!=",
            "mDetailColumnPointerPaneTab",
            "ActiveWindowTab().fileLists[mDetailColumnPointerSide].viewMode!=",
            "FileViewMode::Details",
            "DetailLayoutProfile(mDetailColumnPointerSide)<",
            "mDetailColumnPointerColumn==0?2:",
            "mDetailColumnPointerColumn==1?3:1",
        ):
            self.assertIn(predicate, body)
        for canceled in (
            "mDetailColumnPointerDrag=false;",
            "mDetailColumnPointerSide=-1;",
            "mDetailColumnPointerColumn=-1;",
            "mDetailColumnDragTimer.Stop();",
        ):
            self.assertIn(canceled, body)
        write_guard = body.split("POINT next{};", 1)[0]
        self.assertLess(write_guard.index("mDetailColumnPointerPaneTab||"),
                        write_guard.index("DetailLayoutProfile(mDetailColumnPointerSide)<"))
        self.assertLess(write_guard.index("DetailLayoutProfile(mDetailColumnPointerSide)<"),
                        write_guard.index("mDetailColumnPointerDrag=false;"))
        self.assertLess(body.index("POINT next{};"),
                        body.index("auto& state=ActiveWindowTab().fileLists["))
        for prior_limit in (
            "state.nameColumnWidth+delta,120.0,360.0",
            "state.typeColumnWidth+delta,96.0,320.0",
            "state.sizeColumnWidth+delta,64.0,180.0",
        ):
            self.assertIn(prior_limit, body)

    def test_only_the_primary_mouse_press_reaches_column_hit_testing(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        code=read("MainWindow.xaml.cpp")
        start=code.index("    void MainWindow::OnDetailColumnResizePointerPressed(")
        stop=code.index("        const bool diagnostic=",start)
        harness=r'''#include <iostream>
namespace winrt::Microsoft::UI::Input {
 enum class PointerDeviceType {Mouse,Touch,Pen};
 enum class PointerUpdateKind {LeftButtonPressed,RightButtonPressed,
                               MiddleButtonPressed,Other};
}
using namespace winrt::Microsoft::UI::Input;
struct IInspectable {};
struct Point {
 winrt::Microsoft::UI::Input::PointerDeviceType device;
 winrt::Microsoft::UI::Input::PointerUpdateKind change;
 auto PointerDeviceType()const -> winrt::Microsoft::UI::Input::PointerDeviceType{return device;}
 Point Properties()const{return *this;}
 auto PointerUpdateKind()const -> winrt::Microsoft::UI::Input::PointerUpdateKind{return change;}
 int Position()const{return 0;}
};
namespace Microsoft::UI::Xaml::Input {
struct PointerRoutedEventArgs {Point point;Point GetCurrentPoint(int)const{return point;}};
}
struct MainWindow {
 int reachesHitTest=0;
 int RootShell()const{return 0;}
 void OnDetailColumnResizePointerPressed(
    IInspectable const&,Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const&);
};
''' + code[start:stop] + r'''
        (void)position;
        ++reachesHitTest;
    }
int main(){
 int fails=0;
 using D=PointerDeviceType;using K=PointerUpdateKind;
 auto check=[&](D device,K kind,bool reaches,char const* name){
  MainWindow w;w.OnDetailColumnResizePointerPressed({},{{device,kind}});
  bool pass=w.reachesHitTest==static_cast<int>(reaches);
  std::cout<<(pass?"PASS ":"FAIL ")<<name<<'\n';fails+=!pass;
 };
 check(D::Mouse,K::LeftButtonPressed,true,"left mouse reaches the existing drag path");
 check(D::Mouse,K::RightButtonPressed,false,"right mouse does not claim the handle");
 check(D::Mouse,K::MiddleButtonPressed,false,"middle mouse does not claim the handle");
 check(D::Mouse,K::Other,false,"unknown mouse change does not claim the handle");
 check(D::Touch,K::Other,true,"touch behavior remains unchanged");
 check(D::Pen,K::Other,true,"pen behavior remains unchanged");
 return fails?1:0;
}
'''
        with tempfile.TemporaryDirectory(prefix="fly-column-drag-press-") as tmp:
            folder=Path(tmp)
            src=folder/"press.cpp"
            src.write_text(harness,encoding="utf-8")
            exe=folder/"probe.exe"
            build=subprocess.run([compiler,"-std=c++20",str(src),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),6)

    def test_view_switch_ends_drag_even_if_details_returns_before_a_tick(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        code=read("m20_shell.cpp")
        i=code.index("void MainWindow::UpdateView(")
        j=code.index("\n}",i)+2
        fixture=Path(__file__).with_name("native_detail_column_view_switch.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-column-view-switch-") as tmp:
            folder=Path(tmp)
            (folder/"column-view-switch.inc").write_text(code[i:j],encoding="utf-8")
            exe=folder/"probe.exe"
            build=subprocess.run([compiler,"-std=c++20","-I",tmp,str(fixture),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),5)

    def test_reused_tab_slot_cannot_move_the_new_tab_columns(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source = read("MainWindow.xaml.cpp")
        begin = source.index("    void MainWindow::ApplyDetailColumnPointerPosition()")
        end = source.index("    LRESULT CALLBACK MainWindow::OnDetailColumnCursorMessage(", begin)
        with tempfile.TemporaryDirectory(prefix="fly-pane-route-drag-") as folder:
            temp = Path(folder)
            (temp/"column-apply.inc").write_text(source[begin:end], encoding="utf-8")
            fixture = Path(__file__).with_name("native_detail_column_route.cpp")
            exe = temp/"probe.exe"
            cc = subprocess.run([compiler, "-std=c++20", "-I", folder,
                                 str(fixture), "-o", str(exe)], text=True,
                                capture_output=True, timeout=45)
            self.assertEqual(cc.returncode, 0, cc.stdout+cc.stderr)
            result = subprocess.run([str(exe)], text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 4)

    def test_release_only_finishes_drag_for_initiating_pointer(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main=read("MainWindow.xaml.cpp")
        start=main.index("    void MainWindow::OnDetailColumnResizePointerReleased(")
        end=main.index("    void MainWindow::OnDetailColumnResizePointerCaptureLost(",start)
        fixture=r'''
#include <cstdint>
#include <iostream>
struct IInspectable {};
namespace Microsoft::UI::Xaml::Input {
struct PointerRoutedEventArgs {
    std::uint32_t id;
    mutable bool handled{};
    auto Pointer() const { return *this; }
    auto PointerId() const { return id; }
    void Handled(bool state) const { handled=state; }
};
}
using Microsoft::UI::Xaml::Input::PointerRoutedEventArgs;
struct MainWindow {
    bool mDetailColumnPointerDrag=true;
    int mDetailColumnPointerSide=0,mDetailColumnPointerColumn=1;
    std::uint32_t mDetailColumnPointerId=5;
    int applied{};
    struct Timer {
        int stops{};
        explicit operator bool() const { return true; }
        void Stop() { ++stops; }
    } mDetailColumnDragTimer;
    void ApplyDetailColumnPointerPosition() { ++applied; }
    void OnDetailColumnResizePointerReleased(IInspectable const&, PointerRoutedEventArgs const&);
};
HANDLER
int main() {
    MainWindow ui;
    PointerRoutedEventArgs foreign{6},owner{5},repeat{5};
    ui.OnDetailColumnResizePointerReleased({},foreign);
    bool a=ui.mDetailColumnPointerDrag && ui.applied==0 &&
           ui.mDetailColumnDragTimer.stops==0 && !foreign.handled;
    ui.OnDetailColumnResizePointerReleased({},owner);
    bool b=!ui.mDetailColumnPointerDrag && ui.applied==1 &&
           ui.mDetailColumnDragTimer.stops==1 && owner.handled;
    ui.OnDetailColumnResizePointerReleased({},repeat);
    bool c=ui.applied==1 && ui.mDetailColumnDragTimer.stops==1 && !repeat.handled;
    std::cout << (a?"PASS ":"FAIL ") << "foreign_release_ignored\n"
              << (b?"PASS ":"FAIL ") << "owner_release_flushes_tail\n"
              << (c?"PASS ":"FAIL ") << "duplicate_release_is_inert\n";
    return !(a && b && c);
}
'''.replace("HANDLER",main[start:end])
        with tempfile.TemporaryDirectory(prefix="fly-column-release-") as tmp:
            root=Path(tmp)
            src=root/"probe.cpp"
            src.write_text(fixture,encoding="utf-8")
            exe=root/"probe.exe"
            result=subprocess.run([compiler,"-std=c++20",str(src),"-o",str(exe)],
                                  text=True,capture_output=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),3,result.stdout)

    def test_queued_tick_cannot_control_a_new_drag(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        press = read("MainWindow.xaml.cpp").split(
            "void MainWindow::OnDetailColumnResizePointerPressed(", 1)[1].split(
            "void MainWindow::ApplyDetailColumnPointerPosition()", 1)[0]
        callback = press.split("        timer.Tick(", 1)[1].split(
            "\n        timer.Start();", 1)[0].removesuffix(");")
        harness = r'''
#include <iostream>
constexpr int VK_LBUTTON=1;
int button=0;
int GetAsyncKeyState(int) { return button; }
struct Timer {
    int id;
    int* stops;
    explicit operator bool() const { return id!=0; }
    bool operator==(Timer const& other) const { return id==other.id; }
    void Stop() const { ++*stops; }
};
struct Window {
    bool mDetailColumnPointerDrag=true;
    int mDetailColumnPointerSide=0,mDetailColumnPointerColumn=1;
    int applied=0,stopped=0;
    Timer mDetailColumnDragTimer{2,&stopped};
    void ApplyDetailColumnPointerPosition() { ++applied; }
};
struct Weak { Window* window; Window* get() const { return window; } };
int main() {
    Window w;
    Weak weak{&w};
    auto tick = ''' + callback + r''';
    int failures=0;
    auto check=[&](bool ok,char const* label){
        std::cout<<(ok?"PASS ":"FAIL ")<<label<<'\n';
        failures+=!ok;
    };
    auto reset=[&](){w=Window{};w.mDetailColumnDragTimer.stops=&w.stopped;};
    Timer old{1,&w.stopped};
    button=0x8000;
    tick(old,0);
    check(w.applied==0&&w.stopped==0&&w.mDetailColumnPointerDrag,"old tick must not move active drag");
    reset();
    button=0;
    tick(old,0);
    check(w.applied==0&&w.stopped==0&&w.mDetailColumnPointerDrag,"old tick must not stop active drag");
    reset();
    w.mDetailColumnPointerDrag=false;
    tick(old,0);
    check(w.applied==0&&w.stopped==0,"old tick must not stop a replacement timer");
    reset();
    button=0x8000;
    tick(w.mDetailColumnDragTimer,0);
    check(w.applied==1&&w.stopped==0&&w.mDetailColumnPointerDrag,"current held drag still ticks");
    button=0;
    tick(w.mDetailColumnDragTimer,0);
    check(w.applied==2&&w.stopped==1&&!w.mDetailColumnPointerDrag,"current release flushes once");
    return failures?1:0;
}
'''
        with tempfile.TemporaryDirectory(prefix="fly-column-drag-ticks-") as folder:
            temp = Path(folder)
            unit, exe = temp/"tick.cpp", temp/"probe.exe"
            unit.write_text(harness, encoding="utf-8")
            cc = subprocess.run([compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                                 str(unit), "-o", str(exe)], text=True,
                                capture_output=True, timeout=45)
            self.assertEqual(cc.returncode, 0, cc.stdout+cc.stderr)
            result = subprocess.run([str(exe)], text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 5)

    def test_no_session_or_file_operations_are_involved(self):
        header = read("MainWindow.xaml.h")
        model = read("window_tab_state.h")
        self.assertIn("std::array<fxfile::previewlist::PaneState,2> fileLists", model)
        self.assertNotIn("std::vector<int> mDetailColumnPointer", header)
        self.assertIn("void OnDetailColumnResizePointerReleased(", header)


if __name__ == "__main__":
    unittest.main()
