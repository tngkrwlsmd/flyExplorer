"""EP11 source contracts for safe Windows default-app activation.

This file documents expected behavior only; it does not launch a file,
alter associations, run a GUI, or test the operating system.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = ROOT / "app" / "winui" / "file_open_controller.h"
WINDOW = ROOT / "app" / "winui" / "MainWindow.xaml.cpp"


class DefaultFileAssociationContract(unittest.TestCase):
    def test_missing_and_unavailable_associations_are_distinct(self):
        code = CONTROLLER.read_text(encoding="utf-8-sig")
        for token in (
            "Result { Opened, NoAssociation, AppUnavailable, Failed, TimedOut }",
            "Launcher::QueryFileSupportAsync(file)",
            "Support::AppNotInstalled",
            "Support::NotSupported",
            "Support::AppUnavailable",
            "Result::NoAssociation",
            "Result::AppUnavailable",
            "Launcher::LaunchFileAsync(file)",
        ):
            self.assertIn(token, code)
        self.assertLess(
            code.index("Launcher::QueryFileSupportAsync(file)"),
            code.index("Launcher::LaunchFileAsync(file)"),
        )

    def test_duplicate_and_stale_context_handling_remains_bounded(self):
        code = CONTROLLER.read_text(encoding="utf-8-sig")
        for token in (
            "if(!stale)return Start::Busy;",
            "const bool stale=!live(s,s->ticket)",
            "++s->ticket;",
            "s->pending.Cancel()",
            "if(s->pending)s->pending.Cancel()",
            "std::chrono::seconds(15)",
            "s->ticket!=ticket",
            "if(!live(s,ticket))",
            "void prepareForClose() noexcept",
        ):
            self.assertIn(token, code)
        self.assertNotIn("ShellExecute", code)
        self.assertNotIn("std::thread", code)

    def test_unreadable_owner_fails_closed_but_releases_the_request(self):
        controller = CONTROLLER.read_text(encoding="utf-8-sig")
        live = controller.split("static bool live(",1)[1].split("static void finish",1)[0]
        self.assertIn("ticket) noexcept", live)
        self.assertIn("if(s->closing||!s->busy||s->ticket!=ticket||!s->current)return false;", live)
        self.assertIn("try { return s->current(); }", live)
        self.assertIn("catch(...) { return false; }", live)
        finish = controller.split("static void finish(",1)[1].split(
            "static winrt::fire_and_forget run(",1)[0]
        self.assertIn("const bool notify=presentResult&&live(s,ticket);", finish)
        self.assertLess(finish.index("s->busy=false;"), finish.index("if(notify&&completed)"))
        self.assertLess(finish.index("s->current={};"), finish.index("if(notify&&completed)"))
        self.assertIn("const bool stale=!live(s,s->ticket);", controller)

    def test_inline_terminal_result_is_not_reported_as_still_pending(self):
        controller = CONTROLLER.read_text(encoding="utf-8-sig")
        request = controller.split("Start request(",1)[1].split("void prepareForClose(",1)[0]
        self.assertIn("catch(...) { finish(s,ticket,Result::Failed); }", request)
        self.assertIn("return s->busy&&s->ticket==ticket?Start::Started:Start::Completed;", request)
        self.assertLess(request.index("finish(s,ticket,Result::Failed)"),
                        request.index("Start::Completed"))
        finish = controller.split("static void finish(",1)[1].split(
            "static winrt::fire_and_forget run(",1)[0]
        self.assertLess(finish.index("s->busy=false;"), finish.index("completed(result)"))
        self.assertLess(finish.index("++s->ticket;"), finish.index("completed(result)"))
        self.assertIn("try { if(s->timer)s->timer.Stop(); } catch(...) {}", finish)
        # Neither caller that shows progress after request returns may
        # replace an already published result with its pending notice.
        for path, method, next_method, pending in (
            ("m19_features.cpp", "OpenRecentActivityFilePath", "OnOpenRecentActivityFolder",
             "선택한 최근 파일을 기본 앱으로 여는 중입니다."),
            ("m22_transfers.cpp", "OpenSelectedWith", "ShowAppFileContextMenu",
             "Windows 연결 프로그램 선택 창을 여는 중입니다."),
        ):
            app = (ROOT / "app/winui" / path).read_text(encoding="utf-8-sig")
            body = app.split("void MainWindow::"+method+"(",1)[1].split(
                "void MainWindow::"+next_method+"(",1)[0]
            self.assertIn('if(start==Open::Start::Started) StatusText().Text(L"'+pending+'");',
                          " ".join(body.split()))
            self.assertNotIn("start==Open::Start::Completed", body)
            tail = body.split("if(start==Open::Start::Started)",1)[1]
            self.assertEqual(tail.count("StatusText().Text(L"), 3)
            self.assertIn("else if(start==Open::Start::Invalid)", tail)
            self.assertNotIn("else StatusText().Text", " ".join(tail.split()))

    def test_recent_open_explains_each_broker_outcome_after_owner_check(self):
        app = (ROOT / "app/winui/m19_features.cpp").read_text(encoding="utf-8-sig")
        callback = app.split("void MainWindow::OpenRecentActivityFilePath(", 1)[1].split(
            "void MainWindow::OnOpenRecentActivityFolder(", 1)[0].split(
            "(Open::Result result){", 1)[1]
        guard = "live.visibleFolder!=context.visibleFolder)return;"
        panel_guard = "if(!sourceVisible||!historyCurrent)return;"
        self.assertLess(callback.index(guard), callback.index(panel_guard))
        self.assertLess(callback.index(panel_guard), callback.index("switch(result)"))
        status = callback.split("switch(result)", 1)[1].split("});", 1)[0]
        for result, message in (
            ("Opened", "기본 앱으로 최근 파일을 열었습니다."),
            ("NoAssociation", "이 파일 형식의 기본 앱이 없습니다. Windows 설정에서 기본 앱을 선택하세요."),
            ("AppUnavailable", "지정된 기본 앱을 사용할 수 없습니다. Windows 설정에서 다른 기본 앱을 선택하세요."),
            ("TimedOut", "최근 파일 열기 대기 시간이 초과됐습니다. 잠시 후 다시 시도하세요."),
            ("Failed", "최근 파일을 열 수 없습니다. 파일이 아직 같은 위치에 있는지 확인하세요."),
        ):
            with self.subTest(result=result):
                case = status.split("case Open::Result::" + result + ":", 1)[1]
                self.assertIn('StatusText().Text(L"' + message + '");',
                              case.split("break;", 1)[0])

    def test_only_current_tab_presents_launch_result(self):
        code = WINDOW.read_text(encoding="utf-8-sig")
        launch = code.split("void MainWindow::OpenSelectedFolder(int side)", 1)[1].split(
            "void MainWindow::OnLeftFileDoubleTapped(", 1
        )[0]
        for token in (
            "ui->ActiveWindowTab().model.activePane!=context.side",
            "live.tab==context.tab&&live.route==context.route",
            "live.visibleFolder==context.visibleFolder",
            "result==Result::NoAssociation",
            "result==Result::AppUnavailable",
            "result==Result::TimedOut",
            "Windows에서 연결 프로그램을 선택하세요.",
            "이전 파일 열기 요청을 처리 중입니다.",
        ):
            self.assertIn(token, launch)


class OpenWithFileAssociationContract(unittest.TestCase):
    def test_picker_is_explicit_and_preserves_default_launch(self):
        code=CONTROLLER.read_text(encoding="utf-8-sig")
        for token in ("enum class Mode { Default, ChooseApp };",
                      "Mode mode=Mode::Default", "if(mode==Mode::Default)try {",
                      "Launcher::QueryFileSupportAsync(file)",
                      "Launcher::LaunchFileAsync(file);",
                      "LauncherOptions options;",
                      "options.DisplayApplicationPicker(true);",
                      "Launcher::LaunchFileAsync(file,options);",
                      "std::chrono::seconds(120)"):
            self.assertIn(token,code)
        for forbidden in ("SHOpenWithDialog","ShellExecuteEx",
                          "RegSetValue","OAIF_REGISTER_EXT"):
            self.assertNotIn(forbidden,code)

    def test_picker_uses_the_live_rendered_row_not_a_reused_logical_number(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source = (ROOT / "app/winui/m22_transfers.cpp").read_text(encoding="utf-8-sig")
        start = source.index("void MainWindow::OpenSelectedWith(int side){")
        end = source.index(" const auto context=FileOperationContext(side);", start)
        fixture = Path(__file__).with_name("native_open_with_row_identity.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-open-with-row-") as folder:
            tmp = Path(folder)
            (tmp / "open-with-preflight.inc").write_text(
                source[start:end] + " requestedPath=selected->parsingName; }", encoding="utf-8")
            exe = tmp / "probe.exe"
            result = subprocess.run([compiler, "-std=c++20", "-I", str(tmp),
                                     str(fixture), "-o", str(exe)], text=True,
                                    capture_output=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([str(exe)], text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 12)

    def test_default_open_resolves_the_file_from_the_live_presentation(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source = WINDOW.read_text(encoding="utf-8-sig")
        start = source.index("    void MainWindow::OpenSelectedFolder(int side)")
        end = source.index("        if(!indexed->isFolder()){", start)
        fixture = Path(__file__).with_name("native_open_with_row_identity.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-default-open-row-") as folder:
            tmp = Path(folder)
            (tmp / "default-open-preflight.inc").write_text(
                source[start:end] + " requestedPath=indexed->parsingName; }", encoding="utf-8")
            exe = tmp / "probe.exe"
            result = subprocess.run([compiler, "-std=c++20", "-DFLY_TEST_DEFAULT_OPEN",
                                     "-I", str(tmp), str(fixture), "-o", str(exe)], text=True,
                                    capture_output=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([str(exe)], text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.count("PASS "), 17)

    def test_app_menu_uses_current_rendered_rows_before_open_and_click(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host compiler unavailable")
        app=(ROOT/"app/winui/m22_transfers.cpp").read_text(encoding="utf-8-sig")
        menu=app.split("void MainWindow::ShowAppFileContextMenu(",1)[1].split(
            "void MainWindow::ShowAppBackgroundContextMenu(",1)[0]
        a=menu.index(" // Bind every action")
        b=menu.index(" std::sort(logicalIds",a)
        c=menu.index("   std::vector<std::uint64_t> actual;")
        d=menu.index("   action(*ui);",c)
        fixture=Path(__file__).with_name("native_app_menu_rendered_rows.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-app-menu-owner-") as tmp:
            folder=Path(tmp)
            (folder/"app-menu-opening.inc").write_text(menu[a:b],encoding="utf-8")
            (folder/"app-menu-click.inc").write_text(menu[c:d],encoding="utf-8")
            exe=folder/"probe.exe"
            build=subprocess.run([compiler,"-std=c++20","-I",tmp,str(fixture),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),9)

    def test_single_selected_file_scoped_to_window_tab(self):
        app=(ROOT/"app"/"winui"/"m22_transfers.cpp").read_text(encoding="utf-8-sig")
        method=app.split("void MainWindow::OpenSelectedWith(int side){",1)[1].split(
            "void MainWindow::ShowAppFileContextMenu(",1)[0]
        header=(ROOT/"app"/"winui"/"MainWindow.xaml.h").read_text(encoding="utf-8-sig")
        self.assertIn("void OpenSelectedWith(int side);",header)
        for token in ("ActiveWindowTab().model.activePane!=side",
                      "visible.visibleRoute!=pane.routeIds[pane.active]",
                      "view.SelectedItems().Size()!=1", "selected->isFileSystem()",
                      "selected->isFolder()", "FileOperationContext(side)",
                      "ui->ActiveWindowTab().identity!=context.windowTabIdentity",
                      "live.tab==context.tab&&live.route==context.route",
                      "live.visibleShellFolder==context.visibleShellFolder",
                      "Open::Mode::ChooseApp", "result==Result::TimedOut"):
            self.assertIn(token,method)
        menu=app.split("void MainWindow::ShowAppFileContextMenu(",1)[1].split(
            "void MainWindow::ShowAppBackgroundContextMenu(",1)[0]
        self.assertIn('make(L"연결 프로그램으로 열기"',menu)
        self.assertIn("localSelection&&count==1&&!isFolder",menu)
        self.assertIn("ui.OpenSelectedWith(side)",menu)
        self.assertIn("auto expected=std::make_shared<const std::vector<std::uint64_t>>",menu)


class FileOpenPresentationContract(unittest.TestCase):
    def test_file_list_launch_preflight_checks_current_shell_and_pending_navigation(self):
        transfers=(ROOT/"app/winui/m22_transfers.cpp").read_text(encoding="utf-8-sig")
        start=transfers.index("bool MainWindow::CanLaunchFileFromList(")
        end=transfers.index("namespace {",start)
        code=transfers[start:end]
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        fixture=r"""
#include <cstddef>
#include <string>
#include <vector>
struct FileOperationController {
    struct Context {unsigned windowTabIdentity=1;int side=0;std::size_t tab=0;
        unsigned route=8;std::wstring visibleFolder=L"same",visibleShellFolder=L"shell";};
};
struct MainWindow {
    bool mClosing=false;
    struct Workspace {unsigned identity=1; struct Model {int activePane=0;
        struct Pane {std::size_t active=0;std::vector<unsigned> pending{0},tabs{0};} panes[2];} model;} state;
    FileOperationController::Context live;
    auto const& ActiveWindowTab()const{return state;}
    auto FileOperationContext(int)const{return live;}
    bool CanLaunchFileFromList(FileOperationController::Context const&)const;
};
""" + code + r"""
int main(){
    MainWindow w;
    FileOperationController::Context original;
    if(!w.CanLaunchFileFromList(original))return 1;
    w.state.model.panes[0].pending[0]=70;
    if(w.CanLaunchFileFromList(original))return 2;
    w.state.model.panes[0].pending.clear();
    if(w.CanLaunchFileFromList(original))return 3;
    w.state.model.panes[0].pending={0};
    w.live.visibleShellFolder=L"different";
    if(w.CanLaunchFileFromList(original))return 4;
    w.live.visibleShellFolder=L"shell";
    w.live.route=9;
    if(w.CanLaunchFileFromList(original))return 5;
    w.live.route=8;
    w.state.model.activePane=1;
    if(w.CanLaunchFileFromList(original))return 6;
    w.state.model.activePane=0;
    w.state.identity=2;
    if(w.CanLaunchFileFromList(original))return 7;
    w.state.identity=1;
    if(!w.CanLaunchFileFromList(original))return 8;
    w.mClosing=true;
    if(w.CanLaunchFileFromList(original))return 9;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-open-launch-owner-") as folder:
            root=Path(folder)
            unit=root/"owner.cpp"
            unit.write_text(fixture,encoding="utf-8")
            exe=root/"probe"
            result=subprocess.run([compiler,"-std=c++20",str(unit),"-o",str(exe)],
                                  text=True,capture_output=True,timeout=40)
            self.assertEqual(result.returncode,0,result.stderr)
            ran=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(ran.returncode,0,f"file launch owner case {ran.returncode}")
        controller=CONTROLLER.read_text(encoding="utf-8-sig")
        run=controller.split("static winrt::fire_and_forget run(",1)[1]
        self.assertLess(run.rindex("if(!canLaunch())"),run.index("Launcher::LaunchFileAsync("))
        self.assertIn("finish(s,ticket,opened?Result::Opened:Result::Failed);",run)
        for path in (WINDOW,ROOT/"app/winui/m22_transfers.cpp"):
            self.assertIn("ui->CanLaunchFileFromList(context)",path.read_text(encoding="utf-8-sig"))

    def test_prelaunch_gate_is_not_reused_for_launched_completion(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        controller=CONTROLLER.read_text(encoding="utf-8-sig")
        start=controller.index("    static bool live(")
        stop=controller.index("    static winrt::fire_and_forget run(",start)
        begin=controller.index("        auto canLaunch=[&]() noexcept {",stop)
        end=controller.index("        try {\n            auto lookup=",begin)
        fixture=r"""
#include <cstdint>
#include <functional>
#include <memory>
#include <utility>
using Handle=std::shared_ptr<int>;
struct Timer {
    int* stops=nullptr;
    explicit operator bool()const{return stops!=nullptr;}
    void Stop(){++*stops;}
};
struct Pending {
    Handle cancels;
    explicit operator bool()const{return bool(cancels);}
    Pending& operator=(std::nullptr_t){cancels.reset();return *this;}
    void Cancel(){++*cancels;}
};
enum class Result { Opened, Failed, TimedOut };
struct State {
    bool closing=false,busy=true;
    std::uint64_t ticket=3;
    Pending pending;
    Timer timer;
    std::function<bool()> current=[] {return true;};
    std::function<void(Result)> completed;
};
""" + controller[start:stop] + r"""
bool check(std::shared_ptr<State> s,std::uint64_t ticket,std::function<bool()> beforeLaunch){
""" + controller[begin:end] + r"""
    return canLaunch();
}
int main(){
    auto s=std::make_shared<State>();
    auto stopped=0,notifications=0;
    s->timer.stops=&stopped;
    s->completed=[&](Result r){if(r==Result::Opened)++notifications;};
    if(!check(s,3,{}))return 1;
    if(!check(s,3,[]{return true;}))return 2;
    if(check(s,3,[]{return false;}))return 3;
    if(check(s,3,[]()->bool{throw 7;}))return 4;
    if(check(s,2,[]{return true;}))return 5;
    finish(s,3,Result::Opened); // Already launched, later preflight result is irrelevant.
    if(s->busy||s->ticket!=4||notifications!=1||stopped!=1)return 6;
    s->busy=true;
    s->current=[] {return true;};
    s->completed=[&](Result){++notifications;};
    finish(s,4,Result::Failed,false); // Rejected before launch: release without stale UI.
    if(s->busy||s->ticket!=5||notifications!=1||stopped!=2)return 7;
    finish(s,4,Result::Opened);
    if(notifications!=1||stopped!=2)return 8;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-open-callback-stage-") as folder:
            root=Path(folder)
            unit=root/"stages.cpp"
            unit.write_text(fixture,encoding="utf-8")
            exe=root/"probe"
            built=subprocess.run([compiler,"-std=c++20",str(unit),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,f"file open callback stage {ran.returncode}")

    def test_late_file_open_updates_the_current_history_surface(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        for path,method in ((WINDOW,"OpenSelectedFolder"),
                            (ROOT/"app/winui/m22_transfers.cpp","OpenSelectedWith")):
            with self.subTest(method=method), tempfile.TemporaryDirectory() as folder:
                code=path.read_text(encoding="utf-8-sig")
                cb=code.split("void MainWindow::"+method+"(",1)[1].split(
                    "](Open::Result result){",1)[1]
                start=cb.index("if(result==Result::Opened&&")
                end=cb.index("if(ui->mRecentActivityViewRevision!=viewRevision)return;",start)
                section=cb[start:end]
                section=section[:section.rfind("}")+1]
                src=r"""
#include <string>
enum class Visibility { Visible, Collapsed };
struct Panel { ::Visibility state; auto Visibility()const{return state;} };
enum class Result { Opened, Failed };
struct Ui {
    Panel home{Visibility::Collapsed},recent{Visibility::Collapsed};
    unsigned mRecentActivityViewRevision=2;
    struct History {
        bool valid=true;
        int updates=0;
        bool canRecordOpenedFile(int)const{return valid;}
        void recordFile(std::wstring const&){++updates;}
    } mRecentActivity;
    int homeRefreshes=0,recentRefreshes=0,status=0;
    auto HomeOverviewPanel()const{return home;}
    auto RecentActivityPanel()const{return recent;}
    void RefreshHomeOverview(){++homeRefreshes;}
    void RefreshRecentActivityPanel(bool preserve){if(preserve)++recentRefreshes;}
};
void cb(Ui* ui,Result result,int viewRevision){
    const std::wstring openedPath=L"owned.txt";
    const int historyTicket=1;
""" + section + r"""
    if(ui->mRecentActivityViewRevision!=unsigned(viewRevision))return;
    ++ui->status;
}
int main(){
    Ui ui;
    ui.home.state=Visibility::Visible;
    cb(&ui,Result::Opened,1);
    if(ui.homeRefreshes!=1||ui.recentRefreshes||ui.status||ui.mRecentActivity.updates!=1)return 1;
    ui.home.state=Visibility::Collapsed;
    ui.recent.state=Visibility::Visible;
    cb(&ui,Result::Opened,1);
    if(ui.homeRefreshes!=1||ui.recentRefreshes!=1||ui.status)return 2;
    ui.mRecentActivity.valid=false;
    cb(&ui,Result::Opened,1);
    cb(&ui,Result::Failed,1);
    if(ui.homeRefreshes!=1||ui.recentRefreshes!=1||ui.mRecentActivity.updates!=2)return 3;
}
"""
                root=Path(folder)
                unit=root/"surface.cpp"
                unit.write_text(src,encoding="utf-8")
                exe=root/"probe"
                built=subprocess.run([compiler,"-std=c++20",str(unit),"-o",str(exe)],
                                     capture_output=True,text=True,timeout=40)
                self.assertEqual(built.returncode,0,built.stdout+built.stderr)
                ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
                self.assertEqual(ran.returncode,0,f"history repaint case {ran.returncode}")

    def test_new_recent_view_or_pending_navigation_owns_status(self):
        transfers=(ROOT/"app/winui/m22_transfers.cpp").read_text(encoding="utf-8-sig")
        targets=(
            (WINDOW.read_text(encoding="utf-8-sig"),"void MainWindow::OpenSelectedFolder("),
            (transfers,"void MainWindow::OpenSelectedWith("),
        )
        for source, method in targets:
            with self.subTest(method=method):
                start, tail=source.split(method,1)[1].split("](Open::Result result){",1)
                callback=tail.split("if(start==Open::Start::",1)[0]
                self.assertIn("const auto viewRevision=mRecentActivityViewRevision;",start)
                captures=start.rsplit("[",1)[1].split(",")
                self.assertIn("viewRevision", [item.strip() for item in captures])
                view_guard="if(ui->mRecentActivityViewRevision!=viewRevision)return;"
                route_guard="if(context.tab>=livePane.pending.size()||livePane.pending[context.tab])return;"
                self.assertIn("model.panes[context.side]",callback)
                self.assertLess(callback.index("canRecordOpenedFile(historyTicket)"),
                                callback.index("recordFile(openedPath)"))
                self.assertLess(callback.index("recordFile(openedPath)"),
                                callback.index("RefreshRecentActivityPanel(true)"))
                self.assertLess(callback.index("RefreshRecentActivityPanel(true)"),callback.index(view_guard))
                self.assertLess(callback.index(view_guard),callback.index(route_guard))
                self.assertLess(callback.index(route_guard),callback.index("ui->StatusText().Text("))


if __name__ == "__main__":
    unittest.main()
