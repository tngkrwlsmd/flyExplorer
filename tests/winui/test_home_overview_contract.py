"""PX02 unified Home overview: bounded source-level behavioral contracts.

No real filesystem/home-profile scan or GUI test happens in this module.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8-sig")


class HomeOverviewContracts(unittest.TestCase):
    def test_home_open_uses_only_a_current_bookmark_button(self):
        code=read("app/winui/m19_features.cpp")
        callback=code.split("button.Click([weak,target,name",1)[1].split("pinned.Append(button)",1)[0]
        membership=callback.index("HomePinnedItems().Children().IndexOf(button,index)")
        self.assertLess(callback.index("HomeOverviewPanel().Visibility()"),membership)
        self.assertLess(callback.index("identity!=ownerWindow"),membership)
        self.assertLess(callback.index("activePane!=ownerPane"),membership)
        self.assertLess(membership,callback.index("ui->mBookmarks.items()"))
        self.assertLess(membership,callback.index("ui->OpenBookmarkFolder(target)"))

    def test_one_accessible_home_view_contains_all_three_sources(self):
        xaml = read("app/winui/MainWindow.xaml")
        begin = xaml.index('x:Name="HomeOverviewPanel"')
        end = xaml.index('x:Name="BookmarkPanel"', begin)
        home = xaml[begin:end]
        for token in (
            'Visibility="Collapsed" MaxHeight="280"',
            'AutomationProperties.Name="홈 대시보드 · 북마크와 세션 활동"',
            'x:Name="HomePinnedItems"',
            'x:Name="HomeRecentItems"',
            'x:Name="HomeFrequentItems"',
            'x:Name="HomeActivityPrivacyText"',
            'x:Name="HomePinnedStatus"',
            'Click="OnHomeFolderClicked"',
            'Click="OnHomeManageBookmarksClicked"',
            'Click="OnHomeManageActivityClicked"',
        ):
            self.assertIn(token, home)
        self.assertNotIn('IsChecked="True"', home)
        self.assertNotIn('WebView', home)

    def test_compact_home_reflows_after_open_and_window_restore(self):
        xaml = read("app/winui/MainWindow.xaml")
        main = read("app/winui/MainWindow.xaml.cpp")
        header = read("app/winui/MainWindow.xaml.h")
        home = xaml.split('x:Name="HomeOverviewPanel"', 1)[1].split(
            'x:Name="BookmarkPanel"', 1)[0]
        self.assertIn('SizeChanged="OnHomeOverviewSizeChanged"', home)
        self.assertIn('VerticalScrollBarVisibility="Auto"', home)
        self.assertIn("void OnHomeOverviewSizeChanged(", header)
        resize = main.split("void MainWindow::OnShellSizeChanged(", 1)[1].split(
            "void MainWindow::OnHomeOverviewSizeChanged(", 1)[0]
        self.assertIn("OnHomeOverviewSizeChanged(nullptr,args);", resize)
        layout = main.split("void MainWindow::OnHomeOverviewSizeChanged(", 1)[1].split(
            "void MainWindow::OpenFolderInNewPaneTab(", 1)[0]
        for token in ("mClosing||!home||home.Visibility()!=Visibility::Visible",
                      "root.ActualHeight()<=0", "root.RowDefinitions()",
                      "if(i!=4&&i!=7)", "rows.GetAt(i).ActualHeight()",
                      "constexpr double minimumFilePane=160.0;",
                      "root.ActualHeight()-chrome-minimumFilePane,0.0,280.0",
                      "std::abs(home.MaxHeight()-maximum)>0.5"):
            self.assertIn(token, layout)
        for forbidden in ("AppWindow().Resize", "OpenFolder(", "mRecentActivity.enable",
                          "std::filesystem", "SetWindowPos"):
            self.assertNotIn(forbidden, layout)

    def test_home_entry_points_share_one_view_and_preserve_folder_navigation(self):
        main = read("app/winui/MainWindow.xaml.cpp")
        features = read("app/winui/m19_features.cpp")
        header = read("app/winui/MainWindow.xaml.h")
        self.assertIn("if(target==0)ui->ShowHomeOverview();", main)
        self.assertIn("ShowHomeOverview();", main.split(
            "void MainWindow::OnHomeClicked(", 1)[1].split(
            "void MainWindow::OnDocumentsClicked(", 1)[0])
        self.assertIn("HomeOverviewPanel().Visibility(Visibility::Collapsed);",
                      main.split("bool MainWindow::OpenFolder(", 1)[1].split(
                          "void MainWindow::ActivatePane(", 1)[0])
        for signature in ("void ShowHomeOverview();", "void RefreshHomeOverview();",
                          "void OpenRecentActivityFilePath(std::wstring const& path);"):
            self.assertIn(signature, header)
        home = features.split("void MainWindow::ShowHomeOverview(){", 1)[1].split(
            "void MainWindow::RefreshHomeOverview(){", 1)[0]
        for token in (
            "BookmarkPanel().Visibility(Visibility::Collapsed);",
            "RecentActivityPanel().Visibility(Visibility::Collapsed);",
            "WorkspacePanel().Visibility(Visibility::Collapsed);",
            "CloseSearchPanel();",
            "FilterRulePanel().Visibility(Visibility::Collapsed);",
            "HomeOverviewPanel().Visibility(Visibility::Visible);",
            "RefreshHomeOverview();",
            "OpenFolder(HomePath().native());",
            "OnToggleBookmarks(nullptr,RoutedEventArgs{nullptr});",
            "OnToggleRecentActivity(nullptr,RoutedEventArgs{nullptr});",
        ):
            self.assertIn(token, home)

    def test_bounded_tiles_validate_stale_bookmarks_and_session_folders(self):
        features = read("app/winui/m19_features.cpp")
        home = features.split("void MainWindow::RefreshHomeOverview(){", 1)[1].split(
            "void MainWindow::RefreshRecentActivityPanel(", 1)[0]
        for token in (
            "constexpr std::size_t kPreview=4;",
            "const auto pinnedLimit=(std::min)(bookmarks.size(),kPreview);",
            "const auto fileLimit=(std::min)(recent.size(),kPreview);",
            "const auto folderLimit=(std::min)(frequent.size(),kPreview);",
            "const auto weak=get_weak();",
            "item.path==target&&item.name==name",
            "if(found==current.end())",
            "if(found==folders.end())",
            "HomeOverviewPanel().Visibility()!=Visibility::Visible",
            "ui->OpenRecentActivityFilePath(path);",
            "ui->OpenFolder(target);",
            "HomePinnedItems().Children();",
            "HomeRecentItems().Children();",
            "HomeFrequentItems().Children();",
        ):
            self.assertIn(token, home)
        self.assertNotIn("std::filesystem::exists(", home)
        self.assertNotIn("SHAddToRecentDocs(", home)
        self.assertNotIn("DeleteFileW(", home)
        self.assertNotIn("CreateProcessW(", home)

    def test_recent_files_use_existing_guarded_async_opener(self):
        features = read("app/winui/m19_features.cpp")
        body = features.split("void MainWindow::OpenRecentActivityFilePath(", 1)[1].split(
            "void MainWindow::OnOpenRecentActivityFolder(", 1)[0]
        for token in (
            "!mRecentActivity.enabled()",
            "mFileOperations.busy()",
            "RecentActivityController::acceptable(path)",
            "std::find(recent.begin(),recent.end(),path)==recent.end()",
            "const auto context=FileOperationContext(side);",
            "mFileOpen.request(path,DispatcherQueue(),",
            "ui->ActiveWindowTab().identity!=context.windowTabIdentity",
            "live.tab==context.tab&&live.route==context.route",
            "live.visibleFolder==context.visibleFolder",
            "ui->mRecentActivity.canRecordOpenedFile(historyTicket)&&",
            "std::find(recentNow.begin(),recentNow.end(),path)!=recentNow.end()",
            "if(result==Open::Result::Opened&&historyCurrent)",
            "ui->mRecentActivity.recordFile(path);",
            "ui->RefreshHomeOverview();",
        ):
            self.assertIn(token, body)
        legacy = features.split("void MainWindow::OnOpenRecentActivityFile(", 1)[1].split(
            "void MainWindow::OpenRecentActivityFilePath(", 1)[0]
        self.assertIn("OpenRecentActivityFilePath(path);", legacy)
        self.assertIn("unbox_value<hstring>(display.Content())!=hstring(path)", legacy)

    def test_history_privacy_defaults_off_and_other_panels_hide_home(self):
        model = read("app/winui/recent_activity_controller.h")
        features = read("app/winui/m19_features.cpp")
        bookmark = read("app/winui/bookmark_features.cpp")
        filter_source = read("app/winui/filter_rule_features.cpp")
        self.assertIn("bool enabled_=false;", model)
        self.assertIn("if(!yes)clear();", model)
        self.assertIn("void clear() noexcept", model)
        home = features.split("void MainWindow::RefreshHomeOverview(){", 1)[1].split(
            "void MainWindow::RefreshRecentActivityPanel(", 1)[0]
        self.assertLess(home.index("if(!mRecentActivity.enabled()){"),
                        home.index("const auto& recent=mRecentActivity.files();"))
        self.assertIn("기록 꺼짐 · 기존 활동을 읽지 않고", home)
        self.assertIn("if(recent.empty())appendEmpty(", home)
        self.assertIn("if(frequent.empty())appendEmpty(", home)
        self.assertIn("L\"기록 켜짐 · 최근 파일 \"", home)
        search_toggle = features.split("void MainWindow::OnToggleSearch(",1)[1].split(
            "\n}",1)[0]
        self.assertIn("ShowSearchPanel();",search_toggle)
        for name in ("OnToggleRecentActivity", "OnToggleWorkspaces",
                     "ShowSearchPanel"):
            section = features.split(f"void MainWindow::{name}(", 1)[1].split(
                "\n}", 1)[0]
            self.assertIn("HomeOverviewPanel().Visibility(Visibility::Collapsed);",
                          section)
        for part in (bookmark, filter_source):
            self.assertIn("HomeOverviewPanel().Visibility(Visibility::Collapsed);", part)
        self.assertIn("if(HomeOverviewPanel().Visibility()==Visibility::Visible)",
                      bookmark)
        self.assertIn("if(HomeOverviewPanel().Visibility()==Visibility::Visible)",
                      features)


    def test_owned_home_scrolls_to_privacy_status_before_assertion(self):
        probe = (ROOT / "tests/winui/test_home_overview_gui.py").read_text(encoding="utf-8")
        start = probe.index("        def set_home_scroll(")
        end = probe.index("        eventually(lambda: str(start)", start)
        block = probe[start:end]
        self.assertLess(block.index("owner_pid(hwnd) == app.pid"),
                        block.index("scroll.SetScrollPercent"))
        self.assertIn("panel.element_info.process_id == app.pid", block)
        self.assertIn('element("HomeActivityPrivacyText")', block)
        self.assertLess(block.index("if not target.exists(timeout=.2):"),
                        block.index("set_home_scroll(100)"))
        self.assertIn("set_home_scroll(0)", block)
        self.assertIn('home_privacy("기록 꺼짐")', probe)
        self.assertIn('home_privacy("기록 켜짐")', probe)

    def test_recent_tiles_must_still_belong_to_their_live_sections(self):
        source = read("app/winui/m19_features.cpp")
        home = source.split("void MainWindow::RefreshHomeOverview()", 1)[1].split(
            "void MainWindow::", 1)[0]
        recents = home.split("for(std::size_t i=0;i<fileLimit", 1)[1].split(
            "recentButtons.Append(button)", 1)[0]
        folders = home.split("for(std::size_t i=0;i<folderLimit", 1)[1].split(
            "frequentButtons.Append(button)", 1)[0]
        for block, section, action in (
            (recents, "HomeRecentItems", "OpenRecentActivityFilePath(path)"),
            (folders, "HomeFrequentItems", "OpenFolder(target)"),
        ):
            self.assertIn("sender.try_as<Button>()", block)
            owns = block.index(section + "().Children().IndexOf(button,index)")
            self.assertLess(owns, block.index(action))


if __name__ == "__main__":
    unittest.main()
