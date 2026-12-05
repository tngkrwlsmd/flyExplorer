#pragma once
#include "DetailColumnHandle.h"
#include "MainWindow.g.h"
#include "ShellHeader.xaml.h"
#include "NavigationSidebar.xaml.h"
#include "FileToolbar.xaml.h"
#include "StatusFooter.xaml.h"
#include "file_list_state.h"
#include "window_workspace_controller.h"
#include "folder_tab_detach.h"
#include <functional>
#include "session_coordinator.h"
#include "shell_navigation_controller.h"
#include "file_operation_controller.h"
#include "file_open_controller.h"
#include "file_metadata_controller.h"
#include "file_detail_controller.h"
#include "preview_controller.h"
#include "preferences_coordinator.h"
#include "workspace_restore_coordinator.h"
#include "search_controller.h"
#include "recent_activity_controller.h"
#include "folder_view_controller.h"
#include "../../src/base/shell_transfer_core.h"
#include "../../src/base/shell_clipboard_core.h"
#include "../../src/base/file_command_core.h"
#include "../../src/base/shell_navigation_core.h"
#include "../../src/base/explorer_ui_state.h"
#include "../../src/base/bookmark_store.h"
#include "../../src/base/file_favorites.h"
#include "../../src/base/filter_rule_store.h"
#include "../../src/base/search_preset_store.h"
#include "m19_workspace.h"
#include "m19_search.h"
#include <array>
#include <memory>
#include <optional>
#include <vector>
#include <filesystem>
#include <winrt/Windows.ApplicationModel.DataTransfer.h>

namespace winrt::FlyExplorer::implementation
{
    struct MainWindow : MainWindowT<MainWindow>
    {
        MainWindow();
        explicit MainWindow(bool detachedSession);
        using DetachSeed=fxfile::previewtabs::FolderTabDetach;
        using DetachCompletion=std::function<bool(bool)>;
        using DetachLauncher=std::function<bool(DetachSeed,DetachCompletion)>;
        void SetDetachLauncher(DetachLauncher launcher){mDetachLauncher=std::move(launcher);}
        bool StartDetachedFolder(DetachSeed seed,DetachCompletion completion);
        void OnDetachFolderTabClicked(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        ~MainWindow();
        int32_t MyProperty();
        void MyProperty(int32_t value);

        void OnBackClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnForwardClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnUpClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnAddressKeyDown(IInspectable const&, Microsoft::UI::Xaml::Input::KeyRoutedEventArgs const&);
        void OnAddressGotFocus(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnAddressTextChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::TextChangedEventArgs const&);
        void OnAddressSuggestionClicked(IInspectable const&,
            Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnAddressLostFocus(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnAddressDisplayClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnBreadcrumbSegmentClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnQuickSearchKeyDown(IInspectable const&, Microsoft::UI::Xaml::Input::KeyRoutedEventArgs const&);
        void OnShellSizeChanged(IInspectable const&, Microsoft::UI::Xaml::SizeChangedEventArgs const&);
        void OnSearchPanelSizeChanged(IInspectable const&, Microsoft::UI::Xaml::SizeChangedEventArgs const&);
        void OnHomeOverviewSizeChanged(IInspectable const&, Microsoft::UI::Xaml::SizeChangedEventArgs const&);
        void OnNewTabClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnCloseTabClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void CloseFolderTab(int side,std::size_t index);
        void OnSplitClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnActivateLeft(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnActivateRight(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnHomeClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnHomeFolderClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnHomeManageBookmarksClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnHomeManageActivityClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void ShowHomeOverview();
        void RefreshHomeOverview();
        void OpenRecentActivityFilePath(std::wstring const& path);
        void OnDocumentsClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnDownloadsClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnThisPCClicked(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
        void ApplyThemeChoice(int selection);
        void UpdateCaptionButtonTheme();
        void ExecuteFileCommand(fxfile::filecommand::Kind kind);
        void BeginFileNameCommand(fxfile::filecommand::Kind kind);
        bool IsCurrentFileListSelection(int side,
            Microsoft::UI::Xaml::Controls::ListView const& view,IInspectable const& picked);
        void ToggleNameFilter(int side);
        void OnLeftTabSelectionChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
        void OnRightTabSelectionChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
        void OnPaneTabCloseRequested(
            Microsoft::UI::Xaml::Controls::TabView const&,
            Microsoft::UI::Xaml::Controls::TabViewTabCloseRequestedEventArgs const&);
        void OnLeftFileDoubleTapped(IInspectable const&,
            Microsoft::UI::Xaml::Input::DoubleTappedRoutedEventArgs const&);
        void OnRightFileDoubleTapped(IInspectable const&,
            Microsoft::UI::Xaml::Input::DoubleTappedRoutedEventArgs const&);
        void ActivatePaneFromListTap(int side,IInspectable const&,
            Microsoft::UI::Xaml::Input::TappedRoutedEventArgs const&);
        void OnLeftPaneTapped(IInspectable const&,
            Microsoft::UI::Xaml::Input::TappedRoutedEventArgs const&);
        void OnRightPaneTapped(IInspectable const&,
            Microsoft::UI::Xaml::Input::TappedRoutedEventArgs const&);
        void OnLeftFileKeyDown(IInspectable const&,
            Microsoft::UI::Xaml::Input::KeyRoutedEventArgs const&);
        void OnRightFileKeyDown(IInspectable const&,
            Microsoft::UI::Xaml::Input::KeyRoutedEventArgs const&);
        void OnAddBookmark(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnAddFileFavorite(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnOpenFileFavorite(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnRemoveFileFavorite(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnFileFavoriteSelectionChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
        void OnToggleBookmarks(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnBookmarkSelectionChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
        void OnRenameBookmark(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnDeleteBookmark(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnMoveBookmarkUp(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnMoveBookmarkDown(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnImportBookmarks(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnToggleFilterRules(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnFilterRuleSelectionChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
        void OnNewFilterRule(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnSaveFilterRule(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnApplyFilterRule(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnDeleteFilterRule(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnToggleRecentActivity(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnRecentActivityOptInClicked(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnRecentActivitySelectionChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
        void OnClearRecentActivity(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnOpenRecentActivityFile(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnOpenRecentActivityFolder(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnRemoveRecentActivityFile(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnRemoveRecentActivityFolder(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnToggleWorkspaces(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnSaveWorkspace(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnOpenWorkspace(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnToggleSearch(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnToggleSearchResults(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnToggleFileInfoPane(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnRevealTextPreview(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnFileInfoViewportSizeChanged(IInspectable const&,Microsoft::UI::Xaml::SizeChangedEventArgs const&);
        void OnToggleTextPreview(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnApplyShortcuts(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnResetShortcuts(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void UpdateSearchModeGuidance();
        void OnSearchModeCriteriaChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
        void OnSearchOptionCriteriaChanged(IInspectable const&,
            Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnSearchContentCriteriaChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::TextChangedEventArgs const&);
        void OnRunSearch(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnCancelSearch(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnSearchMatchSelectionChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
        void OnLocateSearchMatch(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnSelectSearchRecent(IInspectable const&,
            Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
        void OnClearSearchRecent(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnSearchPresetSelectionChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
        void OnNewSearchPreset(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnSaveSearchPreset(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnApplySearchPreset(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnDeleteSearchPreset(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnCreateFolder(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnRenameSelected(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnWindowsCopy(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnWindowsCut(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnWindowsPaste(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnExternalWindowsContextMenu(IInspectable const&,
             Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnSavePrivateSession(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnRestorePrivateSession(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnClearPrivateSession(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnCopySelected(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnMoveSelected(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnRecycleSelected(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnCancelTransfer(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void ApplyNameFilter(int side,std::wstring text);
        void OnNameFilterChanged(
            IInspectable const&,
            Microsoft::UI::Xaml::Controls::TextChangedEventArgs const&);
        void OnLoadMoreFiles(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnLoadPreviousFiles(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
        void OnNameColumnWidthChanged(
            IInspectable const&,
            Microsoft::UI::Xaml::Controls::Primitives::RangeBaseValueChangedEventArgs const&);
        void OnDetailColumnResizePointerPressed(
            IInspectable const&,
            Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const&);
        void ApplyDetailColumnPointerPosition();
        bool ApplyDetailColumnHoverCursor();
        void UpdateDetailColumnInputSite(bool gripHovered);
        static LRESULT CALLBACK OnDetailColumnCursorMessage(
            HWND,UINT,WPARAM,LPARAM,UINT_PTR,DWORD_PTR);
        static LRESULT CALLBACK OnDetailColumnInputCursorMessage(
            HWND,UINT,WPARAM,LPARAM,UINT_PTR,DWORD_PTR);
        void OnDetailColumnResizePointerMoved(
            IInspectable const&,
            Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const&);
        void OnDetailColumnResizePointerReleased(
            IInspectable const&,
            Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const&);
        void OnDetailColumnResizePointerCaptureLost(
            IInspectable const&,
            Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const&);
        void ShowAppFileContextMenu(int side,
            Microsoft::UI::Xaml::Controls::ListViewItem const& anchor,
            Windows::Foundation::Point const& position);
        void ShowAppBackgroundContextMenu(int side,
            Microsoft::UI::Xaml::FrameworkElement const& anchor,
            Windows::Foundation::Point const& position);
        void OnFileRightTapped(IInspectable const&,
            Microsoft::UI::Xaml::Input::RightTappedRoutedEventArgs const&);
        void OnFileSelectionChanged(IInspectable const&,
            Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
        void ChangeFileSelection(bool invert);
        void OnFileSelectionKeyUp(IInspectable const&,
            Microsoft::UI::Xaml::Input::KeyRoutedEventArgs const&);
        bool IsCurrentRenderedFileRow(int side,
            Microsoft::UI::Xaml::Controls::ListView const& view,
            Microsoft::UI::Xaml::Controls::ListViewItem const& row,
            std::uint64_t logical,std::wstring const& path);
        void OnFileDragItemsStarting(IInspectable const&,
            Microsoft::UI::Xaml::Controls::DragItemsStartingEventArgs const&);
        void OnFileRowDragStarting(int side,
            Microsoft::UI::Xaml::UIElement const&,
            Microsoft::UI::Xaml::DragStartingEventArgs const&);
        void OnFileRowPointerPressed(int side,IInspectable const&,
            Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const&);
        void OnFileRowPointerReleased(int side,IInspectable const&,
            Microsoft::UI::Xaml::Input::PointerRoutedEventArgs const&);
        void OnFileDragOver(IInspectable const&,
            Microsoft::UI::Xaml::DragEventArgs const&);
        winrt::fire_and_forget OnFileDrop(IInspectable const&,
            Microsoft::UI::Xaml::DragEventArgs const&);
        void RunTransfer(fxfile::shelltransfer::Kind);
        void UpdateSort(int selection);
        void UpdateView(int selection);
        void RememberCurrentFolderView(bool remember);
        void ToggleListDisplay(int option);
        void ToggleGroupByType();
        void ToggleGroupMode(int mode);
        void OnHeaderSortClicked(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);

    private:
        bool mDetachedSession=false;
        bool mDetachPending=false;
        std::uint64_t mDetachSerial=0;
        DetachLauncher mDetachLauncher;
        std::optional<DetachSeed> mInboundDetach;
        DetachCompletion mDetachCompletion;
        std::uint64_t mDetachRequest=0,mDetachRoute=0;
        bool CanDetachFolder() const;
        void FinishDetachedFolder(bool accepted);
        fxfile::previewtabs::WindowWorkspaceController mWorkspace{};
        fxfile::sessioncoord::SessionCoordinator mSessionCoordinator{};
        std::uint64_t mSessionNotice=0;
        fxfile::previewtabs::WindowTabState& ActiveWindowTab(){
            return mWorkspace.active();
        }
        fxfile::previewtabs::WindowTabState const& ActiveWindowTab() const{
            return mWorkspace.active();
        }
        bool CreateWindowTab(std::wstring const& startPath);
        bool ActivateWindowTab(std::size_t index);
        bool CloseWindowTab(std::size_t index);
        void SuspendActiveWindowTab();
        void ApplyPaneSplitLayout();
        void ApplyActiveWindowTab(winrt::hstring const& status);
        void ReleaseWindowTabRoutes(fxfile::previewtabs::WindowTabState& state);
        void PrepareXamlForClose() noexcept;
        void PrepareForClose() noexcept;
        void RefreshWindowTabs();
        std::wstring WindowTabLabel(fxfile::previewtabs::WindowTabState const&) const;
        fxfile::previewprefs::PreferencesCoordinator mPreferencesCoordinator{};
        fxfile::previewops::FileOperationController mFileOperations{};
        // A name edit is bound to the exact workspace, pane tab, route and
        // rename source selected when the editor opened. Never retarget an
        // in-progress edit to whatever is selected when Enter is pressed.
        struct PendingNameEdit final {
            fxfile::filecommand::Kind kind;
            fxfile::previewops::FileOperationController::Context context{};
            std::wstring source{};
        };
        std::optional<PendingNameEdit> mPendingNameEdit{};
        // Reusable XAML controls expose their inner primitives to the
        // existing M2.1 callers without coupling native state to views.
        winrt::FlyExplorer::implementation::FileToolbar* fileBar(){
            return winrt::get_self<implementation::FileToolbar>(ToolbarView());
        }
        winrt::FlyExplorer::implementation::StatusFooter* footer(){
            return winrt::get_self<implementation::StatusFooter>(FooterView());
        }
        Microsoft::UI::Xaml::Controls::TextBox FileNameBox(){
            return fileBar()->FileNameBox();
        }
        Microsoft::UI::Xaml::Controls::AppBarButton CreateFolderButton(){
            return fileBar()->CreateFolderButton();
        }
        Microsoft::UI::Xaml::Controls::AppBarButton RenameButton(){
            return fileBar()->RenameButton();
        }
        Microsoft::UI::Xaml::Controls::TextBlock StatusText(){
            return footer()->StatusText();
        }
        Microsoft::UI::Xaml::Controls::TextBlock ActivePaneText(){
            return footer()->ActivePaneText();
        }
        Microsoft::UI::Xaml::Controls::TextBlock ItemCountText(){
            return footer()->ItemCountText();
        }
        Microsoft::UI::Xaml::Controls::TextBlock SelectionCountText(){
            return footer()->SelectionCountText();
        }
        using FileDetail=fxfile::previewlist::FileDetail;
        using FileMetadata=fxfile::previewlist::FileMetadata;
        using FileViewMode=fxfile::previewlist::FileViewMode;
        fxfile::previewmetadata::FileMetadataController mFileMetadata{};
        fxfile::previewdetail::FileDetailController mFileDetails{};
        fxfile::previewctrl::PreviewController mTextPreviewController{};
        void SyncTextPreviewToggle();
        void QueueTextPreview();
        void CancelTextPreview() noexcept;
        std::uint64_t mTextPreviewSuspendedNavigation=0;
        void SuspendTextPreviewForNavigation(std::uint64_t request);
        void ResumeTextPreviewAfterNavigation(std::uint64_t request);
        void ScheduleFileMetadata(int side,bool force=false);
        void ScheduleFileDetails(int side,bool force=false);
        void ClearFileDetails(int side);
        Microsoft::UI::Dispatching::DispatcherQueueTimer mTransferTimer{nullptr};
        void InitializePrivateSession();
        void LoadPrivateSession(bool explicitRequest);
        std::vector<std::wstring> mClipboardSources;
        std::wstring mClipboardParent;
        bool mClipboardMove=false;
        std::wstring mPrivateDragToken,mPrivateDragParent;
        std::vector<std::wstring> mPrivateDragSources;
        std::uint64_t mPrivateDragRoute=0;
        int mPrivateDragSide=-1;
        bool mFileRowPointerArmed=false;
        std::uint32_t mFileRowPointerId=0;
        std::uint64_t mFileRowPointerLogical=0;
        std::wstring mFileRowPointerPath;
        int mFileRowPointerSide=-1;
        LONG mFileRowPointerScreenX=0;
        LONG mFileRowPointerScreenY=0;
        Microsoft::UI::Xaml::UIElement mFileRowPointerElement{nullptr};
        Microsoft::UI::Dispatching::DispatcherQueueTimer mFileRowDragTimer{nullptr};
        bool mDropReading=false;
        bool CanAcceptFileDrop(int side) const;
        void ResetFileRowPointerDrag() noexcept;
        void PollFileRowPointerDrag();
        std::wstring CurrentPointerDragPath(int side,
            Microsoft::UI::Xaml::Controls::ListViewItem const&,std::uint64_t logical);
        winrt::fire_and_forget StartFileRowDragAsync(
            Microsoft::UI::Xaml::Controls::ListViewItem,std::uint32_t pointerId,
            int side,std::uint64_t logical,std::wstring path);
        bool FileListOwnsShortcutInput(
            Microsoft::UI::Xaml::Controls::ListView const& view,
            Microsoft::UI::Xaml::Input::KeyRoutedEventArgs const& args);
        bool ActivateFileListForShortcut(int side);
        void PasteFromFileListShortcut(int side);
        void HandleFileShortcut(int side,
            Microsoft::UI::Xaml::Input::KeyRoutedEventArgs const& args);
        void StartInternalPaste();
        bool CopySelectedToWindowsClipboard(int side,bool cut,bool pathsOnly=false);
        void PasteFromWindowsClipboard();

        using FileOperationController=fxfile::previewops::FileOperationController;
        // R07-21: use the actual WinUI dispatcher, but do not retain a
        // destroyed MainWindow in a detached worker or queued completion.
        // This Post also serves the isolated restore boundary.
        FileOperationController::Post FileOperationUiPost();
        // R07-21B: completion reporting is bound to the exact originating
        // WindowTab, pane, PaneTab, route and visible folder.
        FileOperationController::RestoreCallback FileOperationRestoreCallback();
        // R07-23D: the only WinUI composition boundary consumes the
        // controller-owned candidate itself after checking the live owner.
        // It remains private; the explicit folder-menu action is separate.
        void UndoLastFileRename(int side,std::uint64_t expectedTicket);
        std::uint64_t mUserRenameRestoreTicket=0;
        Microsoft::UI::Dispatching::DispatcherQueueTimer mUserRenameRestoreTimer{nullptr};
        FileOperationController::StartStatus StartPendingRenameRestoreForCurrentOwner(
            FileOperationController::Context liveContext,
            std::uint64_t expectedTicket=0);
#if defined(FLYEXPLORER_R07_OWNED_RUNTIME_TEST)
        // Compiled only into an explicitly requested owned-validation binary.
        // Normal product builds have neither this state nor its environment path.
        bool mOwnedR07RestoreRuntimeActive=false;
        std::wstring mOwnedR07RestoreTracePath{};
        // One test-owned rename may wait for its exact in-flight Shell refresh.
        // No timer, user command, or personal-file retry is enabled.
        std::optional<FileOperationController::Context> mOwnedR07RestoreWaitingContext{};
        std::uint64_t mOwnedR07RestoreWaitingRequest=0;
        void ResumeOwnedR07RestoreAfterRefresh(int side,std::size_t tab,
            std::uint64_t request,bool settled);
        std::optional<FileOperationController::RestoreCompletion> mOwnedR07DeferredCompletion{};
        std::uint64_t mOwnedR07CompletionRequest=0;
        bool DeferOwnedR07Completion(FileOperationController::RestoreCompletion& completion);
        void ResumeOwnedR07CompletionAfterRefresh(int side,std::size_t tab,
            std::uint64_t request,bool settled);
        void RejectOwnedR07Completion(char const* stage);
#endif
        bool RestoreCompletionContextCurrent(
            FileOperationController::Context const& origin) const;
        void OnRenameRestoreCompleted(
            FileOperationController::RestoreCompletion completion);
        FileOperationController::Context FileOperationContext(int side,bool includePeer=false) const;
        bool CanLaunchFileFromList(FileOperationController::Context const& context) const;
        bool ShareSelectionStillCurrent(int side,
            FileOperationController::Context const& origin,
            std::uint64_t logical,std::wstring const& path);
        winrt::fire_and_forget ShareSelectedWithWindows(int side);
        // Window-owned callback: no global share state, no persistent file paths.
        Windows::ApplicationModel::DataTransfer::DataTransferManager
            mShareManager{nullptr};
        winrt::event_token mShareRequestedToken{};
        bool mShareHandlerRegistered=false;
        std::uint64_t mShareRevision=0;
        void SetFileButtonsBusy(bool busy,bool cancellable);
        void StartTransfer(fxfile::shelltransfer::Request request,bool counterpartPane=false);
        void ApplyTransferStartStatus(
            FileOperationController::StartStatus status,std::size_t recycleCount=0,
            std::uint64_t confirmationWindow=0);
        void OnTransferCompleted(FileOperationController::TransferCompletion completion);
        void OnFileCommandCompleted(FileOperationController::FileCommandCompletion completion);
        winrt::fire_and_forget ConfirmCollision(
            std::size_t requested,std::size_t collided,bool allowSkip,
            std::size_t previouslySkipped,std::uint64_t token);
        winrt::fire_and_forget ConfirmRecycle(
            std::size_t count,std::uint64_t token);
        bool mPopulatingTabs = false;
        bool mSuppressWindowTabRefresh = false;
        bool mClosing = false;
        std::uint64_t mNavigationLoadingRequest=0;
        bool mPopulatingFileLists = false;
        // Both fixed XAML ListViews initially use ExplorerVerticalItemsPanel.
        std::array<int,2> mAppliedItemsPanels{{0,0}};
        void UpdateFooterSummary();
        void UpdateFileInfoPane();
        void ApplyFileInfoPaneLayout();
        void PersistPreferences();
        void UpdateSelectionChrome();
        void UpdateCommandAvailability();
        void QueueSelectionPresentationUpdate();
        std::unique_ptr<fxfile::previewnav::ShellNavigationController> mShellNavigation;
        bool mOwnedShellNotifyTest=false;
        bool mOwnedComExhaustOnVirtual=false;
        int mOwnedMetadataSortMode=-1;
        bool mOwnedMetadataSortConsumed=false;
        bool mOwnedMetadataForceIsolated=false;
        bool mOwnedNetworkDetailForce=false;
        bool mOwnedRemovableDetailForce=false;
        void InitializeOwnedMetadataSortTest();
        void RunOwnedMetadataSortTestIfReady();
        Microsoft::UI::Dispatching::DispatcherQueueTimer
            mOwnedSearchVisualTimer{nullptr};
        Microsoft::UI::Dispatching::DispatcherQueueTimer
            mOwnedShellProviderVisualTimer{nullptr};
        std::wstring mOwnedNetworkVisualCapturePath{};
        std::wstring mOwnedShellProviderVisualCapturePath{};
        // Explicit, test-owned F05 XAML pixels; disabled in normal launches.
        Microsoft::UI::Dispatching::DispatcherQueueTimer
            mOwnedF05VisualTimer{nullptr};
        std::wstring mOwnedF05VisualCaptureDirectory{};
        Microsoft::UI::Dispatching::DispatcherQueueTimer
            mOwnedF05VisualGroupTimer{nullptr};
        void InitializeOwnedF05VisualCaptureTest();
        void ScheduleOwnedF05VisualCapture(std::wstring stage);
        void InitializeOwnedSearchVisualCaptureTest();
        void InitializeOwnedNetworkVisualCaptureTest();
        void InitializeOwnedShellProviderVisualCaptureTest();
        void ScheduleOwnedShellProviderVisualCaptureIfNeeded(int side);
        void CaptureOwnedNetworkVisualIfReady();
        winrt::fire_and_forget CaptureOwnedRootVisualAsync(
            std::wstring path);
        fxfile::previewrestore::WorkspaceRestoreCoordinator mWorkspaceRestore{};
        fxfile::bookmarks::Store mBookmarks{};
        fxfile::filefavorites::Controller mFileFavorites{};
        void RefreshFileFavorites();
        bool EnsureFileFavoritesReady();
        std::wstring SelectedFileFavoritePath();
        void ReportFileFavoriteMutation(fxfile::filefavorites::Result result);
        bool mPopulatingBookmarks=false;
        bool mBookmarkStoreLoaded=false;
        std::uint64_t mBookmarkButtonsWindow=0;
        int mBookmarkButtonsPane=-1;
        bool EnsureBookmarkStoreWritable();
        IInspectable mBookmarkEditorItem{nullptr};
        bool BookmarkEditorMatchesSelection(int selected);
        void MoveSelectedBookmark(int offset);
        void InitializeBookmarks();
        bool OpenBookmarkFolder(std::wstring const& path);
        void RefreshBookmarks();
        void RefreshBookmarkManager(int selected);
        fxfile::filterrules::Store mFilterRules{};
        bool mPopulatingFilterRules=false;
        bool mFilterRuleStoreLoaded=false;
        bool mFilterRuleEditorNeedsSelection=false;
        bool EnsureFilterRuleStoreWritable();
        IInspectable mFilterRuleEditorItem{nullptr};
        struct FilterRuleApplyOwner final {
            std::uint64_t window=0,route=0;
            int side=-1;
            std::wstring folder;
            bool operator==(FilterRuleApplyOwner const&) const=default;
        } mFilterRuleApplyOwner;
        FilterRuleApplyOwner CaptureFilterRuleApplyOwner();
        bool FilterRuleEditorMatchesSelection(int selected);
        void InitializeFilterRules();
        void RefreshFilterRuleManager(int selected);
        fxfile::previewfolderview::FolderViewController mFolderViews{};
        fxfile::previewactivity::RecentActivityController mRecentActivity{};
        std::uint64_t mRecentActivityViewRevision=0;
        void RefreshRecentActivityPanel(bool preserveSelection=false);
        fxfile::previewsearch::SearchController mSearchController{};
        // UI-only bounded snapshot of the last accepted search results. Never
        // persisted; scope/WindowTab/PaneTab/route/query are checked on action.
        fxfile::previewsearch::SearchController::Context mSearchResultContext{};
        std::vector<std::wstring> mSearchResultPaths{};
        bool mSearchResultValid=false;
        fxfile::searchpresets::Store mSearchPresets{};
        bool mPopulatingRecents=false;
        winrt::Windows::Foundation::IInspectable mSearchRecentAppliedRow{nullptr};
        std::uint64_t mWorkspaceOpenNoticeRequest=0;
        std::uint64_t mExternalFolderOpenNoticeRequest=0;
        bool mPopulatingSearchPresets=false;
        winrt::Windows::Foundation::IInspectable mSearchPresetAppliedRow{nullptr};
        bool mSearchPresetStoreLoaded=false;
        bool EnsureSearchPresetStoreWritable();
        void InitializeSearchPresets();
        void RefreshSearchPresetManager(int selected, bool preserveNameDraft=false);
        fxfile::searchpresets::Preset SearchPresetFromUi();
        void ApplySearchPresetToUi(fxfile::searchpresets::Preset const& value);
        void EnsureExpandedPanelFits();
        void InitializeM19();
        std::uint64_t QueuePath(int side,std::wstring path,bool refreshSearchTarget=false);
        void QueuePidl(int side,fxfile::shellnav::Location target,
                       fxfile::shellnav::NavigationAction action);
        bool QueueNextFolderPage(int side,bool completeFolder);
        void OnNativeResult(fxfile::shellnav::IsolatedResult result);
        void OnNativeChange(std::uint64_t route,std::uint64_t token);
        void UpdateWatch(int side,bool force=false);
        fxfile::shellnav::Session &Current();
        std::filesystem::path HomePath() const;
        void Refresh(winrt::hstring const& status = L"Ready",
                     bool preserveAddressDraft=false);
        void UpdateNavigationChrome();
        void RefreshTabs(int side);
        bool mColumnControlsReady=false;
        bool mDetailColumnPointerDrag=false;
        int mDetailColumnPointerSide=-1;
        int mDetailColumnPointerColumn=-1;
        // Bind a 16ms pointer drag to its originating workspace and PaneTab.
        // Column widths are pane-local, but stale events must not cross views.
        std::uint64_t mDetailColumnPointerWindowIdentity=0;
        std::size_t mDetailColumnPointerPaneTab=0;
        std::uint64_t mDetailColumnPointerRoute=0;
        std::uint32_t mDetailColumnPointerId=0;
        std::uint64_t mBackgroundContextMenuGeneration=0;
        std::uint64_t mExternalContextRequest=0;
        std::uint64_t mPaneSplitGeneration=0;
        LONG mDetailColumnPointerLastScreenX=0;
        Microsoft::UI::Dispatching::DispatcherQueueTimer mDetailColumnDragTimer{nullptr};
        // L08: native cursor correction only while the owned window is
        // foreground and the mouse is inside a visible 12px column handle.
        HWND mDetailColumnHoverHwnd{};
        bool mDetailColumnHoverSubclassInstalled=false;
        // WinUI 3 mouse input is delivered by an owned child HWND, not the
        // app's top-level AppWindow HWND. Subclass only if it is same-thread.
        HWND mDetailColumnInputHwnd{};
        bool mDetailColumnInputSubclassInstalled=false;
        // L08 opt-in owned GUI diagnostic counters; no persistent logging.
        std::uint32_t mL08HoverTimerTicks=0;
        std::uint32_t mL08HoverCursorMessages=0;
        // Opt-in root XAML routed-pointer control: distinguish input delivery
        // from a narrow DetailColumnHandle PointerEntered notification.
        std::uint32_t mL08RootPointerMoves=0;
        std::uint32_t mL08HoverMatches=0;
        std::wstring mL08HoverLastReason=L"not-sampled";
        LONG mL08HoverLastX=0;
        LONG mL08HoverLastY=0;
        LONG mL08HoverLeftNameX=0;
        LONG mL08HoverLeftNameY=0;
        LONG mL08HoverLeftNameW=0;
        LONG mL08HoverLeftNameH=0;
        Microsoft::UI::Dispatching::DispatcherQueueTimer mDetailColumnHoverTimer{nullptr};
        double mShellWidth=972.0;
        std::array<int,2> mDetailLayoutProfiles{{-1,-1}};
        double DetailPaneWidth(int side) const;
        int DetailLayoutProfile(int side) const;
        std::array<Microsoft::UI::Xaml::GridLength,4> DetailColumnWidths(int side) const;
        void ApplyDetailColumnLayout(int side);
        void ShowExternalWindowsContextMenu(int side,bool propertiesOnly=false,
                                            bool currentFolder=false);
        void ShowCurrentFolderProperties(int side);
        void RevealSelectedInWindowsExplorer(int side);
        void OpenCurrentFolderInWindowsExplorer(int side);
        void OpenCurrentFolderInWindowsTerminal(int side);
        void UpdateViewPresentation(int side);
        void UpdateSortPresentation(int side);
        void UpdateBreadcrumb(std::wstring const& address);
        bool IsLiveBreadcrumbButton(Microsoft::UI::Xaml::Controls::Button const&);
        std::optional<std::vector<std::wstring>> CollectAddressSuggestions(
            std::wstring const& draft,std::wstring const* exactTarget=nullptr);
        void UpdateAddressSuggestions();
        bool AddressSuggestionsMatchEdit();
        void HideAddressSuggestions();
        struct AddressSuggestionOwner {
            std::wstring draft;
            std::uint64_t windowIdentity=0,route=0;
            int side=-1;
        } mAddressSuggestionOwner{};
        std::uint64_t mAddressFocusEpoch=0;
        void FillFiles(int side);
        bool OpenFolder(std::wstring const& path);
        void ActivatePane(int side);
        void UpdateActivePaneChrome();
        void OpenSelectedFolder(int side);
        void OpenDoubleTappedFile(int side,IInspectable const& sender,
            Microsoft::UI::Xaml::Input::DoubleTappedRoutedEventArgs const& args);
        void OpenSelectedWith(int side);
        fxfile::previewops::FileOpenController mFileOpen;
        void OpenFolderInNewPaneTab(
            int side,std::wstring path,
            Microsoft::UI::Xaml::Controls::Button const& breadcrumbOwner={nullptr});
        void ApplyWorkspace(fxfile::preview::Workspace&&);
        void QueueNextWorkspaceTab(int side);
        using SearchController=fxfile::previewsearch::SearchController;
        SearchController::Context SearchContext();
        std::wstring SelectedSearchMatchPath();
        void UpdateSearchLocateAvailability();
        void RefreshRecentSearchOptions();
        void ResetInterruptedSearchPresentation(const wchar_t* reason);
        void CloseSearchPanel();
        void ShowSearchPanel();
        void OnSearchCompleted(SearchController::Completion completion);
        bool WorkspaceModel(fxfile::preview::Workspace&,std::wstring& reason) const;
    };
}
namespace winrt::FlyExplorer::factory_implementation
{
    struct MainWindow : MainWindowT<MainWindow, implementation::MainWindow> {};
}
