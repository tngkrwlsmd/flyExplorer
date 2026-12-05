#include "pch.h"
#include "MainWindow.xaml.h"
#include <winrt/Microsoft.UI.Windowing.h>
#include <winrt/Windows.Graphics.h>
#include <shellapi.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cwchar>
#include <memory>
#include <thread>
#include <utility>
#include <winrt/Windows.System.h>
#include <winrt/Microsoft.UI.Xaml.Automation.h>
#include <filesystem>
using namespace winrt;
using namespace Microsoft::UI::Xaml;
using namespace Microsoft::UI::Xaml::Controls;
namespace winrt::FlyExplorer::implementation {
using SearchController=fxfile::previewsearch::SearchController;
namespace {
bool absoluteFile(std::wstring const& path) {
    if(path.size()<3||path.size()>32700 ||
       path.find_first_of(L"\"\r\n")!=std::wstring::npos ||
       path.find(L'\0')!=std::wstring::npos)return false;
    // Drive-root absolute or absolute UNC. Never let a child silently
    // resolve a relative user snapshot against its EXE working directory.
    return ((path[1]==L':' && (path[2]==L'\\'||path[2]==L'/')) ||
            (path[0]==L'\\' && path[1]==L'\\'));
}
std::wstring ownExecutable() {
    wchar_t buffer[32768]{};
    const auto n=::GetModuleFileNameW(nullptr,buffer,
                                     static_cast<DWORD>(_countof(buffer)));
    return n&&n<_countof(buffer)?
           std::wstring(buffer,n):std::wstring{};
}
SearchController::Post searchPost(
    Microsoft::UI::Dispatching::DispatcherQueue const& dispatch)
{
    return [dispatch](SearchController::UiTask task){
        try{
            return dispatch.TryEnqueue([
                task=std::move(task)
            ]() mutable {
                task();
            });
        }catch(...){return false;}
    };
}
}
void MainWindow::InitializeM19(){
    const auto dispatch=DispatcherQueue();
    const auto weak=get_weak();
    // Reading preview-only recent scopes never touches legacy
    // APPDATA\fxfile\conf and remains owned by SearchController off the UI thread.
    (void)mSearchController.loadRecents(
        searchPost(dispatch),
        [weak](bool applied){
            if(!applied)return;
            if(auto ui=weak.get())ui->RefreshRecentSearchOptions();
        });
    int count=0;
    auto argv=::CommandLineToArgvW(::GetCommandLineW(),&count);
    std::wstring requested;
    if(argv) {
        if(count>=3 && !wcscmp(argv[1],L"--m19-workspace"))
            requested=argv[2];
        ::LocalFree(argv);
    }
    if(requested.empty())return;
    if(!absoluteFile(requested)){
        StatusText().Text(L"작업 공간 파일의 절대 경로가 필요합니다.");
        return;
    }
    StatusText().Text(L"작업 공간 파일을 안전하게 검사하는 중입니다...");
    // The initial read runs off-thread, but only the view that started it
    // may replace the workspace or show a validation error.
    const auto requestEpoch=mSessionCoordinator.restoreEpoch();
    try {
        std::thread([weak,dispatch,requestEpoch,requested=std::move(requested)]{
            auto prepared=std::make_shared<fxfile::preview::Workspace>();
            auto reason=std::make_shared<std::wstring>();
            const bool good=fxfile::preview::loadWorkspace(
                requested,*prepared,*reason);
            dispatch.TryEnqueue([weak,prepared,reason,good,requestEpoch]{
                if(auto ui=weak.get();ui&&!ui->mClosing&&
                   ui->mSessionCoordinator.restoreEpoch()==requestEpoch){
                    if(good)ui->ApplyWorkspace(std::move(*prepared));
                    else ui->StatusText().Text(
                        hstring(L"작업 공간 파일이 올바르지 않습니다: "+*reason));
                }
            });
        }).detach();
    }catch(...) {
        StatusText().Text(L"작업 공간 파일 검사를 시작할 수 없습니다.");
    }
}
void MainWindow::ApplyWorkspace(fxfile::preview::Workspace&& doc) {
    mFileFavorites.invalidateOpen();
    // Validated off-thread BEFORE replacing any live pane. On this child
    // instance only: never mutate a different WinUI or MFC window.
    mShellNavigation->release(ActiveWindowTab().model);
    mWorkspaceRestore.reset();
    std::array<size_t,2> counts{{doc.paths[0].size(),
                                 doc.split?doc.paths[1].size():1}};
    std::array<size_t,2> selected{{doc.selected[0],
                                   doc.split?doc.selected[1]:0}};
    if(!mWorkspace.resetActive(doc.split,counts,selected)){
        StatusText().Text(L"지원하지 않는 작업 공간 배치입니다.");
        return;
    }
    ApplyPaneSplitLayout();
    SplitButton().Content(box_value(hstring(
        ActiveWindowTab().model.split?L"단일 창":L"분할 창")));
    for(int side=0;side!=2;++side){
        const auto& paths=(!ActiveWindowTab().model.split && side==1)?
            doc.paths[0]:doc.paths[side];
        auto& pane=ActiveWindowTab().model.panes[side];
        const size_t count=pane.tabs.size();
        std::vector<fxfile::previewrestore::WorkspaceRestoreCoordinator::Task>
            tasks;
        tasks.reserve(count?count-1:0);
        for(size_t i=0;i<count;++i){
            if(i==pane.active)continue;
            tasks.push_back({i,paths[i]});
        }
        const std::wstring initial=(!ActiveWindowTab().model.split&&side==1)?
            paths[doc.selected[0]]:paths[pane.active];
        const auto initialRequest=QueuePath(
            side,initial); // nonblocking, same supervised lane
        mWorkspaceRestore.begin(side,std::move(tasks),initialRequest);
        if(!initialRequest)QueueNextWorkspaceTab(side);
    }
    Refresh(L"검증한 작업 공간을 독립된 창에서 복원하는 중입니다.");
}
void MainWindow::QueueNextWorkspaceTab(int side) {
    auto& pane=ActiveWindowTab().model.panes[side];
    const bool paneBusy=std::any_of(
        pane.pending.begin(),pane.pending.end(),
        [](std::uint64_t x){return x!=0;});
    while(auto next=mWorkspaceRestore.takeNext(
              side,paneBusy,pane.routeIds.size())){
        const auto id=mShellNavigation->submitParsing(
            ActiveWindowTab().model,side,next->tab,next->path,false);
        if(id) {
            mRecentActivity.trackFolderNavigation(side,id);
            mWorkspaceRestore.track(side,id);
            RefreshTabs(side);
            return;
        }
    }
}
bool MainWindow::WorkspaceModel(
    fxfile::preview::Workspace& target,std::wstring& reason) const {
    target=fxfile::preview::Workspace{};
    target.split=ActiveWindowTab().model.split;
    for(int side=0;side<(ActiveWindowTab().model.split?2:1);++side){
        auto const& pane=ActiveWindowTab().model.panes[side];
        if(pane.tabs.empty()||pane.tabs.size()>32 ||
           pane.active>=pane.tabs.size()) {
            reason=L"지원하지 않는 탭 배치입니다.";return false;
        }
        for(size_t i=0;i<pane.tabs.size();++i){
            if(pane.pending[i]){
                reason=L"모든 폴더가 로드될 때까지 기다려 주세요.";return false;
            }
            auto path=pane.filesystemPaths[i];
            if(path.empty())path=pane.tabs[i].snapshot().parsingName;
            if(path.empty()) {
                reason=L"아직 로드되지 않은 탭은 저장할 수 없습니다.";return false;
            }
            target.paths[side].push_back(std::move(path));
        }
        target.selected[side]=pane.active;
    }
    return true;
}
void MainWindow::EnsureExpandedPanelFits() {
    // Expanded search/workspace panels must not consume the entire file pane
    // on compact displays. Bound growth to the actual monitor work area.
    const auto size=AppWindow().Size();
    const auto position=AppWindow().Position();
    const POINT center{position.X+size.Width/2,position.Y+size.Height/2};
    MONITORINFO monitor{sizeof(monitor)};
    if(!::GetMonitorInfoW(::MonitorFromPoint(center,MONITOR_DEFAULTTONEAREST),
                          &monitor))return;
    const int available=monitor.rcWork.bottom-position.Y-8;
    const int desired=(std::min)(700,available);
    if(desired>=560&&desired>size.Height+40){
        try{AppWindow().Resize({size.Width,desired});}catch(...){
            // The sidebar is independently scrollable when size is constrained.
        }
    }
}
// PX02: a single, bounded Home surface. It does not enumerate user files,
// consult Explorer history, persist recent paths or enable activity tracking.
void MainWindow::ShowHomeOverview(){
    if(mClosing)return;
    BookmarkPanel().Visibility(Visibility::Collapsed);
    RecentActivityPanel().Visibility(Visibility::Collapsed);
    WorkspacePanel().Visibility(Visibility::Collapsed);
    CloseSearchPanel();
    FilterRulePanel().Visibility(Visibility::Collapsed);
    ++mRecentActivityViewRevision;
    HomeOverviewPanel().Visibility(Visibility::Visible);
    RefreshHomeOverview();
    EnsureExpandedPanelFits();
    StatusText().Text(L"홈 · 북마크와 동의한 이 세션의 최근 활동입니다.");
}
void MainWindow::OnHomeFolderClicked(
    IInspectable const&,RoutedEventArgs const&){
    if(mClosing||HomeOverviewPanel().Visibility()!=Visibility::Visible)return;
    OpenFolder(HomePath().native());
}
void MainWindow::OnHomeManageBookmarksClicked(
    IInspectable const&,RoutedEventArgs const&){
    if(mClosing||HomeOverviewPanel().Visibility()!=Visibility::Visible)return;
    OnToggleBookmarks(nullptr,RoutedEventArgs{nullptr});
}
void MainWindow::OnHomeManageActivityClicked(
    IInspectable const&,RoutedEventArgs const&){
    if(mClosing||HomeOverviewPanel().Visibility()!=Visibility::Visible)return;
    OnToggleRecentActivity(nullptr,RoutedEventArgs{nullptr});
}
void MainWindow::RefreshHomeOverview(){
    if(mClosing||HomeOverviewPanel().Visibility()!=Visibility::Visible)return;
    auto pinned=HomePinnedItems().Children();
    auto recentButtons=HomeRecentItems().Children();
    auto frequentButtons=HomeFrequentItems().Children();
    pinned.Clear();
    recentButtons.Clear();
    frequentButtons.Clear();
    auto appendEmpty=[](StackPanel const& panel,std::wstring const& value){
        TextBlock message;
        message.Text(hstring(value));
        message.Opacity(0.65);
        panel.Children().Append(message);
    };
    const auto weak=get_weak();
    // Four preview tiles per section; the existing managers expose full lists.
    constexpr std::size_t kPreview=4;
    const auto& bookmarks=mBookmarks.items();
    const auto ownerWindow=ActiveWindowTab().identity;
    const auto ownerPane=ActiveWindowTab().model.activePane;
    const auto pinnedLimit=(std::min)(bookmarks.size(),kPreview);
    for(std::size_t i=0;i<pinnedLimit;++i){
        auto const& entry=bookmarks[i];
        Button button;
        button.MaxWidth(160);
        button.Content(box_value(hstring(entry.name)));
        ToolTipService::SetToolTip(button,box_value(hstring(entry.path)));
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
            button,hstring(L"홈 북마크 "+entry.name));
        const auto target=entry.path;
        const auto name=entry.name;
        button.Click([weak,target,name,ownerWindow,ownerPane](IInspectable const& sender,RoutedEventArgs const&){
            if(auto ui=weak.get()){
                if(ui->mClosing||
                   ui->HomeOverviewPanel().Visibility()!=Visibility::Visible||
                   ui->ActiveWindowTab().identity!=ownerWindow||
                   ui->ActiveWindowTab().model.activePane!=ownerPane)return;
                const auto button=sender.try_as<Button>();
                std::uint32_t index{};
                if(!button||!ui->HomePinnedItems().Children().IndexOf(button,index))return;
                const auto& current=ui->mBookmarks.items();
                const auto found=std::find_if(current.begin(),current.end(),
                    [&](auto const& item){
                        return item.path==target&&item.name==name;
                    });
                if(found==current.end()){
                    ui->StatusText().Text(L"북마크가 변경됐습니다. 홈을 다시 여세요.");
                    ui->RefreshHomeOverview();
                    return;
                }
                if(!ui->OpenBookmarkFolder(target))
                    ui->StatusText().Text(L"북마크 위치로 이동하지 못했습니다.");
            }
        });
        pinned.Append(button);
    }
    if(bookmarks.empty())appendEmpty(HomePinnedItems(),
        L"등록된 북마크가 없습니다. 현재 폴더를 북마크에 추가할 수 있습니다.");
    HomePinnedStatus().Text(hstring(
        L"등록된 북마크 "+std::to_wstring(bookmarks.size())+
        L"개 · 처음 "+std::to_wstring(pinnedLimit)+L"개 표시"));

    if(!mRecentActivity.enabled()){
        appendEmpty(HomeRecentItems(),L"최근 활동 기록이 꺼져 있습니다.");
        appendEmpty(HomeFrequentItems(),L"방문 기록이 꺼져 있습니다.");
        HomeActivityPrivacyText().Text(
            L"기록 꺼짐 · 기존 활동을 읽지 않고, 켜기 전 활동도 수집하지 않습니다.");
        return;
    }
    const auto& recent=mRecentActivity.files();
    const auto& frequent=mRecentActivity.folders();
    const auto fileLimit=(std::min)(recent.size(),kPreview);
    const auto folderLimit=(std::min)(frequent.size(),kPreview);
    for(std::size_t i=0;i<fileLimit;++i){
        const auto path=recent[i];
        std::wstring label=path;
        try{
            auto name=std::filesystem::path(path).filename().native();
            if(!name.empty())label=std::move(name);
        }catch(...){}
        Button button;
        button.MaxWidth(160);
        button.Content(box_value(hstring(label)));
        ToolTipService::SetToolTip(button,box_value(hstring(path)));
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
            button,hstring(L"홈 최근 파일 열기 "+label));
        button.Click([weak,path](IInspectable const& sender,RoutedEventArgs const&){
            if(auto ui=weak.get()){
                if(ui->mClosing||
                   ui->HomeOverviewPanel().Visibility()!=Visibility::Visible)return;
                const auto button=sender.try_as<Button>();
                std::uint32_t index=0;
                if(!button||!ui->HomeRecentItems().Children().IndexOf(button,index))
                    return;
                ui->OpenRecentActivityFilePath(path);
            }
        });
        recentButtons.Append(button);
    }
    for(std::size_t i=0;i<folderLimit;++i){
        const auto entry=frequent[i];
        std::wstring label=entry.path;
        try{
            auto name=std::filesystem::path(entry.path).filename().native();
            if(!name.empty())label=std::move(name);
        }catch(...){}
        Button button;
        button.MaxWidth(160);
        button.Content(box_value(hstring(
            std::to_wstring(entry.visits)+L"회 · "+label)));
        ToolTipService::SetToolTip(button,box_value(hstring(entry.path)));
        Microsoft::UI::Xaml::Automation::AutomationProperties::SetName(
            button,hstring(L"홈 자주 방문한 폴더 "+entry.path));
        const auto target=entry.path;
        button.Click([weak,target](IInspectable const& sender,RoutedEventArgs const&){
            if(auto ui=weak.get()){
                if(ui->mClosing||!ui->mRecentActivity.enabled()||
                   ui->HomeOverviewPanel().Visibility()!=Visibility::Visible)return;
                const auto button=sender.try_as<Button>();
                std::uint32_t index=0;
                if(!button||!ui->HomeFrequentItems().Children().IndexOf(button,index))
                    return;
                const auto& folders=ui->mRecentActivity.folders();
                const auto found=std::find_if(folders.begin(),folders.end(),
                    [&](auto const& item){return item.path==target;});
                if(found==folders.end()){
                    ui->StatusText().Text(L"방문 폴더 기록이 변경됐습니다.");
                    ui->RefreshHomeOverview();
                    return;
                }
                ui->OpenFolder(target);
            }
        });
        frequentButtons.Append(button);
    }
    if(recent.empty())appendEmpty(HomeRecentItems(),
        L"이 세션에 최근 열었던 파일이 없습니다.");
    if(frequent.empty())appendEmpty(HomeFrequentItems(),
        L"이 세션에 방문한 폴더가 없습니다.");
    HomeActivityPrivacyText().Text(hstring(
        L"기록 켜짐 · 최근 파일 "+std::to_wstring(recent.size())+
        L"개 · 방문 폴더 "+std::to_wstring(frequent.size())+
        L"개 (각각 처음 최대 4개 표시) · 종료 시 삭제"));
}
void MainWindow::RefreshRecentActivityPanel(bool preserveSelection){
    auto selectedLabel=[](ComboBox const& box){
        auto item=box.SelectedItem().try_as<ComboBoxItem>();
        if(!item||!item.Content())return hstring{};
        return unbox_value<hstring>(item.Content());
    };
    const auto previousFile=preserveSelection?selectedLabel(RecentActivityFiles()):hstring{};
    // A visit can change the label and rank without changing the folder.
    const auto folderRow=RecentActivityFolders().SelectedItem().try_as<ComboBoxItem>();
    const auto previousFolder=preserveSelection&&folderRow&&folderRow.Tag()?
        unbox_value<hstring>(folderRow.Tag()):hstring{};
    int keepFile=-1,keepFolder=-1;
    const auto& recent=mRecentActivity.files();
    const auto& frequent=mRecentActivity.folders();
    auto fileItems=RecentActivityFiles().Items();
    auto folderItems=RecentActivityFolders().Items();
    fileItems.Clear();
    folderItems.Clear();
    for(auto const& path:recent){
        ComboBoxItem item;
        item.Content(box_value(hstring(path)));
        if(!previousFile.empty()&&previousFile==hstring(path))
            keepFile=static_cast<int>(fileItems.Size());
        fileItems.Append(item);
    }
    for(auto const& entry:frequent){
        ComboBoxItem item;
        const auto label=hstring(std::to_wstring(entry.visits)+L"회 · "+entry.path);
        item.Content(box_value(label));
        item.Tag(box_value(hstring(entry.path)));
        if(!previousFolder.empty()&&previousFolder==hstring(entry.path))
            keepFolder=static_cast<int>(folderItems.Size());
        folderItems.Append(item);
    }
    const bool enabled=mRecentActivity.enabled();
    RecentActivityFiles().SelectedIndex(-1);
    RecentActivityFolders().SelectedIndex(-1);
    RecentActivityFiles().IsEnabled(enabled&&!recent.empty());
    RecentActivityFolders().IsEnabled(enabled&&!frequent.empty());
    RecentActivityClearButton().IsEnabled(
        enabled&&(!recent.empty()||!frequent.empty()));
    RecentActivityOpenFileButton().IsEnabled(false);
    RecentActivityOpenFolderButton().IsEnabled(false);
    RecentActivityRemoveFileButton().IsEnabled(false);
    RecentActivityRemoveFolderButton().IsEnabled(false);
    // Empty opt-in history is distinct from privacy-off; do not imply that
    // Explorer or provider history was scanned or loaded automatically.
    std::wstring state;
    if(!enabled)
        state=L"기록 꺼짐 · 파일 및 폴더 활동을 수집하지 않습니다.";
    else if(recent.empty()&&frequent.empty())
        state=L"기록 켜짐 · 이 세션에 저장된 활동이 아직 없습니다.";
    else
        state=L"기록 켜짐 · 최근 파일 "+std::to_wstring(recent.size())+
              L"개 · 방문 폴더 "+std::to_wstring(frequent.size())+L"개";
    RecentActivityStateText().Text(hstring(state));
    if(keepFile>=0)RecentActivityFiles().SelectedIndex(keepFile);
    if(keepFolder>=0)RecentActivityFolders().SelectedIndex(keepFolder);
    if(HomeOverviewPanel().Visibility()==Visibility::Visible)
        RefreshHomeOverview();
}
void MainWindow::OnToggleRecentActivity(
    IInspectable const&,RoutedEventArgs const&){
    const auto next=RecentActivityPanel().Visibility()==Visibility::Collapsed?
                    Visibility::Visible:Visibility::Collapsed;
    WorkspacePanel().Visibility(Visibility::Collapsed);
    CloseSearchPanel();
    BookmarkPanel().Visibility(Visibility::Collapsed);
    FilterRulePanel().Visibility(Visibility::Collapsed);
    HomeOverviewPanel().Visibility(Visibility::Collapsed);
    ++mRecentActivityViewRevision;
    RecentActivityPanel().Visibility(next);
    if(next==Visibility::Visible){
        RefreshRecentActivityPanel();
        EnsureExpandedPanelFits();
        StatusText().Text(L"기록은 기본 꺼짐이며, 켠 뒤 성공한 활동만 세션 내에 보관합니다.");
    }
}
void MainWindow::OnRecentActivityOptInClicked(
    IInspectable const&,RoutedEventArgs const&){
    mRecentActivity.enable(RecentActivityOptIn().IsChecked().GetBoolean());
    RefreshRecentActivityPanel();
    StatusText().Text(mRecentActivity.enabled()?
        L"세션 활동 기록을 켰습니다. 앱을 닫으면 자동으로 사라집니다.":
        L"세션 활동 기록을 끄고 기존 기록을 모두 지웠습니다.");
}
void MainWindow::OnClearRecentActivity(
    IInspectable const&,RoutedEventArgs const&){
    mRecentActivity.clear();
    RefreshRecentActivityPanel();
    StatusText().Text(L"이 세션의 파일 및 폴더 기록을 모두 지웠습니다.");
}
void MainWindow::OnRecentActivitySelectionChanged(
    IInspectable const&,SelectionChangedEventArgs const&){
    const bool enabled=mRecentActivity.enabled();
    const int file=RecentActivityFiles().SelectedIndex();
    const int folder=RecentActivityFolders().SelectedIndex();
    const bool canFile=enabled&&file>=0&&
        static_cast<std::size_t>(file)<mRecentActivity.files().size();
    const bool canFolder=enabled&&folder>=0&&
        static_cast<std::size_t>(folder)<mRecentActivity.folders().size();
    RecentActivityOpenFileButton().IsEnabled(canFile);
    RecentActivityOpenFolderButton().IsEnabled(canFolder);
    RecentActivityRemoveFileButton().IsEnabled(canFile);
    RecentActivityRemoveFolderButton().IsEnabled(canFolder);
}
void MainWindow::OnRemoveRecentActivityFile(
    IInspectable const&,RoutedEventArgs const&){
    if(mClosing||!mRecentActivity.enabled()||
       RecentActivityPanel().Visibility()!=Visibility::Visible)return;
    const auto selected=RecentActivityFiles().SelectedIndex();
    const auto& items=mRecentActivity.files();
    if(selected<0||static_cast<std::size_t>(selected)>=items.size())return;
    const auto path=items[static_cast<std::size_t>(selected)];
    const auto row=RecentActivityFiles().SelectedItem().try_as<ComboBoxItem>();
    if(!row||unbox_value<hstring>(row.Content())!=hstring(path))return;
    if(!mRecentActivity.removeFile(path))return;
    RefreshRecentActivityPanel();
    StatusText().Text(L"최근 파일 기록만 제거했습니다. 실제 파일은 변경하지 않았습니다.");
}
void MainWindow::OnRemoveRecentActivityFolder(
    IInspectable const&,RoutedEventArgs const&){
    if(mClosing||!mRecentActivity.enabled()||
       RecentActivityPanel().Visibility()!=Visibility::Visible)return;
    const auto selected=RecentActivityFolders().SelectedIndex();
    const auto& items=mRecentActivity.folders();
    if(selected<0||static_cast<std::size_t>(selected)>=items.size())return;
    const auto item=items[static_cast<std::size_t>(selected)];
    const auto row=RecentActivityFolders().SelectedItem().try_as<ComboBoxItem>();
    if(!row||unbox_value<hstring>(row.Content())!=
       hstring(std::to_wstring(item.visits)+L"회 · "+item.path))return;
    if(!mRecentActivity.removeFolder(item.path))return;
    RefreshRecentActivityPanel();
    StatusText().Text(L"방문 폴더 기록만 제거했습니다. 실제 폴더는 변경하지 않았습니다.");
}
void MainWindow::OnOpenRecentActivityFile(
    IInspectable const&,RoutedEventArgs const&){
    if(mClosing||!mRecentActivity.enabled()||mFileOperations.busy())return;
    const int selected=RecentActivityFiles().SelectedIndex();
    const auto& recent=mRecentActivity.files();
    if(selected<0||static_cast<std::size_t>(selected)>=recent.size())return;
    const auto path=recent[static_cast<std::size_t>(selected)];
    auto display=RecentActivityFiles().SelectedItem().try_as<ComboBoxItem>();
    if(!display||unbox_value<hstring>(display.Content())!=hstring(path)||
       !fxfile::previewactivity::RecentActivityController::acceptable(path))return;
    OpenRecentActivityFilePath(path);
}
void MainWindow::OpenRecentActivityFilePath(std::wstring const& path){
    if(mClosing||!mRecentActivity.enabled()||mFileOperations.busy()||
       !fxfile::previewactivity::RecentActivityController::acceptable(path))
        return;
    const bool fromHome=HomeOverviewPanel().Visibility()==Visibility::Visible;
    if(!fromHome&&RecentActivityPanel().Visibility()!=Visibility::Visible)return;
    const auto viewRevision=mRecentActivityViewRevision;
    // Reject a stale home tile after opt-out, removal or a recent-list update.
    const auto& recent=mRecentActivity.files();
    if(std::find(recent.begin(),recent.end(),path)==recent.end()){
        StatusText().Text(L"최근 파일 기록이 변경됐습니다. 홈을 다시 여세요.");
        return;
    }
    const int side=ActiveWindowTab().model.activePane;
    const auto context=FileOperationContext(side);
    auto weak=get_weak();
    using Open=fxfile::previewops::FileOpenController;
    const auto historyTicket=mRecentActivity.fileHistoryTicket();
    const auto start=mFileOpen.request(path,DispatcherQueue(),
        [weak,context]{
            auto ui=weak.get();
            if(!ui||ui->mClosing||
               ui->ActiveWindowTab().identity!=context.windowTabIdentity||
               ui->ActiveWindowTab().model.activePane!=context.side)return false;
            const auto live=ui->FileOperationContext(context.side);
            return live.tab==context.tab&&live.route==context.route&&
                   live.visibleFolder==context.visibleFolder;
        },
        [weak,path,context,fromHome,viewRevision,historyTicket](Open::Result result){
            auto ui=weak.get();
            if(!ui||ui->mClosing)return;
            // A user removal, clear or opt-out must win over a late open.
            // Navigating elsewhere alone does not invalidate opted-in history.
            const auto& recentNow=ui->mRecentActivity.files();
            const bool historyCurrent=
                ui->mRecentActivity.canRecordOpenedFile(historyTicket)&&
                std::find(recentNow.begin(),recentNow.end(),path)!=recentNow.end();
            if(result==Open::Result::Opened&&historyCurrent)
                ui->mRecentActivity.recordFile(path);
            // Do not repaint a different WindowTab/pane/route with an old
            // completion. The request's preflight alone is not sufficient.
            if(ui->ActiveWindowTab().identity!=context.windowTabIdentity||
               ui->ActiveWindowTab().model.activePane!=context.side)return;
            const auto live=ui->FileOperationContext(context.side);
            if(live.tab!=context.tab||live.route!=context.route||
               live.visibleFolder!=context.visibleFolder)return;
            // Opening search or another panel can leave the folder route
            // unchanged. Only the panel that initiated the open owns its UI.
            const bool sourceVisible=ui->mRecentActivityViewRevision==viewRevision&&
                (fromHome
                    ? ui->HomeOverviewPanel().Visibility()==Visibility::Visible
                    : ui->RecentActivityPanel().Visibility()==Visibility::Visible);
            // History data belongs to the current history surface. Outcome
            // text still belongs only to the surface that initiated the open.
            if(result==Open::Result::Opened&&historyCurrent){
                if(ui->HomeOverviewPanel().Visibility()==Visibility::Visible)
                    ui->RefreshHomeOverview();
                else if(ui->RecentActivityPanel().Visibility()==Visibility::Visible)
                    ui->RefreshRecentActivityPanel(true);
            }
            if(!sourceVisible||!historyCurrent)return;
            switch(result){
            case Open::Result::Opened:
                ui->StatusText().Text(L"기본 앱으로 최근 파일을 열었습니다.");
                break;
            case Open::Result::NoAssociation:
                ui->StatusText().Text(L"이 파일 형식의 기본 앱이 없습니다. Windows 설정에서 기본 앱을 선택하세요.");
                break;
            case Open::Result::AppUnavailable:
                ui->StatusText().Text(L"지정된 기본 앱을 사용할 수 없습니다. Windows 설정에서 다른 기본 앱을 선택하세요.");
                break;
            case Open::Result::TimedOut:
                ui->StatusText().Text(L"최근 파일 열기 대기 시간이 초과됐습니다. 잠시 후 다시 시도하세요.");
                break;
            case Open::Result::Failed:
                ui->StatusText().Text(L"최근 파일을 열 수 없습니다. 파일이 아직 같은 위치에 있는지 확인하세요.");
                break;
            }
        });
    if(start==Open::Start::Started)
        StatusText().Text(L"선택한 최근 파일을 기본 앱으로 여는 중입니다.");
    else if(start==Open::Start::Busy)
        StatusText().Text(L"이전 파일 열기 요청을 처리 중입니다.");
    else if(start==Open::Start::Invalid)
        StatusText().Text(L"선택한 파일의 경로가 올바르지 않습니다.");
}
void MainWindow::OnOpenRecentActivityFolder(
    IInspectable const&,RoutedEventArgs const&){
    if(mClosing||!mRecentActivity.enabled())return;
    const int selected=RecentActivityFolders().SelectedIndex();
    const auto& frequent=mRecentActivity.folders();
    if(selected<0||static_cast<std::size_t>(selected)>=frequent.size())return;
    const auto entry=frequent[static_cast<std::size_t>(selected)];
    auto display=RecentActivityFolders().SelectedItem().try_as<ComboBoxItem>();
    if(!display||unbox_value<hstring>(display.Content())!=
       hstring(std::to_wstring(entry.visits)+L"회 · "+entry.path)||
       !fxfile::previewactivity::RecentActivityController::acceptable(entry.path))
        return;
    QueuePath(ActiveWindowTab().model.activePane,entry.path);
}
void MainWindow::OnToggleWorkspaces(
    IInspectable const&,RoutedEventArgs const&) {
    const auto next=WorkspacePanel().Visibility()==Visibility::Collapsed?
                    Visibility::Visible:Visibility::Collapsed;
    CloseSearchPanel();
    BookmarkPanel().Visibility(Visibility::Collapsed);
    FilterRulePanel().Visibility(Visibility::Collapsed);
    RecentActivityPanel().Visibility(Visibility::Collapsed);
    HomeOverviewPanel().Visibility(Visibility::Collapsed);
    WorkspacePanel().Visibility(next);
    if(next==Visibility::Visible)EnsureExpandedPanelFits();
    if(next==Visibility::Visible)
        StatusText().Text(L"작업 공간 파일의 절대 경로를 입력하세요.");
}
void MainWindow::OnSaveWorkspace(
    IInspectable const&,RoutedEventArgs const&) {
    const auto file=std::wstring(WorkspaceFileBox().Text().c_str());
    if(!absoluteFile(file)){
        StatusText().Text(L"작업 공간 파일 이름을 절대 경로로 입력하세요.");
        return;
    }
    fxfile::preview::Workspace snapshot;
    std::wstring reason;
    if(!WorkspaceModel(snapshot,reason)){
        StatusText().Text(hstring(reason));return;
    }
    const auto weak=get_weak();
    const auto dispatch=DispatcherQueue();
    StatusText().Text(L"기존 파일을 덮어쓰지 않고 새 작업 공간을 저장하는 중입니다...");
    try {
        std::thread([weak,dispatch,file,doc=std::move(snapshot)]{
            std::wstring result;
            const bool saved=fxfile::preview::saveWorkspaceNew(
                file,doc,result);
            dispatch.TryEnqueue([weak,saved,result=std::move(result)]{
                if(auto ui=weak.get())ui->StatusText().Text(
                    saved?L"선택한 파일에 작업 공간을 새로 저장했습니다.":
                    hstring(L"작업 공간을 저장하지 못했습니다: "+result));
            });
        }).detach();
    }catch(...) {
        StatusText().Text(L"작업 공간 저장 작업을 시작할 수 없습니다.");
    }
}
void MainWindow::OnOpenWorkspace(
    IInspectable const&,RoutedEventArgs const&) {
    if(mClosing)return;
    const auto noticeRequest=++mWorkspaceOpenNoticeRequest;
    const auto file=std::wstring(WorkspaceFileBox().Text().c_str());
    if(!absoluteFile(file)){
        StatusText().Text(L"존재하는 작업 공간 파일의 절대 경로를 입력하세요.");
        return;
    }
    const auto own=ownExecutable();
    if(own.empty()){
        StatusText().Text(L"현재 WinUI 실행 파일을 찾지 못했습니다.");
        return;
    }
    const auto requestEpoch=mSessionCoordinator.restoreEpoch();
    const auto requestWindow=ActiveWindowTab().identity;
    const auto weak=get_weak();
    const auto dispatch=DispatcherQueue();
    StatusText().Text(L"별도 WinUI 창을 열기 전에 파일을 검사하고 있습니다...");
    try {
        std::thread([weak,dispatch,file,own,noticeRequest,requestEpoch,requestWindow]{
            fxfile::preview::Workspace candidate;
            std::wstring reason;
            bool valid=fxfile::preview::loadWorkspace(
                file,candidate,reason);
            DWORD failure=0;
            bool created=false;
            if(valid){
                // Only the exact binary of this preview, no ShellExecute
                // associations, legacy MFC process or arbitrary commands.
                std::wstring args=L"\""+own+L"\" --m19-workspace \""+
                                   file+L"\"";
                std::vector<wchar_t> command(args.begin(),args.end());
                command.push_back(0);
                STARTUPINFOW startup{};
                startup.cb=sizeof(startup);
                PROCESS_INFORMATION process{};
                created=::CreateProcessW(
                    own.c_str(),command.data(),nullptr,nullptr,FALSE,0,
                    nullptr,nullptr,&startup,&process)!=FALSE;
                if(created){
                    ::CloseHandle(process.hThread);
                    ::CloseHandle(process.hProcess);
                }else failure=::GetLastError();
            }
            dispatch.TryEnqueue([weak,valid,created,
                                 reason=std::move(reason),failure,
                                 noticeRequest,requestEpoch,requestWindow]{
                if(auto ui=weak.get();
                   ui&&!ui->mClosing&&ui->mWorkspaceOpenNoticeRequest==noticeRequest&&
                   ui->mSessionCoordinator.restoreEpoch()==requestEpoch&&
                   ui->ActiveWindowTab().identity==requestWindow){
                    if(created)
                        ui->StatusText().Text(
                          L"작업 공간을 별도 WinUI 프로세스에서 열었습니다.");
                    else if(!valid)
                        ui->StatusText().Text(
                          hstring(L"작업 공간 파일이 올바르지 않습니다: "+reason));
                    else ui->StatusText().Text(
                          hstring(L"독립 작업 공간 창을 시작할 수 없습니다. 오류: "+
                                  std::to_wstring(failure)));
                }
            });
        }).detach();
    }catch(...) {
        StatusText().Text(L"작업 공간 파일 검사 작업자를 시작할 수 없습니다.");
    }
}
SearchController::Context MainWindow::SearchContext(){
    SearchController::Context context{};
    auto const& state=ActiveWindowTab();
    context.windowIdentity=state.identity;
    context.side=state.model.activePane;
    auto const& pane=state.model.panes[static_cast<std::size_t>(context.side)];
    context.tab=pane.active;
    if(context.tab<pane.routeIds.size())
        context.route=pane.routeIds[context.tab];
    if(context.tab<pane.filesystemPaths.size())
        context.paneFolder=pane.filesystemPaths[context.tab];
    context.scope=std::wstring(SearchScopeBox().Text().c_str());
    context.query.term=std::wstring(SearchTermBox().Text().c_str());
    context.query.mode=SearchModeBox().SelectedIndex()==1?
        fxfile::preview::SearchMode::WindowsIndex:
        fxfile::preview::SearchMode::Traversal;
    context.query.contentTerm=std::wstring(SearchContentBox().Text().c_str());
    switch(SearchContentEncodingBox().SelectedIndex()){
    case 1:
        context.query.contentEncoding=fxfile::preview::SearchContentEncoding::Korean949;
        break;
    case 2:
        context.query.contentEncoding=fxfile::preview::SearchContentEncoding::Windows1252;
        break;
    default:
        context.query.contentEncoding=fxfile::preview::SearchContentEncoding::AutoUtf;
        break;
    }
    context.query.extension=std::wstring(SearchExtensionBox().Text().c_str());
    context.query.minSizeKb=std::wstring(SearchMinSizeBox().Text().c_str());
    context.query.maxSizeKb=std::wstring(SearchMaxSizeBox().Text().c_str());
    context.query.modifiedAfter=std::wstring(SearchModifiedAfterBox().Text().c_str());
    context.query.modifiedBefore=std::wstring(SearchModifiedBeforeBox().Text().c_str());
    context.query.regex=SearchRegexBox().IsChecked().GetBoolean();
    context.query.contentRegex=
        SearchContentRegexBox().IsChecked().GetBoolean();
    context.query.caseSensitive=SearchCaseBox().IsChecked().GetBoolean();
    context.query.includeSubfolders=SearchSubfoldersBox().IsChecked().GetBoolean();
    switch(SearchTargetBox().SelectedIndex()){
    case 1:
        context.query.kind=fxfile::preview::SearchEntryKind::Folders;
        break;
    case 2:
        context.query.kind=fxfile::preview::SearchEntryKind::FilesAndFolders;
        break;
    default:
        context.query.kind=fxfile::preview::SearchEntryKind::Files;
        break;
    }
    return context;
}
void MainWindow::RefreshRecentSearchOptions(){
    mPopulatingRecents=true;
    mSearchRecentAppliedRow=nullptr;
    const auto recent=mSearchController.recentScopes();
    auto items=SearchRecentBox().Items();
    items.Clear();
    for(auto const& path:recent){
        ComboBoxItem option;
        option.Content(box_value(hstring(path)));
        items.Append(option);
    }
    SearchRecentBox().SelectedIndex(-1);
    RecentCountText().Text(hstring(
        L"저장 "+std::to_wstring(recent.size())+L"개"));
    mPopulatingRecents=false;
}
void MainWindow::OnSearchPanelSizeChanged(
    IInspectable const&, SizeChangedEventArgs const&) {
    auto search=SearchPanel();
    if(mClosing||!search||search.Visibility()!=Visibility::Visible)return;
    const auto root=RootShell();
    if(root.ActualHeight()<=0)return;
    const auto rows=root.RowDefinitions();
    double chrome=0.0;
    for(std::uint32_t i=0;i<rows.Size();++i){
        if(i!=6&&i!=7)chrome+=rows.GetAt(i).ActualHeight();
    }
    // Search overflow scrolls independently; preserve file tabs and rows
    // after opening search or restoring a compact window.
    constexpr double minimumFilePane=160.0;
    const double maximum=(std::clamp)(
        root.ActualHeight()-chrome-minimumFilePane,0.0,400.0);
    if(std::abs(search.MaxHeight()-maximum)>0.5)search.MaxHeight(maximum);
}
void MainWindow::OnToggleSearchResults(
    IInspectable const&,RoutedEventArgs const&){
    if(mClosing||SearchPanel().Visibility()!=Visibility::Visible)return;
    // Only change the list viewport. The parent SearchPanel remains bounded
    // to 400 px and preserves at least 160 px for the file panes.
    constexpr double compactHeight=64.0;
    constexpr double expandedHeight=160.0;
    const bool expand=SearchMatches().Height()<=compactHeight;
    SearchMatches().Height(expand?expandedHeight:compactHeight);
    SearchResultsSizeButton().Content(box_value(hstring(
        expand?L"결과 접기":L"결과 펼치기")));
}
void MainWindow::UpdateSearchModeGuidance(){
    // SelectionChanged/Checked/TextChanged can fire while XAML is loading.
    // This is presentation-only; never change inputs or start/cancel a search.
    if(mClosing||!SearchPanel()||
       SearchPanel().Visibility()!=Visibility::Visible||
       !SearchModeGuidanceText()||!SearchModeBox()||
       !SearchRegexBox()||!SearchCaseBox()||!SearchTargetBox()||
       !SearchContentBox()||!SearchContentRegexBox())return;
    UpdateSearchLocateAvailability();
    if(SearchModeBox().SelectedIndex()!=1){
        SearchModeGuidanceText().Text(
            L"직접 탐색: 파일·폴더·내용과 정규식 검색을 지원합니다. "
            L"깊이 32·항목 20,000개·결과 1,000개 제한.");
        return;
    }
    std::wstring unsupported;
    auto add=[&](wchar_t const* label){
        if(!unsupported.empty())unsupported+=L", ";
        unsupported+=label;
    };
    if(SearchRegexBox().IsChecked().GetBoolean())add(L"이름 정규식");
    if(SearchCaseBox().IsChecked().GetBoolean())add(L"대소문자 구분");
    if(SearchTargetBox().SelectedIndex()!=0)add(L"폴더 대상");
    if(!SearchContentBox().Text().empty()||
       SearchContentRegexBox().IsChecked().GetBoolean())
        add(L"파일 내용/내용 정규식");
    std::wstring guidance=
        L"Windows 인덱스: 파일명·확장자·크기·수정일의 색인된 파일만 검색합니다. "
        L"정규식·내용·대소문자 구분·폴더 대상 미지원 (최대 1,000개).";
    if(!unsupported.empty()){
        guidance+=L" 현재 설정의 미지원 조건: ";
        guidance+=unsupported;
        guidance+=L" · 검색 전에 변경하세요.";
    }
    SearchModeGuidanceText().Text(hstring(guidance));
}
void MainWindow::OnSearchModeCriteriaChanged(
    IInspectable const&,SelectionChangedEventArgs const&){
    UpdateSearchModeGuidance();
}
void MainWindow::OnSearchOptionCriteriaChanged(
    IInspectable const&,RoutedEventArgs const&){
    UpdateSearchModeGuidance();
}
void MainWindow::OnSearchContentCriteriaChanged(
    IInspectable const&,TextChangedEventArgs const&){
    UpdateSearchModeGuidance();
}
void MainWindow::ResetInterruptedSearchPresentation(const wchar_t* reason){
    // Invalidation suppresses the completion callback; keep the draft and
    // restore the controls only if they still show a running search.
    if(mClosing||SearchPanel().Visibility()!=Visibility::Visible||
       !SearchCancelButton().IsEnabled())return;
    SearchRunButton().IsEnabled(true);
    SearchCancelButton().IsEnabled(false);
    SearchCountText().Text(L"검색 결과 없음");
    SearchActiveScopeText().Text(reason);
}
void MainWindow::CloseSearchPanel(){
    if(SearchPanel().Visibility()!=Visibility::Visible)return;
    mSearchController.invalidate();
    mSearchResultValid=false;
    mSearchResultPaths.clear();
    SearchMatches().Items().Clear();
    SearchLocateButton().IsEnabled(false);
    SearchRunButton().IsEnabled(true);
    SearchCancelButton().IsEnabled(false);
    SearchCountText().Text(L"검색 결과 없음");
    SearchActiveScopeText().Text(L"검색 종료 · 현재 검색 결과를 지웠습니다.");
    SearchPanel().Visibility(Visibility::Collapsed);
}
void MainWindow::ShowSearchPanel(){
    WorkspacePanel().Visibility(Visibility::Collapsed);
    BookmarkPanel().Visibility(Visibility::Collapsed);
    FilterRulePanel().Visibility(Visibility::Collapsed);
    RecentActivityPanel().Visibility(Visibility::Collapsed);
    HomeOverviewPanel().Visibility(Visibility::Collapsed);
    SearchPanel().Visibility(Visibility::Visible);
    EnsureExpandedPanelFits();
}
void MainWindow::OnToggleSearch(
    IInspectable const&,RoutedEventArgs const&) {
    if(SearchPanel().Visibility()==Visibility::Visible){
        CloseSearchPanel();
        return;
    }
    ShowSearchPanel();
    auto const& pane=ActiveWindowTab().model.panes[
        static_cast<size_t>(ActiveWindowTab().model.activePane)];
    const auto path=pane.active<pane.filesystemPaths.size()?
        pane.filesystemPaths[pane.active]:std::wstring{};
    // A virtual location has no native search scope. Do not carry the
    // previous folder into a new search opened from this location.
    SearchScopeBox().Text(hstring(path));
    SearchActiveScopeText().Text(path.empty()?
        L"검색 대기 · 현재 위치는 폴더가 아닙니다. 검색할 폴더를 직접 지정하세요.":
        L"검색 대기 · 검색 위치와 방식을 선택한 뒤 파일 찾기를 누르세요.");
    UpdateSearchModeGuidance();
    StatusText().Text(
        L"직접 탐색은 기존 복합 조건을, Windows 인덱스는 파일명·확장자·크기(KB)·수정일 조건을 지원합니다.");
}
void MainWindow::OnRunSearch(
    IInspectable const&,RoutedEventArgs const&) {
    if(mClosing||!SearchPanel()||SearchPanel().Visibility()!=Visibility::Visible)return;
    // A new submission owns this panel even when validation fails.
    // Cancel the old worker before it can overwrite the new error state.
    mSearchController.invalidate();
    mSearchResultValid=false;
    mSearchResultPaths.clear();
    SearchMatches().Items().Clear();
    SearchLocateButton().IsEnabled(false);
    SearchController::Request request{};
    auto context=SearchContext();
    request.scope=context.scope;
    request.query=context.query;
    request.remember=SearchRememberBox().IsChecked().GetBoolean();
    const auto submittedScope=context.scope;
    const bool useIndex=context.query.mode==
        fxfile::preview::SearchMode::WindowsIndex;
    const auto extent=context.query.includeSubfolders?
        L" · 하위 폴더 포함":L" · 지정한 폴더만";
    const auto weak=get_weak();
    const auto status=mSearchController.start(
        std::move(request),std::move(context),
        searchPost(DispatcherQueue()),
        [weak](SearchController::Completion completion){
            if(auto ui=weak.get())
                ui->OnSearchCompleted(std::move(completion));
        });
    using Start=SearchController::StartStatus;
    if(status==Start::Started){
        SearchRunButton().IsEnabled(false);
        SearchCancelButton().IsEnabled(true);
        SearchActiveScopeText().Text(hstring(
            std::wstring(useIndex?L"Windows 인덱스":L"직접 탐색")+
            extent+L" · 검색 중 · 위치: "+submittedScope));
        SearchCountText().Text(useIndex?
            L"Windows Search 인덱스에서 파일명·확장자·크기·수정일을 검색하고 있습니다...":
            L"독립 스레드에서 최대 20,000개 항목을 검색하고 있습니다...");
        SearchMatches().Items().Clear();
        return;
    }
    SearchCancelButton().IsEnabled(false);
    SearchRunButton().IsEnabled(true);
    SearchActiveScopeText().Text(
        L"검색을 시작하지 않았습니다 · 입력 조건을 확인하세요.");
    SearchCountText().Text(L"검색 결과 없음");
    if(status==Start::InvalidRequest){
        StatusText().Text(
           L"검색 폴더와 하나 이상의 이름/확장자/크기/수정일/내용 조건을 입력하세요.");
    }else if(status==Start::InvalidIndexedCriteria){
        SearchCountText().Text(L"인덱스 검색은 파일명·확장자·크기·수정일 조건만 지원합니다.");
        StatusText().Text(
           L"Windows 인덱스 검색은 파일명·확장자·크기(KB)·수정일만 지원합니다. 정규식과 내용 조건을 해제하세요.");
    }else if(status==Start::InvalidExtension){
        SearchCountText().Text(L"확장자 조건이 올바르지 않습니다.");
        StatusText().Text(
           L"확장자는 .txt처럼 한 줄의 확장자 이름만 입력하세요.");
    }else if(status==Start::InvalidSizeRange){
        SearchCountText().Text(L"파일 크기 범위가 올바르지 않습니다.");
        StatusText().Text(
           L"크기는 0 이상의 KB 정수로 입력하고 최소값이 최대값보다 크지 않아야 합니다.");
    }else if(status==Start::InvalidDateRange){
        SearchCountText().Text(L"수정일 범위가 올바르지 않습니다.");
        StatusText().Text(
           L"수정일은 YYYY-MM-DD로 입력하고 이후 날짜가 이전 날짜보다 늦지 않아야 합니다.");
    }else if(status==Start::InvalidContentTerm){
        SearchCountText().Text(L"파일 내용 조건이 올바르지 않습니다.");
        StatusText().Text(
           L"내용 검색은 256자 이하의 한 줄 literal 텍스트이며 폴더 전용 검색과 함께 사용할 수 없습니다.");
    }else if(status==Start::InvalidContentEncoding){
        SearchCountText().Text(L"파일 내용 인코딩 조건이 올바르지 않습니다.");
        StatusText().Text(
           L"내용 인코딩은 자동 UTF, 한국어 CP949, 서유럽 Windows-1252 중 하나여야 합니다.");
    }else if(status==Start::InvalidContentPattern){
        SearchCountText().Text(L"파일 내용 정규식이 올바르지 않습니다.");
        StatusText().Text(
           L"내용 정규식은 일반 그룹/|/./[]/*+?/{m,n}/^$를 지원하며 역참조와 lookaround는 지원하지 않습니다.");
    }else if(status==Start::InvalidPattern){
        SearchCountText().Text(L"정규식이 올바르지 않습니다.");
        StatusText().Text(
           L"정규식 문법을 확인하세요. 잘못된 정규식은 검색을 시작하지 않습니다.");
    }else if(status==Start::ThreadStartFailed){
        StatusText().Text(L"독립 검색 스레드를 시작할 수 없습니다.");
    }
}
void MainWindow::OnCancelSearch(
    IInspectable const&,RoutedEventArgs const&){
    if(mClosing||SearchPanel().Visibility()!=Visibility::Visible||
       !SearchCancelButton().IsEnabled())return;
    // Invalidate both the worker ticket and the currently displayed rows.
    // A late callback now returns Ignored and must not repopulate results.
    mSearchController.invalidate();
    mSearchResultValid=false;
    mSearchResultPaths.clear();
    SearchMatches().Items().Clear();
    SearchLocateButton().IsEnabled(false);
    SearchCancelButton().IsEnabled(false);
    SearchRunButton().IsEnabled(true);
    SearchCountText().Text(L"검색을 취소했습니다 · 표시된 결과 없음");
    SearchActiveScopeText().Text(
        L"사용자가 검색을 취소했습니다 · 새 검색을 시작할 수 있습니다.");
    StatusText().Text(L"검색 취소 · 이전 검색 결과는 적용하지 않습니다.");
}
void MainWindow::OnSearchCompleted(
    SearchController::Completion completion){
    // A sibling panel owns the visible status after search is dismissed.
    if(mClosing||SearchPanel().Visibility()!=Visibility::Visible)return;
    const auto live=SearchContext();
    // Closing an earlier background PaneTab only renumbers the same route.
    // The worker's original index is immutable until this UI completion.
    // Rebind it only when the full search context remains identical.
    (void)SearchController::rebaseAfterEarlierTabClosed(
        completion.context,live);
    const auto accepted=mSearchController.accept(completion,live);
    using Disposition=SearchController::Disposition;
    if(accepted.disposition==Disposition::Ignored)return;

    mSearchResultValid=false;
    mSearchResultPaths.clear();
    SearchLocateButton().IsEnabled(false);
    SearchRunButton().IsEnabled(true);
    SearchCancelButton().IsEnabled(false);
    if(accepted.disposition==Disposition::Canceled){
        SearchCountText().Text(L"검색 취소됨 · 결과 없음");
        SearchActiveScopeText().Text(L"검색이 취소되어 결과를 적용하지 않았습니다.");
        return;
    }
    if(accepted.disposition==Disposition::StaleContext){
        SearchActiveScopeText().Text(
            L"검색 위치 또는 입력이 변경되어 이전 결과를 적용하지 않았습니다.");
        SearchCountText().Text(
            L"검색 컨텍스트가 변경되어 이전 결과를 무시했습니다.");
        StatusText().Text(
            L"검색 중 폴더, 탭 또는 검색 입력이 변경됐습니다.");
        return;
    }
    if(accepted.disposition==Disposition::Invalid){
        SearchActiveScopeText().Text(
            L"검색 위치가 유효하지 않아 결과를 표시하지 않았습니다.");
        SearchCountText().Text(
            L"검색할 폴더가 올바르지 않거나 접근할 수 없습니다.");
        StatusText().Text(
            L"검색을 시작할 수 없습니다. 최근 검색 위치는 변경하지 않았습니다.");
        return;
    }

    if(completion.result.indexUnavailable||completion.result.indexTimedOut){
        SearchMatches().Items().Clear();
        SearchActiveScopeText().Text(
            L"Windows 인덱스를 사용할 수 없습니다 · 직접 탐색으로 자동 전환하지 않았습니다.");
        SearchCountText().Text(completion.result.indexTimedOut?
            L"Windows Search 인덱스 응답 시간 초과":
            L"Windows Search 인덱스를 사용할 수 없습니다.");
        StatusText().Text(L"인덱싱된 폴더인지 Windows 검색 설정에서 확인하세요. 직접 탐색으로 자동 전환하지 않았습니다.");
        return;
    }
    if(accepted.disposition!=Disposition::Applied)return;
    mSearchResultContext=completion.context;
    mSearchResultPaths=completion.result.matches;
    mSearchResultValid=true;
    const auto& result=completion.result;
    std::wstring scopeStatus=result.indexOnly?
        L"Windows 인덱스 · 위치: ":L"직접 탐색 · 위치: ";
    scopeStatus+=completion.context.scope;
    scopeStatus+=completion.request.query.includeSubfolders?
        L" · 하위 폴더 포함":L" · 지정한 폴더만";
    if(result.resultLimited||result.traversalLimited||
       result.contentLimited||result.contentRegexLimited)
        scopeStatus+=L" · 일부 결과만 표시됐을 수 있습니다";
    else if(result.indexOnly)
        scopeStatus+=L" · 인덱싱된 항목만 검색";
    else scopeStatus+=L" · 설정된 탐색 한도 안에서 완료";
    SearchActiveScopeText().Text(hstring(scopeStatus));
    auto items=SearchMatches().Items();
    items.Clear();
    for(auto const& file:completion.result.matches){
        TextBlock row;
        row.Text(hstring(file));
        items.Append(row);
    }
    // The results list sits below the bounded 400 px condition scroller.
    // Bring a completed nonempty result into view without changing focus,
    // search ownership, persistence, or any canceled/stale completion.
    if(!completion.result.matches.empty()&&
       SearchPanel().Visibility()==Visibility::Visible){
        SearchMatches().UpdateLayout();
        SearchMatches().StartBringIntoView();
    }
    auto summary=(completion.result.indexOnly?
        std::wstring(L"Windows 인덱스 결과 "):
        std::wstring(L"검색 결과 "))+
        std::to_wstring(completion.result.count)+L"개";
    if(completion.result.indexOnly&&completion.result.count==0)
        summary+=L" · 인덱싱되지 않은 항목은 검색되지 않습니다";
    if(completion.result.resultLimited)
        summary+=L" · 처음 "+std::to_wstring(completion.result.matches.size())+
                 L"개 표시";
    if(completion.result.traversalLimited)
        summary+=L" · 탐색 한도 도달("+std::to_wstring(completion.result.visited)+
                 L"개 검사)";
    if(!completion.request.query.contentTerm.empty()){
        summary+=L" · 내용 "+std::to_wstring(completion.result.contentFilesScanned)+L"개 검사";
        if(completion.result.contentFilesSkipped)
            summary+=L" · "+std::to_wstring(completion.result.contentFilesSkipped)+L"개 건너뜀";
        if(completion.result.contentLimited)summary+=L" · 16 MiB I/O 제한 도달";
        if(completion.result.contentRegexLimited)
            summary+=L" · 내용 정규식 연산 한도 도달";
    }
    SearchCountText().Text(hstring(summary));
    if(completion.request.remember){
        RefreshRecentSearchOptions();
        if(!accepted.recentSaved){
            StatusText().Text(
                L"검색은 완료됐지만 선택한 최근 위치를 저장하지 못했습니다.");
            return;
        }
    }
    StatusText().Text(
        completion.request.remember?
          L"검색 완료 · 선택한 위치를 미리보기 프로필에 저장했습니다.":
          L"검색 완료 · 위치를 저장하지 않았습니다(기본값).");
}
std::wstring MainWindow::SelectedSearchMatchPath(){
    if(mClosing||!mSearchResultValid||
       SearchPanel().Visibility()!=Visibility::Visible)return {};
    if(!SearchController::sameContext(
           mSearchResultContext,SearchContext()))return {};
    const int index=SearchMatches().SelectedIndex();
    if(index<0||static_cast<std::size_t>(index)>=mSearchResultPaths.size())
        return {};
    const auto matches=SearchMatches();
    const auto picked=matches.SelectedItem();
    std::uint32_t liveIndex{};
    if(!picked||!matches.Items().IndexOf(picked,liveIndex)||
       liveIndex!=static_cast<std::uint32_t>(index))return {};
    auto row=picked.try_as<TextBlock>();
    if(!row||std::wstring(row.Text().c_str())!=
       mSearchResultPaths[static_cast<std::size_t>(index)])return {};
    return mSearchResultPaths[static_cast<std::size_t>(index)];
}
void MainWindow::UpdateSearchLocateAvailability(){
    if(mClosing)return;
    if(auto&& locate=SearchLocateButton())
        locate.IsEnabled(!SelectedSearchMatchPath().empty());
}
void MainWindow::OnSearchMatchSelectionChanged(
    IInspectable const&,SelectionChangedEventArgs const&){
    UpdateSearchLocateAvailability();
}
void MainWindow::OnLocateSearchMatch(
    IInspectable const&,RoutedEventArgs const&){
    // A queued click from a closed search must not change the active view,
    // including replacing its status or disabling its new search control.
    if(mClosing||SearchPanel().Visibility()!=Visibility::Visible||
       !SearchController::sameContext(mSearchResultContext,SearchContext()))
        return;
    if(!SearchLocateButton().IsEnabled())return;
    const auto match=SelectedSearchMatchPath();
    if(match.empty())return;
    if(mFileOperations.busy()||mFileOperations.pendingConfirmationToken()){
        StatusText().Text(L"파일 작업이 끝난 뒤 검색 결과로 이동해 주세요.");
        return;
    }
    const auto side=mSearchResultContext.side;
    if(side<0||side>1)return;
    const auto& pane=ActiveWindowTab().model.panes[side];
    if(pane.active!=mSearchResultContext.tab||pane.active>=pane.pending.size()||
       pane.pending[pane.active]){
        // Leave the selected result available for retry after this navigation.
        StatusText().Text(L"현재 폴더 이동이 끝난 뒤 검색 결과로 이동해 주세요.");
        return;
    }
    std::wstring containingFolder;
    try{
        const std::filesystem::path selected(match);
        if(!selected.is_absolute()||selected.parent_path().empty()||
           selected.lexically_normal()!=selected){
            StatusText().Text(L"검색 결과의 폴더 경로가 올바르지 않습니다.");
            return;
        }
        containingFolder=selected.parent_path().native();
    }catch(...){
        StatusText().Text(L"검색 결과 경로를 해석할 수 없습니다.");
        return;
    }
    // QueuePath uses the established isolated Shell navigation, including
    // late-result and failed-navigation guards; never call Shell on the UI
    // thread or launch the file merely to reveal its parent.
    const auto request=QueuePath(mSearchResultContext.side,containingFolder,true);
    if(!request)return;
    auto& reveal=ActiveWindowTab().fileLists[mSearchResultContext.side]
        .fileCommandReveal;
    reveal.clear();
    reveal.target=match;
    // A search result already carries the native item path. Do not select a
    // case-distinct sibling if that exact item is no longer rendered.
    reveal.exactTarget=true;
    reveal.folder=std::move(containingFolder);
    reveal.route=mSearchResultContext.route;
    reveal.tab=mSearchResultContext.tab;
    reveal.navigationRequest=request;
    CloseSearchPanel();
}
void MainWindow::OnSelectSearchRecent(
    IInspectable const& sender,SelectionChangedEventArgs const& args){
    if(mClosing||mPopulatingRecents||!SearchPanel()||
       SearchPanel().Visibility()!=Visibility::Visible)return;
    const auto box=SearchRecentBox();
    if(sender.try_as<ComboBox>()!=box)return;
    const auto live=box.SelectedItem();
    if(!live){
        mSearchRecentAppliedRow=nullptr;
        return;
    }
    const auto added=args.AddedItems();
    const auto index=box.SelectedIndex();
    std::uint32_t liveIndex=0;
    if(index<0||added.Size()!=1||added.GetAt(0)!=live||live==mSearchRecentAppliedRow||
       !box.Items().IndexOf(live,liveIndex)||liveIndex!=static_cast<std::uint32_t>(index))return;
    const auto recent=mSearchController.recentScopes();
    if(liveIndex>=recent.size())return;
    const auto row=live.try_as<ComboBoxItem>();
    if(!row||unbox_value<hstring>(row.Content())!=hstring(recent[liveIndex]))return;
    // A duplicate or old row must not overwrite a newer typed scope.
    mSearchRecentAppliedRow=live;
    SearchScopeBox().Text(hstring(recent[liveIndex]));
    StatusText().Text(L"저장된 위치를 선택했습니다. 기록은 변경하지 않았습니다.");
}
void MainWindow::OnClearSearchRecent(
    IInspectable const&,RoutedEventArgs const&){
    if(mClosing||!SearchPanel()||SearchPanel().Visibility()!=Visibility::Visible)return;
    const bool saved=mSearchController.clearRecent();
    if(saved)RefreshRecentSearchOptions();
    if(saved)
        StatusText().Text(L"최근 검색 위치를 모두 지웠습니다.");
    else StatusText().Text(L"최근 검색 위치 삭제를 저장하지 못했습니다.");
}
} // winrt::FlyExplorer::implementation
