"""G01 active-pane status ownership during independent left/right native results."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
MAIN = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
NAV = (ROOT / "app/winui/shell_navigation_controller.cpp").read_text(encoding="utf-8")


class G01ActivePaneStatusContract(unittest.TestCase):
    def test_success_for_inactive_right_tab_does_not_mask_left_failure(self):
        result = MAIN.split("void MainWindow::OnNativeResult(", 1)[1].split(
            "void MainWindow::OnNativeChange(", 1)[0]
        # The active block also owns grouping-state recovery before details.
        branch = result.rsplit("if(completed.active){", 1)[1].split(
            "}else RefreshTabs(completed.side);", 1)[0]
        self.assertIn("hstring activeStatus=StatusText().Text();", branch)
        self.assertIn(
            "if(ownsAddress){",
            branch)
        self.assertIn("const bool ownsAddress=completed.side==ActiveWindowTab().model.activePane;",
                      branch)
        self.assertIn("activeStatus=completed.recovered?", branch)
        self.assertIn("Refresh(activeStatus,!ownsAddress||completed.action==Action::Refresh);", branch)
        self.assertLess(
            branch.index("hstring activeStatus=StatusText().Text();"),
            branch.index("if(ownsAddress){"))
        self.assertLess(
            branch.index("if(ownsAddress){"),
            branch.index("Refresh(activeStatus,!ownsAddress||completed.action==Action::Refresh);"))
        self.assertNotIn("Refresh(completed.recovered?", branch)

    def test_watcher_refresh_does_not_overwrite_other_panes_status(self):
        change = MAIN.split("void MainWindow::OnNativeChange(", 1)[1].split(
            "void MainWindow::RefreshTabs(", 1)[0]
        dispatch = "mShellNavigation->handleChange(model,route,token)"
        owner = "pane.routeIds[pane.active]!=route"
        self.assertIn(dispatch, change)
        self.assertIn(owner, change)
        self.assertLess(change.index(dispatch), change.index(owner))
        self.assertEqual(change.count("->handleChange("), 1)
        self.assertIn("const auto side=model.activePane;", change)
        self.assertIn("pane.active>=pane.routeIds.size()", change)
        self.assertIn("Change::Queued", change)
        self.assertIn("Change::InvalidTarget", change)
        self.assertIn("Change::SubmitFailed", change)
        self.assertGreater(change.index("StatusText().Text("), change.index(owner))

    def test_controller_active_is_tab_specific_not_current_pane(self):
        self.assertIn("completed.active=tab==pane.active;", NAV)
        self.assertIn("for(int side=0;side<2;++side)", NAV)


if __name__ == "__main__":
    unittest.main()
