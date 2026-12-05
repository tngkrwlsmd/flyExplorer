"""Workspace restore sequencing ownership and stale-completion contracts."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]

def src(rel):
    return (ROOT/rel).read_text(encoding="utf-8-sig")

class WorkspaceRestoreCoordinatorContracts(unittest.TestCase):
    def test_workspace_folder_entries_reject_ambient_relative_paths_before_io(self):
        owners=src("app/winui/m19_workspace.cpp")
        guard=owners.split("bool validPath(",1)[1].split("bool validUtf16(",1)[0]
        self.assertLess(guard.index('path.compare(0,2,L"::")'),guard.index("if(!drive&&!unc)return false;"))
        self.assertLess(guard.index("if(!drive&&!unc)return false;"),
                        guard.index("::GetFileAttributesW(path.c_str())"))
        native=src("tests/winui/m19/m19_native_fixture.cpp")
        self.assertIn("RELATIVE_WORKSPACE_FOLDER_IMPORT_REJECTED",native)
        self.assertIn("RELATIVE_WORKSPACE_FOLDER_EXPORT_REJECTED_WITHOUT_WRITE",native)

    def test_coordinator_owns_queue_and_request_lifecycle_without_winui(self):
        header=src("app/winui/workspace_restore_coordinator.h")
        impl=src("app/winui/workspace_restore_coordinator.cpp")
        main=src("app/winui/MainWindow.xaml.h")
        for token in (
            "class WorkspaceRestoreCoordinator final",
            "std::deque<Task> tasks",
            "std::uint64_t awaitedRequest",
            "void begin(",
            "bool settle(",
            "std::optional<Task> takeNext(",
            "bool track(",
            "void reset() noexcept"):
            self.assertIn(token,header)
        self.assertIn("WorkspaceRestoreCoordinator mWorkspaceRestore",main)
        self.assertNotIn("mRestoreQueue",main)
        for forbidden in ("Microsoft::UI::Xaml","DispatcherQueue","winrt::"):
            self.assertNotIn(forbidden,header+impl)

    def test_main_correlates_restore_progress_with_accepted_request_id(self):
        core=src("app/winui/MainWindow.xaml.cpp")
        navh=src("app/winui/shell_navigation_controller.h")
        nav=src("app/winui/shell_navigation_controller.cpp")
        features=src("app/winui/m19_features.cpp")
        self.assertIn("std::uint64_t request=0",navh)
        self.assertIn("completed.request=result.request",nav)
        self.assertIn("mWorkspaceRestore.settle(",core)
        self.assertIn("completed.request",core)
        self.assertIn("mWorkspaceRestore.track(side,id)",features)
        self.assertIn("mWorkspaceRestore.begin(",features)

    def test_failed_rejected_and_nochange_restore_requests_can_advance(self):
        core=src("app/winui/MainWindow.xaml.cpp")
        for kind in ("Kind::Failed","Kind::Rejected","Kind::NoChange"):
            self.assertIn(kind,core)
        self.assertIn("continueRestore()",core)
        self.assertIn("QueueNextWorkspaceTab(completed.side)",core)

    def test_user_context_changes_cancel_restore_lane(self):
        core=src("app/winui/MainWindow.xaml.cpp")
        self.assertIn("mWorkspaceRestore.reset();",core)
        self.assertGreaterEqual(core.count("mWorkspaceRestore.reset("),4)
        open_folder=core.split("bool MainWindow::OpenFolder(",1)[1].split(
            "void MainWindow::ActivatePane(",1)[0]
        self.assertIn("const int side=ActiveWindowTab().model.activePane;",open_folder)
        self.assertLess(open_folder.index("if(!QueuePath(side,path))return false;"),
                        open_folder.index("mWorkspaceRestore.reset(side);"))
        self.assertIn("mWorkspaceRestore.reset(side)",core)

    def test_late_initial_import_does_not_override_current_view(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        start=src("app/winui/m19_features.cpp").split(
            "void MainWindow::InitializeM19()",1)[1].split(
            "void MainWindow::ApplyWorkspace(",1)[0]
        callback=start.split("dispatch.TryEnqueue([weak,prepared,reason,good",1)[1]
        callback=callback.split("]{",1)[1].split("\n            });",1)[0]
        fixture=Path(__file__).with_name("native_workspace_import_owner.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-workspace-import-") as folder:
            root=Path(folder)
            (root/"workspace-import.inc").write_text(callback,encoding="utf-8")
            exe=root/"import"
            build=subprocess.run([compiler,"-std=c++20","-I",str(root),
                                  str(fixture),"-o",str(exe)],text=True,
                                 capture_output=True,timeout=30)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),7)

    def test_manual_workspace_open_notices_only_update_the_request_owner(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        command=src("app/winui/m19_features.cpp").split(
            "void MainWindow::OnOpenWorkspace(",1)[1].split(
            "SearchController::Context MainWindow::SearchContext(",1)[0]
        callback=command.split("dispatch.TryEnqueue(",1)[1].split("]{",1)[1]
        callback=callback.split("\n            });",1)[0]
        fixture=Path(__file__).with_name("native_workspace_open_notice.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-workspace-open-notice-") as folder:
            root=Path(folder)
            (root/"workspace-open-notice.inc").write_text(callback,encoding="utf-8")
            exe=root/"notice"
            build=subprocess.run([compiler,"-std=c++20","-I",str(root),
                                  str(fixture),"-o",str(exe)],text=True,
                                 capture_output=True,timeout=30)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            result=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(result.stdout.count("PASS "),8)

    def test_initial_import_captures_epoch_before_work_and_checks_it_on_ui(self):
        start=src("app/winui/m19_features.cpp").split(
            "void MainWindow::InitializeM19()",1)[1].split(
            "void MainWindow::ApplyWorkspace(",1)[0]
        self.assertLess(start.index("requestEpoch=mSessionCoordinator.restoreEpoch()"),
                        start.index("std::thread([weak,dispatch,requestEpoch,"))
        self.assertIn("dispatch.TryEnqueue([weak,prepared,reason,good,requestEpoch]",start)
        impl=src("app/winui/session_coordinator.cpp")
        getter=impl.split("SessionCoordinator::restoreEpoch()",1)[1].split(
            "void SessionCoordinator::invalidatePendingRestore()",1)[0]
        self.assertIn("return state_->epoch.load();",getter)

    def test_project_and_native_fixture_link_coordinator(self):
        project=src("app/winui/flyExplorer.project-template.xml")
        native=src("tests/winui/m20/FlyM20StateContracts.project-template.xml")
        fixture=src("tests/winui/m20/m20_native_fixture.cpp")
        for token in ("workspace_restore_coordinator.h",
                      "workspace_restore_coordinator.cpp"):
            self.assertIn(token,project)
            self.assertIn(token,native)
        for token in ("restore_wrong_request_does_not_advance",
                      "restore_failure_settle_allows_next",
                      "restore_reset_rejects_stale_completion",
                      "restore_two_lanes_are_independent"):
            self.assertIn(token,fixture)

    def test_workspace_file_format_is_bounded_utf16_and_never_writes_legacy_profile(self):
        body=src("app/winui/m19_workspace.cpp")
        header=src("app/winui/m19_workspace.h")
        for token in ("kMaxBytes=1048576","kMaxTabs=32",
                      "FILE_FLAG_OPEN_REPARSE_POINT","FILE_ATTRIBUTE_REPARSE_POINT",
                      "readExact","validUtf16","Duplicate or empty workspace key",
                      "CREATE_NEW","FlushFileBuffers"):
            self.assertIn(token,body)
        self.assertIn("std::array<std::vector<std::wstring>,2>",header)
        self.assertNotIn("APPDATA",body)
        self.assertNotIn("fxfile-main.conf",body)

    def test_workspace_ui_routes_restore_through_coordinator(self):
        xaml=src("app/winui/MainWindow.xaml")
        features=src("app/winui/m19_features.cpp")
        for control in ("WorkspacePanelButton","WorkspaceFileBox",
                        "SaveWorkspaceButton","OpenWorkspaceButton"):
            self.assertIn('x:Name="'+control+'"',xaml)
        for token in ("mWorkspaceRestore.begin(","mWorkspaceRestore.track(side,id)",
                      "QueueNextWorkspaceTab"):
            self.assertIn(token,features)

if __name__=="__main__":
    unittest.main()
