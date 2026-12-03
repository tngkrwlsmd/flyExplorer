"""Ownership contract for a coalesced filesystem watcher refresh."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class DirectoryWatchRefreshContract(unittest.TestCase):
    def test_pending_change_belongs_only_to_original_watcher_request(self):
        source = (ROOT / "app/winui/shell_navigation_controller.cpp").read_text(encoding="utf-8")
        handler = source.split("ShellNavigationController::handleChange(", 1)[1].split(
            "ShellNavigationController::takeDeferredWatchChange(", 1)[0]
        self.assertIn("token!=watchTokens_[side]", handler)
        self.assertIn("watchedDirectory_[side]&&pending==refreshRequests_[side]", handler)
        self.assertLess(handler.index("refreshDirty_[side]=true"), handler.index("submitActive("))
        self.assertIn("if(watchedDirectory_[side])refreshRequests_[side]=request;", handler)
        self.assertIn("std::exchange(refreshDirty_[side],false)", source)

    def test_normal_completion_and_new_navigation_take_priority(self):
        main = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        dispatch = main.split("auto deferred=ui->mShellNavigation->takeDeferredWatchChange(", 1)[1].split(
            'TraceG01OwnedStartup(queued?', 1)[0]
        self.assertLess(dispatch.index("ui->OnNativeResult("),
                        dispatch.index("ui->mShellNavigation->replayDeferredWatchChange("))
        self.assertIn("!ui->mClosing&&deferred.route", dispatch)
        self.assertIn("!ui->mWorkspaceRestore.active(deferred.side)", dispatch)
        source = (ROOT / "app/winui/shell_navigation_controller.cpp").read_text(encoding="utf-8")
        replay = source.split("ShellNavigationController::replayDeferredWatchChange(", 1)[1].split(
            "ShellNavigationController::forget(", 1)[0]
        for guard in ("!model.split", "watchedRoutes_[side]!=change.route",
                      "pane.pending[pane.active]", "pane.filesystemPaths[pane.active]!=change.path"):
            self.assertIn(guard, replay)
        self.assertEqual(replay.count("handleChange("), 1)


if __name__ == "__main__":
    unittest.main()
