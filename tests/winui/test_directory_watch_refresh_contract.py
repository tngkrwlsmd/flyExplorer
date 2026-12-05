"""Ownership contract for a coalesced filesystem watcher refresh."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class DirectoryWatchRefreshContract(unittest.TestCase):
    def test_directory_refresh_ownership_and_coalescing(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=(ROOT/"app/winui/shell_navigation_controller.cpp").read_text(encoding="utf-8")
        start=source.index("void ShellNavigationController::updateWatch(")
        end=source.index("void ShellNavigationController::forget(",start)
        submit_begin=source.index("std::uint64_t ShellNavigationController::submitActive(")
        submit_end=source.index("std::uint64_t ShellNavigationController::submitNextPage(",submit_begin)
        fixture=Path(__file__).with_name("native_hidden_pane_watch.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-hidden-watch-") as tmp:
            root=Path(tmp)
            (root/"hidden-watch.inc").write_text(source[submit_begin:submit_end]+source[start:end],encoding="utf-8")
            exe=root/"probe.exe"
            built=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,ran.stdout+ran.stderr)
            self.assertEqual(ran.stdout.count("PASS "),16)

    def test_queued_watch_refresh_updates_only_the_active_panes_chrome(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        begin=source.index("void MainWindow::OnNativeChange(")
        end=source.index("void MainWindow::RefreshTabs(",begin)
        fixture=r"""
#include <cstdint>
#include <vector>
namespace fxfile::previewnav {
    struct ShellNavigationController {
        enum class ChangeDisposition { Queued, InvalidTarget, SubmitFailed, Ignored };
    };
}
using Change=fxfile::previewnav::ShellNavigationController::ChangeDisposition;
struct Pane {
    unsigned active=0;
    std::vector<std::uint64_t> routeIds{41},pending{0};
};
struct Model { int activePane=0; Pane panes[2]; };
struct MainWindow {
    struct Tab { Model model; } tab;
    struct Nav {
        Change next=Change::Queued; unsigned calls=0;
        Change handleChange(Model& m,std::uint64_t route,std::uint64_t) {
            ++calls;
            if(next==Change::Queued)
                for(auto& p:m.panes)if(p.routeIds.front()==route)p.pending.front()=73;
            return next;
        }
    } nav;
    Nav* mShellNavigation=&nav;
    bool mClosing=false;
    std::uint64_t mNavigationLoadingRequest=0;
    int chrome=0,status=0;
    bool reportedPending=false;
    MainWindow(){tab.model.panes[1].routeIds[0]=42;}
    Tab& ActiveWindowTab(){return tab;}
    void UpdateNavigationChrome(){
        ++chrome;
        reportedPending=tab.model.panes[tab.model.activePane].pending[0]==73;
    }
    MainWindow& StatusText(){return *this;}
    void Text(const wchar_t*){++status;}
    void OnNativeChange(std::uint64_t,std::uint64_t);
};
"""+source[begin:end]+r"""
int main(){
    MainWindow foreground; foreground.OnNativeChange(41,8);
    if(foreground.chrome!=1||!foreground.reportedPending||
       foreground.status!=1||foreground.mNavigationLoadingRequest!=73)return 1;
    MainWindow background; background.OnNativeChange(42,9);
    if(background.chrome||background.status||
       background.tab.model.panes[1].pending[0]!=73)return 2;
    MainWindow rejected; rejected.nav.next=Change::SubmitFailed; rejected.OnNativeChange(41,8);
    if(rejected.chrome||rejected.status!=1||rejected.mNavigationLoadingRequest)return 3;
    MainWindow ignored; ignored.nav.next=Change::Ignored; ignored.OnNativeChange(41,9);
    if(ignored.chrome||ignored.status)return 4;
    MainWindow closing; closing.mClosing=true; closing.OnNativeChange(41,8);
    if(closing.nav.calls||closing.chrome||closing.status)return 5;
    return 0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-watch-chrome-") as tmp:
            root=Path(tmp)
            unit=root/"watch.cpp"
            unit.write_text(fixture,encoding="utf-8")
            exe=root/"probe.exe"
            built=subprocess.run([compiler,"-std=c++20","-Wall","-Wextra","-Werror",
                                  str(unit),"-o",str(exe)],capture_output=True,text=True,timeout=45)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,f"watch chrome case: {ran.returncode}")

    def test_same_folder_refresh_keeps_an_active_address_draft(self):
        source=(ROOT/"app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        body=source.split("void MainWindow::Refresh(hstring const& status",1)[1]
        start=body.index("        const auto address=nav.snapshot().parsingName;")
        end=body.index("        UpdateNavigationChrome();",start)
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        fixture=Path(__file__).with_name("native_watch_address_draft.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-watch-address-") as tmp:
            root=Path(tmp)
            (root/"watch-address.inc").write_text(body[start:end],encoding="utf-8")
            complete=source.split("void MainWindow::OnNativeResult(",1)[1].split(
                "void MainWindow::OnNativeChange(",1)[0]
            review=complete.index("            hstring activeStatus=StatusText().Text();")
            end_complete=complete.index("            reportSearchTargetNotShown();",review)
            (root/"watch-complete-address.inc").write_text(
                complete[review:end_complete],encoding="utf-8")
            no_change=complete.split("if(completed.kind==Kind::NoChange){",1)[1]
            start_notice=no_change.index("            if(ownsLoadingNotice&&")
            end_notice=no_change.index("            continueRestore();",start_notice)
            (root/"watch-no-change-notice.inc").write_text(
                no_change[start_notice:end_notice],encoding="utf-8")
            exe=root/"probe.exe"
            built=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,ran.stdout+ran.stderr)
            self.assertEqual(ran.stdout.count("PASS "),16)
        history=(ROOT/"src/base/shell_navigation_core.cpp").read_text(encoding="utf-8")
        refresh=history.split("if(action==HistoryAction::Refresh) {",1)[1].split(
            "if(action==HistoryAction::Back)",1)[0]
        self.assertLess(refresh.index("::ILIsEqual"),refresh.index("replaceCurrent"))

    def test_watcher_resyncs_after_retry_for_only_the_current_subscription(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=(ROOT/"src/base/directory_watcher.cpp").read_text(encoding="utf-8")
        body=source[source.index("void DirectoryWatcher::run("):].removesuffix("} }\n")
        fixture=Path(__file__).with_name("native_watch_registration_retry.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-watch-registration-") as tmp:
            root=Path(tmp)
            (root/"watch-registration.inc").write_text(body,encoding="utf-8")
            exe=root/"probe.exe"
            built=subprocess.run([compiler,"-std=c++20","-I",str(root),str(fixture),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,ran.stdout+ran.stderr)
            self.assertEqual(ran.stdout.count("PASS "),11)

    def test_pending_change_belongs_only_to_original_watcher_request(self):
        source = (ROOT / "app/winui/shell_navigation_controller.cpp").read_text(encoding="utf-8")
        handler = source.split("ShellNavigationController::handleChange(", 1)[1].split(
            "ShellNavigationController::takeDeferredWatchChange(", 1)[0]
        self.assertIn("token!=watchTokens_[side]", handler)
        self.assertIn("watchedDirectory_[side]&&pending==refreshRequests_[side]", handler)
        self.assertLess(handler.index("refreshDirty_[side]=true"), handler.index("submitActive("))
        submit = source.split("ShellNavigationController::submitActive(", 1)[1].split(
            "ShellNavigationController::submitNextPage(", 1)[0]
        self.assertIn("refreshRequests_[side]=sameFolder?id:0;", submit)
        self.assertIn("std::exchange(refreshDirty_[side],false)", source)

    def test_normal_completion_and_new_navigation_take_priority(self):
        main = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        dispatch = main.split("auto deferred=ui->mShellNavigation->takeDeferredWatchChange(", 1)[1].split(
            'TraceG01OwnedStartup(queued?', 1)[0]
        self.assertLess(dispatch.index("ui->OnNativeResult("),
                        dispatch.index("ui->mShellNavigation->replayDeferredWatchChange("))
        self.assertIn("!ui->mClosing&&deferred.route", dispatch)
        self.assertIn("!ui->mWorkspaceRestore.active(deferred.side)", dispatch)
        replay_publication = dispatch.split("ui->mShellNavigation->replayDeferredWatchChange(",1)[1]
        self.assertIn("if(request&&deferred.side==model.activePane)",replay_publication)
        self.assertLess(replay_publication.index("ui->mNavigationLoadingRequest=request;"),
                        replay_publication.index("ui->UpdateNavigationChrome();"))
        source = (ROOT / "app/winui/shell_navigation_controller.cpp").read_text(encoding="utf-8")
        replay = source.split("ShellNavigationController::replayDeferredWatchChange(", 1)[1].split(
            "ShellNavigationController::forget(", 1)[0]
        for guard in ("!model.split", "watchedRoutes_[side]!=change.route",
                      "pane.pending[pane.active]", "pane.filesystemPaths[pane.active]!=change.path"):
            self.assertIn(guard, replay)
        self.assertEqual(replay.count("handleChange("), 1)
        self.assertIn("==ChangeDisposition::Queued",replay)
        self.assertIn("?pane.pending[pane.active]:0;",replay)


if __name__ == "__main__":
    unittest.main()
