"""F07 source and host C++ contracts; no Windows GUI execution."""
from pathlib import Path
import unittest
import shutil
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
def source(path):
    return (ROOT/path).read_text(encoding="utf-8-sig")

class RecentActivityContracts(unittest.TestCase):
    def test_bounded_opt_in_and_zero_persistence(self):
        model=source("app/winui/recent_activity_controller.h")
        for token in ("kMaxRecentFiles=16","kMaxFolders=16","bool enabled_=false",
                      "if(!yes)clear();","void clear() noexcept",
                      "if(!enabled_||!acceptable(path))return;",
                      "recordFile(std::wstring const& path)",
                      "recordFolder(std::wstring const& path)",
                      "std::filesystem::path path(name);",
                      "path.lexically_normal().native()==name"):
            self.assertIn(token,model)
        for forbidden in ("CreateFile", "WriteFile", "RegSetValue", "SHAddToRecentDocs",
                          "std::thread", "ifstream", "ofstream"):
            self.assertNotIn(forbidden,model)

    def test_px02_history_off_empty_and_populated_have_distinct_accessible_states(self):
        xaml=source("app/winui/MainWindow.xaml")
        features=source("app/winui/m19_features.cpp")
        model=source("app/winui/recent_activity_controller.h")
        ui=xaml.split('x:Name="RecentActivityPanel"',1)[1].split(
            'x:Name="FilterRulePanel"',1)[0]
        refresh=features.split("void MainWindow::RefreshRecentActivityPanel(bool preserveSelection){",1)[1].split(
            "void MainWindow::OnToggleRecentActivity(",1)[0]
        for term in (
            'x:Name="RecentActivityStateText"',
            'AutomationProperties.Name="최근 활동 기록 상태"',
            '기록 꺼짐 · 파일 및 폴더 활동을 수집하지 않습니다.',
        ):
            self.assertIn(term,ui)
        for term in (
            'const bool enabled=mRecentActivity.enabled();',
            'RecentActivityFiles().IsEnabled(enabled&&!recent.empty());',
            'RecentActivityFolders().IsEnabled(enabled&&!frequent.empty());',
            'RecentActivityClearButton().IsEnabled(',
            'enabled&&(!recent.empty()||!frequent.empty()));',
            'if(!enabled)',
            'else if(recent.empty()&&frequent.empty())',
            '기록 켜짐 · 이 세션에 저장된 활동이 아직 없습니다.',
            '기록 켜짐 · 최근 파일 ',
            'std::to_wstring(recent.size())',
            'std::to_wstring(frequent.size())',
            'RecentActivityStateText().Text(hstring(state));',
            'RecentActivityOpenFileButton().IsEnabled(false);',
            'RecentActivityOpenFolderButton().IsEnabled(false);',
        ):
            self.assertIn(term,refresh)
        self.assertLess(
            refresh.index('const bool enabled=mRecentActivity.enabled();'),
            refresh.index('RecentActivityStateText().Text(hstring(state));'))
        # Do not count a disabled/empty control as consent or silently enable
        # persistence or scan outside this application's explicit session.
        self.assertIn('bool enabled_=false;',model)
        self.assertIn('if(!yes)clear();',model)
        self.assertNotIn('CreateFile',model)
        for operation in (
            'void MainWindow::OnToggleRecentActivity(',
            'void MainWindow::OnRecentActivityOptInClicked(',
            'void MainWindow::OnClearRecentActivity(',
        ):
            handler=features.split(operation,1)[1].split('}\n',1)[0]
            self.assertIn('RefreshRecentActivityPanel();',handler)

    def test_individual_removal_is_memory_only_and_matches_visible_selection(self):
        model=source("app/winui/recent_activity_controller.h")
        xaml=source("app/winui/MainWindow.xaml")
        header=source("app/winui/MainWindow.xaml.h")
        features=source("app/winui/m19_features.cpp")
        for token in ("bool removeFile(std::wstring const& path)",
                      "bool removeFolder(std::wstring const& path)",
                      "files_.erase(it);", "folders_.erase(it);",
                      "if(!enabled_||!acceptable(path))return false;"):
            self.assertIn(token,model)
        for name,handler in (("RecentActivityRemoveFileButton","OnRemoveRecentActivityFile"),
                             ("RecentActivityRemoveFolderButton","OnRemoveRecentActivityFolder")):
            self.assertIn('x:Name="'+name+'"',xaml)
            self.assertIn('Click="'+handler+'"',xaml)
            self.assertIn("void "+handler+"(",header)
            self.assertIn("void MainWindow::"+handler+"(",features)
            self.assertIn(name+"().IsEnabled(false)",features)
        removal=features.split("void MainWindow::OnRemoveRecentActivityFile(",1)[1].split(
            "void MainWindow::OnOpenRecentActivityFile(",1)[0]
        for token in ("RecentActivityPanel().Visibility()!=Visibility::Visible",
                      "unbox_value<hstring>(row.Content())!=hstring(path)",
                      'std::to_wstring(item.visits)+L"회 · "+item.path',
                      "mRecentActivity.removeFile(path)",
                      "mRecentActivity.removeFolder(item.path)",
                      "RefreshRecentActivityPanel()"):
            self.assertIn(token,removal)
        for forbidden in ("DeleteFile", "RemoveDirectory", "Recycle",
                          "CreateFileW", "std::filesystem::remove"):
            self.assertNotIn(forbidden,removal+model)

    def test_only_accepted_navigation_and_file_launch_are_recorded(self):
        main=source("app/winui/MainWindow.xaml.cpp")
        transfer=source("app/winui/m22_transfers.cpp")
        navigation=main.split("void MainWindow::OnNativeResult(",1)[1].split(
            "void MainWindow::OnNativeChange(",1)[0]
        self.assertIn("completed.kind==Kind::Applied&&completed.active&&",navigation)
        self.assertIn("!continuation&&completed.action!=Action::Refresh",navigation)
        self.assertIn("const auto& path=pane.filesystemPaths[pane.active];",
                      navigation)
        self.assertIn("mRecentActivity.recordFolder(path);",navigation)
        self.assertLess(navigation.index("const auto& path=pane.filesystemPaths[pane.active];"),
                        navigation.index("mRecentActivity.recordFolder(path);"))
        activation=main.split("void MainWindow::OpenSelectedFolder(int side)",1)[1].split(
            "void MainWindow::OnLeftFileDoubleTapped(",1)[0]
        self.assertIn("ui->ActiveWindowTab().identity!=context.windowTabIdentity",activation)
        self.assertIn("if(result==Result::Opened&&",activation)
        self.assertIn("mRecentActivity.recordFile(openedPath)",activation)
        self.assertIn("if(result==Result::Opened&&",transfer)
        self.assertIn("mRecentActivity.recordFile(openedPath)",transfer)

    def test_async_recent_open_completion_is_owned_by_original_workspace(self):
        code=source("app/winui/m19_features.cpp")
        completion=code.split("void MainWindow::OpenRecentActivityFilePath(",1)[1].split(
            "void MainWindow::OnOpenRecentActivityFolder(",1)[0].split(
            "](Open::Result result){",1)[1]
        self.assertIn("if(!ui||ui->mClosing)return;",completion)
        self.assertIn("ui->mRecentActivity.recordFile(path);",completion)
        for token in (
            "ui->ActiveWindowTab().identity!=context.windowTabIdentity",
            "ui->ActiveWindowTab().model.activePane!=context.side",
            "live.tab!=context.tab",
            "live.route!=context.route",
            "live.visibleFolder!=context.visibleFolder",
        ):
            self.assertIn(token,completion)
        self.assertLess(completion.index("live.visibleFolder!=context.visibleFolder"),
                        completion.index("switch(result)"))
        self.assertLess(completion.index("live.visibleFolder!=context.visibleFolder"),
                        completion.index("ui->RefreshRecentActivityPanel(true);"))
        # Opt-out still prevents a successful late open from recreating history.
        model=source("app/winui/recent_activity_controller.h")
        self.assertIn("if(!enabled_||!acceptable(path))return;",model)

    def test_leaving_the_origin_panel_syncs_history_without_overwriting_status(self):
        code=source("app/winui/m19_features.cpp")
        launch=code.split("void MainWindow::OpenRecentActivityFilePath(",1)[1].split(
            "void MainWindow::OnOpenRecentActivityFolder(",1)[0]
        request,completion=launch.split("](Open::Result result){",1)
        self.assertIn("const bool fromHome=HomeOverviewPanel().Visibility()==Visibility::Visible;",request)
        self.assertIn("const auto viewRevision=mRecentActivityViewRevision;",request)
        self.assertIn(",viewRevision,historyTicket",request)
        for opener,refresh in (("ShowHomeOverview","RefreshHomeOverview"),
                               ("OnToggleRecentActivity","RefreshRecentActivityPanel")):
            with self.subTest(opener=opener):
                show=code.split("void MainWindow::"+opener+"(",1)[1].split(
                    "void MainWindow::",1)[0]
                self.assertLess(show.index("++mRecentActivityViewRevision;"),
                                show.index(refresh+"();"))
                repaint=code.split("void MainWindow::"+refresh+"(",1)[1].split(
                    "void MainWindow::",1)[0]
                self.assertNotIn("++mRecentActivityViewRevision",repaint)
        self.assertIn(
            "const bool sourceVisible=ui->mRecentActivityViewRevision==viewRevision&& "
            "(fromHome ? ui->HomeOverviewPanel().Visibility()==Visibility::Visible "
            ": ui->RecentActivityPanel().Visibility()==Visibility::Visible);",
            " ".join(completion.split()))
        guard=completion.index("if(!sourceVisible||!historyCurrent)return;")
        self.assertLess(completion.index("ui->mRecentActivity.recordFile(path);"),guard)
        self.assertLess(guard,completion.index("switch(result)"))
        self.assertLess(completion.index("if(result==Open::Result::Opened&&historyCurrent){"),guard)
        self.assertLess(completion.index("ui->RefreshRecentActivityPanel(true);"),guard)
        self.assertLess(completion.index("ui->RefreshHomeOverview();"),guard)
        self.assertIn("else if(ui->RecentActivityPanel().Visibility()==Visibility::Visible)",completion)
        self.assertIn("if(keepFile>=0)RecentActivityFiles().SelectedIndex(keepFile);",code)
        self.assertIn("if(keepFolder>=0)RecentActivityFolders().SelectedIndex(keepFolder);",code)

    def test_folder_selection_depends_on_path_not_visit_count(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        code=source("app/winui/m19_features.cpp")
        start=code.index("void MainWindow::RefreshRecentActivityPanel(bool preserveSelection){")
        end=code.index("    const bool enabled=mRecentActivity.enabled();",start)
        navigation=source("app/winui/MainWindow.xaml.cpp")
        completion=navigation.split("mRecentActivity.recordFolder(path);",1)[1]
        refresh=completion[completion.index("            if(RecentActivityPanel()"):
                           completion.index("            if(HomeOverviewPanel()")]
        fixture=r"""
#include <utility>
#include <string>
#include <vector>
using hstring=std::wstring;
struct Value { hstring data; explicit operator bool()const{return !data.empty();} };
Value box_value(hstring text){return {std::move(text)};}
template<class T> T unbox_value(Value const& value){return value.data;}
struct ComboBoxItem {
    Value content,tag;
    Value Content()const{return content;}
    Value Tag()const{return tag;}
    void Content(Value v){content=std::move(v);}
    void Tag(Value v){tag=std::move(v);}
    explicit operator bool()const{return static_cast<bool>(content);}
    template<class T>T try_as()const{return *this;}
};
enum class Visibility { Visible, Collapsed };
struct ActivityPanel {
    bool visible=true;
    auto Visibility()const {return visible?::Visibility::Visible : ::Visibility::Collapsed;}
};
struct ComboBox {
    std::vector<ComboBoxItem> rows;
    int selected=-1;
    ComboBoxItem SelectedItem()const{return selected<0?ComboBoxItem{}:rows.at(selected);}
    struct View {
        std::vector<ComboBoxItem>& rows;
        void Clear(){rows.clear();}
        auto Size()const{return rows.size();}
        void Append(ComboBoxItem row){rows.push_back(std::move(row));}
    };
    View Items(){return{rows};}
};
struct MainWindow {
    ComboBox file,folder;
    ActivityPanel panel;
    ActivityPanel RecentActivityPanel(){return panel;}
    void OnAppliedFolder(){
""" + refresh + r"""
    }
    struct History {
        struct Entry{int visits;hstring path;};
        std::vector<Entry> entries{{2,L"C:/alpha"},{1,L"C:/other · folder"}};
        std::vector<hstring> recent{L"C:/file.txt"};
        auto const& files()const{return recent;}
        auto const& folders()const{return entries;}
    } mRecentActivity;
    ComboBox& RecentActivityFiles(){return file;}
    ComboBox& RecentActivityFolders(){return folder;}
    void RefreshRecentActivityPanel(bool=false);
};
""" + code[start:end] + r"""
    file.selected=keepFile;
    folder.selected=keepFolder;
}
int main(){
    MainWindow w;
    w.RefreshRecentActivityPanel(false);
    w.file.selected=0;
    w.folder.selected=1;
    w.mRecentActivity.entries={{4,L"C:/other · folder"},{2,L"C:/alpha"}};
    w.OnAppliedFolder();
    if(w.folder.selected!=0||w.file.selected!=0)return 1;
    w.mRecentActivity.entries={{5,L"D:/other · folder"},{2,L"C:/alpha"}};
    w.RefreshRecentActivityPanel(true);
    if(w.folder.selected!=-1||w.file.selected!=0)return 2;
    w.folder.selected=0;
    w.panel.visible=false;
    w.mRecentActivity.entries={{6,L"F:/unrelated"}};
    w.OnAppliedFolder();
    if(w.folder.rows.size()!=2||w.folder.selected!=0||w.file.selected!=0)return 4;
    w.RefreshRecentActivityPanel(false);
    if(w.folder.selected!=-1||w.file.selected!=-1)return 3;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-recent-folder-") as folder:
            root=Path(folder)
            unit=root/"selection.cpp"
            unit.write_text(fixture,encoding="utf-8")
            exe=root/"probe"
            built=subprocess.run([compiler,"-std=c++20",str(unit),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,f"recent folder identity case {ran.returncode}")

    def test_async_recent_open_does_not_reset_a_newer_selection(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        code=source("app/winui/m19_features.cpp")
        callback=code.split("](Open::Result result){")[-1]
        start=callback.index("            if(result==Open::Result::Opened&&historyCurrent){")
        end=callback.index("            if(!sourceVisible||!historyCurrent)return;",start)
        fixture=r"""
enum class Visibility { Visible, Collapsed };
struct Panel { ::Visibility state; ::Visibility Visibility()const{return state;} };
struct Open { enum class Result {Opened, Failed}; };
struct Ui {
    Panel home{Visibility::Collapsed},recent{Visibility::Visible};
    int selectedFile=2,selectedFolder=1,homeRefreshes=0,recentRefreshes=0;
    auto HomeOverviewPanel() const{return home;}
    auto RecentActivityPanel() const{return recent;}
    void RefreshHomeOverview(){++homeRefreshes;}
    void RefreshRecentActivityPanel(bool preserve){
        ++recentRefreshes;
        if(!preserve)selectedFile=selectedFolder=-1;
    }
};
void refresh(Ui* ui,[[maybe_unused]] bool sourceVisible,bool historyCurrent,Open::Result result){
""" + callback[start:end] + r"""
}
int main(){
    Ui same;
    refresh(&same,true,true,Open::Result::Opened);
    if(same.recentRefreshes!=1||same.selectedFile!=2||same.selectedFolder!=1)return 1;
    Ui different;
    refresh(&different,false,true,Open::Result::Opened);
    if(different.recentRefreshes!=1||different.selectedFile!=2||different.selectedFolder!=1)return 2;
    refresh(&same,true,false,Open::Result::Opened);
    refresh(&same,true,true,Open::Result::Failed);
    if(same.recentRefreshes!=1)return 3;
    same.home.state=Visibility::Visible;
    refresh(&same,true,true,Open::Result::Opened);
    if(same.homeRefreshes!=1||same.recentRefreshes!=1)return 4;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-recent-selection-") as folder:
            root=Path(folder)
            unit=root/"selection.cpp"
            unit.write_text(fixture,encoding="utf-8")
            exe=root/"probe"
            built=subprocess.run([compiler,"-std=c++20",str(unit),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=40)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,f"late recent completion case {ran.returncode}")

    def test_async_recent_open_preserves_explicit_history_removal(self):
        code=source("app/winui/m19_features.cpp")
        completion=code.split("void MainWindow::OpenRecentActivityFilePath(",1)[1].split(
            "void MainWindow::OnOpenRecentActivityFolder(",1)[0]
        # A successful operation can outlive a user removal or opt-out.
        # Only an entry still explicitly present may be promoted again.
        for guard in (
            "const auto& recentNow=ui->mRecentActivity.files();",
            "ui->mRecentActivity.canRecordOpenedFile(historyTicket)&&",
            "std::find(recentNow.begin(),recentNow.end(),path)!=recentNow.end();",
            "if(result==Open::Result::Opened&&historyCurrent)",
        ):
            self.assertIn(guard,completion)
        self.assertLess(completion.index("const bool historyCurrent="),
                        completion.index("ui->mRecentActivity.recordFile(path);"))
        self.assertLess(completion.index("const bool historyCurrent="),
                        completion.index("ui->RefreshRecentActivityPanel(true);"))
        self.assertLess(completion.index("if(!sourceVisible||!historyCurrent)return;"),
                        completion.index("switch(result)"))
        model=source("app/winui/recent_activity_controller.h")
        self.assertIn("if(!yes)clear();",model)
        self.assertIn("files_.clear();",model)
        self.assertIn("files_.erase(it);",model)

    def test_all_async_file_openers_require_history_consent_from_request_time(self):
        for path, signature, boundary in (
            ("app/winui/MainWindow.xaml.cpp",
             "void MainWindow::OpenSelectedFolder(int side)",
             "void MainWindow::OnLeftFileDoubleTapped("),
            ("app/winui/m22_transfers.cpp", "void MainWindow::OpenSelectedWith(",
             "void MainWindow::ShowAppFileContextMenu("),
            ("app/winui/m19_features.cpp",
             "void MainWindow::OpenRecentActivityFilePath(",
             "void MainWindow::OnOpenRecentActivityFolder("),
        ):
            with self.subTest(path=path):
                body=source(path).split(signature,1)[1].split(boundary,1)[0]
                start=body.index("const auto historyTicket=mRecentActivity.fileHistoryTicket();")
                request=body.index("mFileOpen.request(")
                capture=body.index("](Open::Result result)")
                captures=body[:capture].rsplit("[",1)[1].split(",")
                consent=body.index("ui->mRecentActivity.canRecordOpenedFile(historyTicket)")
                record=body.index("ui->mRecentActivity.recordFile(")
                self.assertLess(start,request)
                self.assertLess(request,capture)
                self.assertIn("historyTicket", [item.strip() for item in captures])
                self.assertLess(capture,consent)
                self.assertLess(consent,record)
                self.assertEqual(body.count("ui->mRecentActivity.recordFile("),1)
        model=source("app/winui/recent_activity_controller.h")
        for token in ("return enabled_?fileHistoryGeneration_:0;",
                      "return ticket!=0&&ticket==fileHistoryTicket();",
                      "fileHistoryGeneration_=1;",
                      "if(!yes)clear();"):
            self.assertIn(token,model)
        clear=model.split("void clear() noexcept",1)[1].split("}",1)[0]
        self.assertIn("++fileHistoryGeneration_;",clear)
        remove=model.split("bool removeFile(",1)[1].split("void recordFolder(",1)[0]
        self.assertLess(remove.index("files_.erase(it);"),
                        remove.index("++fileHistoryGeneration_;"))

    def test_explicit_controls_and_existing_async_reopen(self):
        xaml=source("app/winui/MainWindow.xaml")
        header=source("app/winui/MainWindow.xaml.h")
        features=source("app/winui/m19_features.cpp")
        for action in ("OnToggleRecentActivity", "OnRecentActivityOptInClicked",
                       "OnClearRecentActivity", "OnOpenRecentActivityFile",
                       "OnOpenRecentActivityFolder", "OnRecentActivitySelectionChanged"):
            self.assertIn(action,xaml)
            self.assertIn(action,header)
        self.assertIn("RecentActivityOptIn().IsChecked().GetBoolean()",features)
        self.assertIn("mRecentActivity.enable(",features)
        self.assertIn("mRecentActivity.clear();",features)
        self.assertIn("mFileOpen.request(path,DispatcherQueue()",features)
        self.assertIn("QueuePath(ActiveWindowTab().model.activePane,entry.path)",features)
        self.assertIn("ui->ActiveWindowTab().identity!=context.windowTabIdentity",features)
        self.assertIn("unbox_value<hstring>(display.Content())",features)
        self.assertIn("RecentActivityPanel().Visibility(Visibility::Collapsed);",
                      source("app/winui/bookmark_features.cpp"))
        self.assertIn("RecentActivityPanel().Visibility(Visibility::Collapsed);",
                      source("app/winui/filter_rule_features.cpp"))

if __name__=="__main__":
    unittest.main()
