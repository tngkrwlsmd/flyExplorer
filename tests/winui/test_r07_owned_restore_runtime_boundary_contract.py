"""R07-23E-A 소유 WinUI 런타임 진입의 컴파일·경로 안전 계약.

일반 제품 빌드에는 진입점이 없고, 명시적 테스트 빌드에서도 %TEMP% 아래
정확한 Rename 원본/대상/추적 경로가 모두 일치할 때만 private 복원을 시작한다.
이 검사는 소스 경계를 확인하며 실제 WinUI 실행 결과는 별도 Windows 증거다.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8-sig")


class OwnedRestoreRuntimeBoundaryContract(unittest.TestCase):
    def test_compile_symbol_requires_explicit_msbuild_property(self):
        project = read("app/winui/flyExplorer.project-template.xml")
        self.assertIn(
            """Condition="'$(FlyExplorerR07OwnedRuntimeTest)'=='true'">""",
            project,
        )
        self.assertIn("FLYEXPLORER_R07_OWNED_RUNTIME_TEST", project)
        release = project.split(
            """<ItemDefinitionGroup Condition="'$(Configuration)'=='Release'">""",
            1,
        )[1].split("</ItemDefinitionGroup>", 1)[0]
        self.assertNotIn("FLYEXPLORER_R07_OWNED_RUNTIME_TEST", release)
        build = read("app/winui/build.cmd")
        self.assertIn(
            'if "%FLYEXPLORER_R07_OWNED_RUNTIME_BUILD%"=="1"',
            build,
        )
        self.assertEqual(build.count("%R07_OWNED_RUNTIME_PROPERTY%"), 2)
        default = 'set "R07_OWNED_RUNTIME_PROPERTY=/p:FlyExplorerR07OwnedRuntimeTest=false"'
        opt_in = ('if "%FLYEXPLORER_R07_OWNED_RUNTIME_BUILD%"=="1" '
                  'set "R07_OWNED_RUNTIME_PROPERTY=/p:FlyExplorerR07OwnedRuntimeTest=true"')
        self.assertEqual([default, opt_in], [line for line in build.splitlines()
                         if 'set "R07_OWNED_RUNTIME_PROPERTY=' in line])
        for stage in ("/t:Restore", "/t:Build"):
            calls = [line for line in build.splitlines() if stage in line]
            self.assertEqual(1, len(calls))
            self.assertIn("%R07_OWNED_RUNTIME_PROPERTY%", calls[0])
            self.assertLess(build.index(opt_in), build.index(calls[0]))

    def test_normal_release_rejects_test_runtime_markers_before_launch(self):
        import ast
        import tempfile
        shell = read("tests/winui/test_shell_gui.py")
        node, = [n for n in ast.parse(shell).body if isinstance(n, ast.FunctionDef)
                 and n.name == "assert_normal_r07_release_isolated"]
        ns = {}
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<R07 guard>", "exec"), ns)
        check = ns[node.name]
        self.assertLess(shell.index("assert_normal_r07_release_isolated(EXE)"),
                        shell.index('owned=Path(tempfile.mkdtemp('))
        self.assertIn('if CONFIG == "Release":\n assert_normal_r07_release_isolated(EXE)', shell)
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "owned.exe"
            with self.assertRaises(FileNotFoundError):
                check(exe)
            exe.write_bytes(b"MZ\x00normal-build")
            check(exe)
            for marker in ("WORKER_POST_PENDING", "FLYEXPLORER_R07_OWNED_",
                           "WAIT_NAV_REFRESH"):
                for encoding in ("ascii", "utf-16-le"):
                    with self.subTest(marker=marker, encoding=encoding):
                        exe.write_bytes(b"MZ\x00" + marker.encode(encoding))
                        with self.assertRaisesRegex(AssertionError,
                                                    "R07_NORMAL_RELEASE_TEST_MARKER_PRESENT"):
                            check(exe)

    def test_runtime_entry_requires_exact_owned_temp_paths(self):
        source = read("app/winui/m21_commands.cpp")
        for token in (
            "FLYEXPLORER_R07_OWNED_ORIGINAL",
            "FLYEXPLORER_R07_OWNED_TARGET",
            "FLYEXPLORER_R07_OWNED_TRACE",
            "FLYEXPLORER_R07_OWNED_DELIVERY_TRACE",
            "POST_CALLED\\n",
            "POST_ACCEPTED\\n",
            "UI_TASK_ENTERED\\n",
            "UI_TASK_DISPATCH\\n",
            "ON_FILE_COMPLETION\\n",
            "ownedR07PathUnderTemp(*expectedOriginal)",
            "ownedR07PathUnderTemp(*expectedTarget)",
            "ownedR07PathUnderTemp(*trace)",
            "ownedR07PathEqual(*expectedOriginal,completion.originalRenameSource)",
            "ownedR07PathEqual(*expectedTarget,completion.result.target)",
            'writeOwnedR07Trace(*trace,"BEGIN\\n",true)',
        ):
            self.assertIn(token, source)
        self.assertIn("CREATE_NEW:OPEN_EXISTING", source)
        self.assertIn("FILE_FLAG_OPEN_REPARSE_POINT", source)
        self.assertIn("FILE_ATTRIBUTE_REPARSE_POINT", source)
        self.assertIn("FILE_SHARE_READ|FILE_SHARE_WRITE", source)

    def test_owned_rename_toolbar_invocation_rejects_all_foreign_controls(self):
        import ast
        from types import SimpleNamespace
        from unittest.mock import Mock

        source = read("tests/winui/test_owned_r07_restore_runtime_gui.py")
        helpers = [node for node in ast.parse(source).body
                   if isinstance(node, ast.FunctionDef)
                   and node.name in {"require_owned", "open_owned_rename"}]
        def poll(predicate, label, **_timing):
            for _ in range(4):
                value = predicate()
                if value:
                    return value
            raise AssertionError(label)

        ns = {"wait_until": poll}
        exec(compile(ast.Module(body=helpers, type_ignores=[]), "<owned rename>", "exec"), ns)
        open_rename = ns["open_owned_rename"]

        def controls():
            result = [Mock(element_info=SimpleNamespace(process_id=42))
                      for _ in range(3)]
            result[1].iface_selection_item.CurrentIsSelected = True
            return result

        for foreign in range(3):
            with self.subTest(foreign=foreign):
                parts = controls()
                parts[foreign].element_info.process_id = 43
                files, row, rename = parts
                with self.assertRaisesRegex(AssertionError, "non-test process"):
                    open_rename(files, lambda: row, rename, 42)
                row.iface_selection_item.Select.assert_not_called()
                rename.iface_invoke.Invoke.assert_not_called()
        files, row, rename = controls()
        row.iface_selection_item.CurrentIsSelected = False
        with self.assertRaisesRegex(AssertionError, "selection did not settle"):
            open_rename(files, lambda: row, rename, 42)
        rename.iface_invoke.Invoke.assert_not_called()

        # The selected row can be replaced in the accessibility tree.
        files, row, rename = controls()
        _, replacement, _ = controls()
        row.iface_selection_item.CurrentIsSelected = False
        snapshots = iter((row, None, row, replacement))

        def find_current_source():
            rename.iface_invoke.Invoke.assert_not_called()
            return next(snapshots)

        open_rename(files, find_current_source, rename, 42)
        files.set_focus.assert_called_once()
        row.iface_selection_item.Select.assert_called_once()
        replacement.iface_selection_item.Select.assert_not_called()
        rename.iface_invoke.Invoke.assert_called_once()
        self.assertNotIn('send_keys("{F2}")', source)
        self.assertIn("CurrentHasKeyboardFocus", source)

    def test_owned_gui_temp_environment_matches_win32_temp_path(self):
        source = read("tests/winui/test_owned_r07_restore_runtime_gui.py")
        self.assertIn(
            'for key in ("APPDATA", "LOCALAPPDATA", "TEMP"):', source
        )
        self.assertIn('profile["TMP"] = profile["TEMP"]', source)
        self.assertIn('assert profile["TMP"] == profile["TEMP"]', source)
        self.assertIn('fixture = Path(tempfile.mkdtemp(', source)
        self.assertIn('prefix="fixture-", dir=profile["TEMP"]', source)

    def test_only_guarded_accepted_rename_calls_private_restore(self):
        source = read("app/winui/m21_commands.cpp")
        call = source.rindex("StartPendingRenameRestoreForCurrentOwner(")
        guard = source.rfind(
            "#if defined(FLYEXPLORER_R07_OWNED_RUNTIME_TEST)", 0, call
        )
        end = source.find("#endif", call)
        self.assertGreater(guard, 0)
        self.assertGreater(end, call)
        guarded = source[guard:end]
        self.assertIn("Disposition::Succeeded", source[:guard])
        self.assertIn("Kind::RenameSelected", guarded)
        self.assertIn("renameEvidence.verified", guarded)
        self.assertIn("StartStatus::Started", guarded)
        self.assertNotIn("OnUndo", source)
        self.assertNotIn("OnRedo", source)

    def test_post_failure_releases_only_its_own_busy_ticket(self):
        """큐 등록 실패가 UI 완료 콜백 없이도 해당 작업의 busy를 해제한다."""
        controller = read("app/winui/file_operation_controller.cpp")
        worker = controller.split(
            "FileOperationController::StartStatus FileOperationController::startFileCommand(", 1
        )[1].split("FileOperationController::CommandDisposition", 1)[0]
        self.assertIn("posted=post([", worker)
        self.assertIn("if(!posted){", worker)
        failure = worker.split("if(!posted){", 1)[1].split("}).detach();", 1)[0]
        self.assertIn("std::lock_guard<std::mutex> lock(shared->mutex)", failure)
        self.assertIn("if(shared->epoch==ticket){", failure)
        self.assertIn("shared->busy=false;", failure)
        self.assertNotIn("completion(std::move(value))", failure)

    def test_delivery_trace_separates_enqueue_from_ui_execution(self):
        """테스트 빌드에서만 등록 결과·UI 진입·실제 전달을 구별한다."""
        source = read("app/winui/m21_commands.cpp")
        post = source.split(
            "FileOperationController::Post MainWindow::FileOperationUiPost(){", 1
        )[1].split(
            "FileOperationController::RestoreCallback MainWindow::FileOperationRestoreCallback(){", 1
        )[0]
        owned, normal = post.split("#else", 1)
        for marker in (
            '"POST_CALLED\\n"', '"POST_REJECTED\\n"',
            '"POST_ACCEPTED\\n"', '"POST_EXCEPTION\\n"',
            '"UI_TASK_ENTERED\\n"', '"UI_TASK_DISPATCH\\n"',
        ):
            self.assertIn(marker, owned)
            self.assertNotIn(marker, normal)
        self.assertLess(owned.index('"UI_TASK_ENTERED\\n"'),
                        owned.index('"UI_TASK_DISPATCH\\n"'))
        self.assertLess(owned.index("if(auto ui=weak.get())"),
                        owned.index('"UI_TASK_DISPATCH\\n"'))
        self.assertIn("if(!ui->mClosing)", owned)
        self.assertIn("return queued;", owned)

    def test_test_only_worker_result_and_busy_release_trace(self):
        """Worker Post return and ticket busy release are independent of UI."""
        header = read("app/winui/file_operation_controller.h")
        controller = read("app/winui/file_operation_controller.cpp")
        commands = read("app/winui/m21_commands.cpp")
        gui = read("tests/winui/test_owned_r07_restore_runtime_gui.py")
        self.assertIn("using FileCommandWorkerTrace=", header)
        self.assertIn("FLYEXPLORER_R07_OWNED_WORKER_TRACE", commands)
        self.assertIn("ownedR07PathUnderTemp(*candidate)", commands)
        self.assertIn("ownedR07PathEqual(*expectedOriginal,request.source)", commands)
        self.assertIn("std::move(workerTrace)", commands)
        for stage in (
            "WORKER_POST_PENDING", "WORKER_POST_TRUE", "WORKER_POST_FALSE",
            "WORKER_BUSY_RELEASED", "WORKER_BUSY_NOT_RELEASED",
            "WORKER_POST_EXCEPTION",
        ):
            self.assertIn(stage, controller)
        self.assertIn("if(shared->epoch==ticket)", controller)
        self.assertIn("released=true;", controller)
        self.assertIn('check_variant(exe, "owned")', gui)
        self.assertIn(
            'worker_lines == ["WORKER_POST_PENDING", "WORKER_POST_TRUE"]', gui
        )

    def test_restore_start_rejection_is_only_test_owned_trace(self):
        source = read("app/winui/m21_commands.cpp")
        start = source.split(
            "MainWindow::StartPendingRenameRestoreForCurrentOwner(", 1
        )[1].split("bool MainWindow::RestoreCompletionContextCurrent(", 1)[0]
        self.assertIn(
            "#if defined(FLYEXPLORER_R07_OWNED_RUNTIME_TEST)", start
        )
        for stage in (
            "START_CONTEXT_NOT_CURRENT",
            "START_CANDIDATE_UNAVAILABLE",
            "START_ASYNC_BUSY",
            "START_ASYNC_STALE",
            "START_ASYNC_THREAD_FAILURE",
        ):
            self.assertIn(stage, start)
        self.assertIn("if(!RestoreCompletionContextCurrent(liveContext))", start)
        self.assertIn("if(!taken){", start)
        self.assertIn("startTakenRenameRestoreAsync(", start)
        self.assertIn("traceStartReject", start)
        self.assertNotIn("restoreRenameNoReplace(", start)

    def test_owned_restore_context_rejection_reports_exact_guard(self):
        """실기 소유권 거부를 테스트 빌드에서만 분류하고 실제 차단은 보존한다."""
        source = read("app/winui/m21_commands.cpp")
        start = source.split(
            "MainWindow::StartPendingRenameRestoreForCurrentOwner(", 1
        )[1].split("bool MainWindow::RestoreCompletionContextCurrent(", 1)[0]
        self.assertIn("if(!RestoreCompletionContextCurrent(liveContext)){", start)
        diagnostic = start.split("START_CONTEXT_NOT_CURRENT", 1)[1].split(
            "#endif", 1
        )[0]
        for stage in (
            "START_CONTEXT_CLOSING",
            "START_CONTEXT_INVALID_ORIGIN",
            "START_CONTEXT_INACTIVE_PANE",
            "START_CONTEXT_OTHER_TAB",
            "START_CONTEXT_MISSING_TAB",
            "START_CONTEXT_MISSING_PENDING",
            "START_CONTEXT_NAV_PENDING",
            "START_CONTEXT_MISSING_ROUTE",
            "START_CONTEXT_ROUTE_CHANGED",
            "START_CONTEXT_MISSING_PATH",
            "START_CONTEXT_FOLDER_CHANGED",
            "START_CONTEXT_SHELL_CHANGED",
            "START_CONTEXT_WINDOW_TAB_MISSING",
        ):
            self.assertIn(stage, diagnostic)
        self.assertIn("traceStartReject(reason)", diagnostic)
        self.assertIn(
            "return FileOperationController::StartStatus::StaleConfirmation;",
            start.split("traceStartReject(reason)", 1)[1],
        )
        guard = source.split(
            "bool MainWindow::RestoreCompletionContextCurrent(", 1
        )[1].split("void MainWindow::OnRenameRestoreCompleted(", 1)[0]
        for safety in (
            "if(mClosing||origin.side<0||origin.side>1||!origin.route",
            "state.identity!=origin.windowTabIdentity",
            "state.model.activePane!=origin.side",
            "pane.pending[origin.tab]",
            "pane.routeIds[origin.tab]!=origin.route",
            "pane.filesystemPaths[origin.tab]!=origin.visibleFolder",
            "origin.visibleShellFolder",
        ):
            self.assertIn(safety, guard)
        self.assertNotIn("!origin.windowTabIdentity", guard)
        self.assertNotIn("!liveContext.windowTabIdentity", start)
        workspace = read("app/winui/window_workspace_controller.cpp")
        self.assertIn("states_.emplace_back(0);", workspace)
        # Initial route is still nonzero even for the identity-0 WindowTab.
        model = read("src/base/explorer_ui_state.cpp")
        self.assertIn("nextRoute_=routeBase+1;", model)
        self.assertIn("pane.routeIds.push_back(nextRoute_++);", model)

    def test_owned_refresh_settlement_waits_for_exact_request(self):
        """Only the exact test-owned refresh may resume the original claim."""
        header = read("app/winui/MainWindow.xaml.h")
        commands = read("app/winui/m21_commands.cpp")
        window = read("app/winui/MainWindow.xaml.cpp")
        gui = read("tests/winui/test_owned_r07_restore_runtime_gui.py")
        self.assertIn("mOwnedR07RestoreWaitingContext", header)
        self.assertIn("mOwnedR07RestoreWaitingRequest", header)
        self.assertIn("#if defined(FLYEXPLORER_R07_OWNED_RUNTIME_TEST)", header)
        self.assertIn("pane.pending[owner.tab]!=0", commands)
        self.assertIn("pane.routeIds[owner.tab]==owner.route", commands)
        self.assertIn("pane.filesystemPaths[owner.tab]==owner.visibleFolder", commands)
        self.assertIn("owner.visibleShellFolder", commands)
        self.assertIn("mOwnedR07RestoreWaitingRequest=pane.pending[owner.tab]", commands)
        self.assertIn('"WAIT_NAV_REFRESH\\n"', commands)
        resume = commands.split(
            "void MainWindow::ResumeOwnedR07RestoreAfterRefresh(", 1
        )[1].split("bool MainWindow::RestoreCompletionContextCurrent(", 1)[0]
        for guard in (
            "request!=mOwnedR07RestoreWaitingRequest",
            "side!=mOwnedR07RestoreWaitingContext->side",
            "tab!=mOwnedR07RestoreWaitingContext->tab",
            "mOwnedR07RestoreWaitingContext.reset();",
            "!RestoreCompletionContextCurrent(context)",
            '"START_NAV_SETTLE_REJECTED\\n"',
            "StartPendingRenameRestoreForCurrentOwner(",
            '"STARTED\\n"',
            '"START_REJECTED\\n"',
        ):
            self.assertIn(guard, resume)
        self.assertLess(
            resume.index("mOwnedR07RestoreWaitingContext.reset();"),
            resume.index("StartPendingRenameRestoreForCurrentOwner("),
        )
        self.assertIn("completed.action==Action::Refresh", window)
        self.assertIn("completed.kind==Kind::Applied||completed.kind==Kind::NoChange", window)
        self.assertIn("ResumeOwnedR07RestoreAfterRefresh(", window)
        self.assertIn('["BEGIN", "WAIT_NAV_REFRESH", "STARTED", "COMPLETE_VERIFIED"]', gui)
        self.assertNotIn("OnUndo", resume)
        self.assertNotIn("OnRedo", resume)

    def test_completion_refresh_defers_only_the_notification_and_consumes_once(self):
        commands = read("app/winui/m21_commands.cpp")
        window = read("app/winui/MainWindow.xaml.cpp")
        defer = commands.split("bool MainWindow::DeferOwnedR07Completion(", 1)[1].split(
            "void MainWindow::ResumeOwnedR07CompletionAfterRefresh(", 1)[0]
        for check in (
            "ActiveWindowTab().identity!=owner.windowTabIdentity",
            "ActiveWindowTab().model.activePane!=owner.side",
            "pane.active!=owner.tab",
            "pane.routeIds[owner.tab]!=owner.route",
            "pane.filesystemPaths[owner.tab]!=owner.visibleFolder",
            "snapshot().parsingName!=owner.visibleShellFolder",
            "const auto request=pane.pending[owner.tab]",
            "mOwnedR07CompletionRequest=request",
        ):
            self.assertIn(check, defer)
        resume = commands.split(
            "void MainWindow::ResumeOwnedR07CompletionAfterRefresh(", 1)[1].split(
            "#endif", 1)[0]
        self.assertIn("request!=mOwnedR07CompletionRequest", resume)
        self.assertIn("!settled", resume)
        self.assertIn("!RestoreCompletionContextCurrent(completion.context)", resume)
        self.assertLess(resume.index("mOwnedR07DeferredCompletion.reset()"),
                        resume.index("OnRenameRestoreCompleted("))
        self.assertNotIn("startTakenRenameRestoreAsync", defer + resume)
        self.assertIn("completed.side,completed.tab,completed.request,settledOwnedRefresh", window)
        self.assertIn("completed.active&&completed.action==Action::Refresh", window)

    def test_restore_post_rejection_is_test_only_and_receipt_gated(self):
        commands = read("app/winui/m21_commands.cpp")
        gui = read("tests/winui/test_owned_r07_restore_runtime_gui.py")
        seam = commands.split("auto taken=mFileOperations.takeRenameRestoreCandidate", 1)[1].split(
            "const auto status=mFileOperations.startTakenRenameRestoreAsync(", 1)[0]
        self.assertIn("if(!taken)", seam)
        self.assertIn("#if defined(FLYEXPLORER_R07_OWNED_RUNTIME_TEST)", seam)
        self.assertIn("mOwnedR07RestoreRuntimeActive&&rejection", seam)
        self.assertIn("ownedR07PathUnderTemp(*rejection)", seam)
        self.assertIn('writeOwnedR07Trace(trace,"RESTORE_POST_REJECTED\\n",true)', seam)
        self.assertIn("return false;", seam)
        self.assertNotIn("task();", seam)
        self.assertIn('env.pop("FLYEXPLORER_R07_OWNED_REJECT_POST_TRACE", None)', gui)
        self.assertIn("run(config, reject_restore_post=True)", gui)
        self.assertIn("file_identity(original) == before_identity", gui)

    def test_runtime_completion_is_traced_once_before_owned_refresh(self):
        source = read("app/winui/m21_commands.cpp")
        callback = source.split(
            "void MainWindow::OnRenameRestoreCompleted(", 1
        )[1].split("void MainWindow::OnCreateFolder(", 1)[0]
        self.assertIn("mOwnedR07RestoreRuntimeActive=false", callback)
        self.assertEqual(callback.count("writeOwnedR07Trace("), 1)
        self.assertIn('"COMPLETE_VERIFIED\\n"', callback)
        self.assertLess(
            callback.index("writeOwnedR07Trace("),
            callback.index("QueuePidl("),
        )


if __name__ == "__main__":
    unittest.main()
