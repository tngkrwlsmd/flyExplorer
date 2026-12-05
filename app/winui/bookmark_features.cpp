#include "pch.h"
#include "MainWindow.xaml.h"
#include <filesystem>
#include <winrt/Microsoft.UI.Xaml.Automation.h>

using namespace winrt;
using namespace Microsoft::UI::Xaml;
using namespace Microsoft::UI::Xaml::Controls;
using namespace Microsoft::UI::Xaml::Automation;

namespace winrt::FlyExplorer::implementation {
namespace {

std::wstring defaultBookmarkName(std::wstring const& path)
{
    try {
        const std::filesystem::path value(path);
        auto name = value.filename().native();
        if (!name.empty()) return name;
        name = value.root_name().native();
        if (!name.empty()) return name;
    } catch (...) {
    }
    return path;
}

} // namespace

void MainWindow::InitializeBookmarks()
{
    mBookmarkStoreLoaded = mBookmarks.load();
    RefreshBookmarks();
    RefreshBookmarkManager(-1);
    if (!mBookmarkStoreLoaded)
        StatusText().Text(
            L"북마크 파일을 읽지 못했습니다. 확인 전에는 저장하지 않습니다.");
}

bool MainWindow::EnsureBookmarkStoreWritable()
{
    if (mClosing) return false;
    if (mBookmarkStoreLoaded) return true;
    // The in-memory list did not originate from a successful read. Even
    // if save() can now parse the repaired file, the list still lacks it.
    mBookmarkStoreLoaded = mBookmarks.load();
    if (!mBookmarkStoreLoaded) {
        StatusText().Text(L"기존 북마크를 읽을 수 없어 변경하지 않았습니다.");
        return false;
    }
    RefreshBookmarks();
    RefreshBookmarkManager(-1);
    // Selection and the edit fields may now describe different items.
    StatusText().Text(L"기존 북마크를 다시 불러왔습니다. 대상 확인 후 다시 시도하세요.");
    return false;
}

bool MainWindow::OpenBookmarkFolder(std::wstring const& path)
{
    if(mClosing||path.empty())return false;
    const int side=ActiveWindowTab().model.activePane;
    if(!QueuePath(side,path))return false;
    mWorkspaceRestore.reset(side);
    HomeOverviewPanel().Visibility(Visibility::Collapsed);
    return true;
}

void MainWindow::RefreshBookmarks()
{
    const auto ownerWindow=ActiveWindowTab().identity;
    const auto ownerPane=ActiveWindowTab().model.activePane;
    auto children = BookmarkButtonsPanel().Children();
    hstring focusedPath;
    if (!mClosing && mBookmarkButtonsWindow == ownerWindow &&
        mBookmarkButtonsPane == ownerPane) {
        for (auto const& child : children) {
            auto button = child.try_as<Button>();
            if (button && button.FocusState() == FocusState::Keyboard && button.Tag()) {
                focusedPath = unbox_value<hstring>(button.Tag());
                break;
            }
        }
    }
    mBookmarkButtonsWindow=ownerWindow;
    mBookmarkButtonsPane=ownerPane;
    children.Clear();
    auto const& items = mBookmarks.items();
    if (items.empty()) {
        TextBlock empty;
        empty.Text(L"북마크 없음");
        empty.Opacity(0.58);
        empty.VerticalAlignment(VerticalAlignment::Center);
        children.Append(empty);
        if(HomeOverviewPanel().Visibility()==Visibility::Visible)
            RefreshHomeOverview();
        return;
    }

    const auto weak = get_weak();
    Button focusButton{nullptr};
    for (auto const& item : items) {
        Button button;
        button.Height(28);
        button.MinWidth(36);
        button.MaxWidth(180);
        button.Padding(Thickness{8, 0, 8, 0});
        button.Content(box_value(hstring(item.name)));
        ToolTipService::SetToolTip(button, box_value(hstring(item.path)));
        AutomationProperties::SetName(
            button, hstring(L"북마크 " + item.name));
        const auto target = item.path;
        auto key = hstring(target);
        button.Tag(box_value(key));
        if (!focusedPath.empty() && key == focusedPath)
            focusButton = button;
        button.Click([weak, target, ownerWindow, ownerPane](IInspectable const& sender,
                                   RoutedEventArgs const&) {
            if (auto ui = weak.get()) {
                if(ui->mClosing||ui->ActiveWindowTab().identity!=ownerWindow||
                   ui->ActiveWindowTab().model.activePane!=ownerPane)return;
                auto currentButton=sender.try_as<Button>();
                std::uint32_t index=0;
                if(!currentButton||
                   !ui->BookmarkButtonsPanel().Children().IndexOf(currentButton,index))
                    return;
                // A still-attached button cannot open a removed bookmark.
                auto const& saved=ui->mBookmarks.items();
                if(std::none_of(saved.begin(),saved.end(),
                    [&](auto const& item){return item.path==target;}))
                    return;
                if (!ui->OpenBookmarkFolder(target))
                    ui->StatusText().Text(
                        L"북마크 위치를 열 수 없습니다.");
            }
        });
        children.Append(button);
    }
    if (focusButton && !mClosing && ActiveWindowTab().identity == ownerWindow &&
        ActiveWindowTab().model.activePane == ownerPane)
        (void)focusButton.Focus(FocusState::Keyboard);
    if(HomeOverviewPanel().Visibility()==Visibility::Visible)
        RefreshHomeOverview();
}

void MainWindow::RefreshBookmarkManager(int selected)
{
    struct Guard final {
        bool& value;
        explicit Guard(bool& target) : value(target) { value = true; }
        ~Guard() { value = false; }
    } guard(mPopulatingBookmarks);

    auto comboItems = BookmarkManagerBox().Items();
    mBookmarkEditorItem = nullptr;
    comboItems.Clear();
    for (auto const& item : mBookmarks.items()) {
        ComboBoxItem row;
        row.Content(box_value(hstring(item.name)));
        ToolTipService::SetToolTip(row, box_value(hstring(item.path)));
        comboItems.Append(row);
    }

    if (mBookmarks.items().empty()) {
        BookmarkManagerBox().SelectedIndex(-1);
        BookmarkNameEdit().Text(L"");
        BookmarkSelectedPathText().Text(L"선택한 북마크가 없습니다.");
        return;
    }

    if (selected < 0 ||
        static_cast<std::size_t>(selected) >= mBookmarks.items().size())
        selected = 0;
    BookmarkManagerBox().SelectedIndex(selected);
    mBookmarkEditorItem = BookmarkManagerBox().SelectedItem();
    auto const& item = mBookmarks.items()[static_cast<std::size_t>(selected)];
    BookmarkNameEdit().Text(hstring(item.name));
    BookmarkSelectedPathText().Text(hstring(item.path));
}

void MainWindow::OnAddBookmark(
    IInspectable const&, RoutedEventArgs const&)
{
    if (!EnsureBookmarkStoreWritable()) return;
    auto const& model = ActiveWindowTab().model;
    auto const& pane = model.panes[
        static_cast<std::size_t>(model.activePane)];
    if (pane.active >= pane.filesystemPaths.size() ||
        pane.filesystemPaths[pane.active].empty()) {
        StatusText().Text(
            L"파일 시스템 폴더에서만 북마크를 추가할 수 있습니다.");
        return;
    }

    const auto path = pane.filesystemPaths[pane.active];
    auto backup = mBookmarks;
    const auto result = mBookmarks.add(defaultBookmarkName(path), path);
    using Result = fxfile::bookmarks::MutationResult;
    if (result == Result::Duplicate) {
        StatusText().Text(L"이미 등록된 북마크입니다.");
        return;
    }
    if (result == Result::Full) {
        StatusText().Text(L"북마크는 최대 100개까지 저장할 수 있습니다.");
        return;
    }
    if (result != Result::Applied) {
        StatusText().Text(L"현재 위치를 북마크로 저장할 수 없습니다.");
        return;
    }
    if (!mBookmarks.save()) {
        const bool conflict = mBookmarks.lastSaveConflicted();
        mBookmarks = std::move(backup);
        if (conflict) {
            mBookmarkStoreLoaded = false;
            StatusText().Text(L"다른 창에서 북마크가 변경되었습니다. 다시 불러온 뒤 대상을 확인하세요.");
            return;
        }
        StatusText().Text(L"북마크 파일을 안전하게 저장하지 못했습니다.");
        return;
    }

    RefreshBookmarks();
    RefreshBookmarkManager(
        static_cast<int>(mBookmarks.items().size() - 1));
    StatusText().Text(L"현재 폴더를 북마크에 추가했습니다.");
}

void MainWindow::OnToggleBookmarks(
    IInspectable const&, RoutedEventArgs const&)
{
    const auto next = BookmarkPanel().Visibility() == Visibility::Collapsed
        ? Visibility::Visible : Visibility::Collapsed;
    WorkspacePanel().Visibility(Visibility::Collapsed);
    CloseSearchPanel();
    FilterRulePanel().Visibility(Visibility::Collapsed);
    RecentActivityPanel().Visibility(Visibility::Collapsed);
    HomeOverviewPanel().Visibility(Visibility::Collapsed);
    BookmarkPanel().Visibility(next);
    if (next == Visibility::Visible) {
        RefreshBookmarkManager(BookmarkManagerBox().SelectedIndex());
        StatusText().Text(
            L"북마크 순서와 이름을 바꾸거나 기존 북마크 파일을 가져올 수 있습니다.");
    }
}

void MainWindow::OnBookmarkSelectionChanged(
    IInspectable const&, SelectionChangedEventArgs const& args)
{
    if (mClosing || mPopulatingBookmarks) return;
    const auto box = BookmarkManagerBox();
    const int selected = box.SelectedIndex();
    const auto rows = box.Items();
    if (selected < 0 ||
        static_cast<std::size_t>(selected) >= mBookmarks.items().size() ||
        static_cast<std::uint32_t>(selected) >= rows.Size()) return;

    const auto current = box.SelectedItem();
    const auto added = args.AddedItems();
    if (!current || current != rows.GetAt(static_cast<std::uint32_t>(selected)) ||
        added.Size() != 1 || added.GetAt(0) != current ||
        current == mBookmarkEditorItem) return;

    mBookmarkEditorItem = current;
    auto const& item = mBookmarks.items()[static_cast<std::size_t>(selected)];
    BookmarkNameEdit().Text(hstring(item.name));
    BookmarkSelectedPathText().Text(hstring(item.path));
}

bool MainWindow::BookmarkEditorMatchesSelection(int selected)
{
    if (mClosing || mPopulatingBookmarks || selected < 0 ||
        static_cast<std::size_t>(selected) >= mBookmarks.items().size()) return false;

    const auto box = BookmarkManagerBox();
    const auto rows = box.Items();
    const auto current = box.SelectedItem();
    const auto index = static_cast<std::uint32_t>(selected);
    return index < rows.Size() && current && current == rows.GetAt(index) &&
        current == mBookmarkEditorItem;
}

void MainWindow::OnRenameBookmark(
    IInspectable const&, RoutedEventArgs const&)
{
    if (mClosing || mPopulatingBookmarks ||
        BookmarkPanel().Visibility() != Visibility::Visible) return;
    if (!EnsureBookmarkStoreWritable()) return;
    const int selected = BookmarkManagerBox().SelectedIndex();
    if (!BookmarkEditorMatchesSelection(selected)) {
        StatusText().Text(L"이름을 바꿀 북마크를 확인하고 다시 시도하세요.");
        return;
    }
    auto backup = mBookmarks;
    const auto result = mBookmarks.rename(
        static_cast<std::size_t>(selected),
        std::wstring(BookmarkNameEdit().Text().c_str()));
    using Result = fxfile::bookmarks::MutationResult;
    if (result != Result::Applied) {
        StatusText().Text(L"북마크 이름은 1~256자의 한 줄 텍스트여야 합니다.");
        return;
    }
    if (!mBookmarks.save()) {
        const bool conflict = mBookmarks.lastSaveConflicted();
        mBookmarks = std::move(backup);
        if (conflict) {
            mBookmarkStoreLoaded = false;
            StatusText().Text(L"다른 창에서 북마크가 변경되었습니다. 다시 불러온 뒤 대상을 확인하세요.");
            return;
        }
        StatusText().Text(L"북마크 이름 변경을 저장하지 못했습니다.");
        return;
    }
    RefreshBookmarks();
    RefreshBookmarkManager(selected);
    StatusText().Text(L"북마크 이름을 변경했습니다.");
}

void MainWindow::OnDeleteBookmark(
    IInspectable const&, RoutedEventArgs const&)
{
    if (mClosing || mPopulatingBookmarks ||
        BookmarkPanel().Visibility() != Visibility::Visible) return;
    if (!EnsureBookmarkStoreWritable()) return;
    const int selected = BookmarkManagerBox().SelectedIndex();
    if (!BookmarkEditorMatchesSelection(selected)) {
        StatusText().Text(L"삭제할 북마크를 확인하고 다시 시도하세요.");
        return;
    }
    auto backup = mBookmarks;
    if (!mBookmarks.erase(static_cast<std::size_t>(selected))) {
        StatusText().Text(L"선택한 북마크를 찾지 못했습니다.");
        return;
    }
    if (!mBookmarks.save()) {
        const bool conflict = mBookmarks.lastSaveConflicted();
        mBookmarks = std::move(backup);
        if (conflict) {
            mBookmarkStoreLoaded = false;
            StatusText().Text(L"다른 창에서 북마크가 변경되었습니다. 다시 불러온 뒤 대상을 확인하세요.");
            return;
        }
        StatusText().Text(L"북마크 삭제를 저장하지 못했습니다.");
        return;
    }
    RefreshBookmarks();
    RefreshBookmarkManager(selected);
    StatusText().Text(L"북마크를 삭제했습니다.");
}

void MainWindow::OnMoveBookmarkUp(
    IInspectable const&, RoutedEventArgs const&)
{
    MoveSelectedBookmark(-1);
}

void MainWindow::OnMoveBookmarkDown(
    IInspectable const&, RoutedEventArgs const&)
{
    MoveSelectedBookmark(1);
}

void MainWindow::MoveSelectedBookmark(int offset)
{
    if (mClosing || mPopulatingBookmarks ||
        BookmarkPanel().Visibility() != Visibility::Visible) return;
    if (!EnsureBookmarkStoreWritable()) return;
    const int selected = BookmarkManagerBox().SelectedIndex();
    if (!BookmarkEditorMatchesSelection(selected)) {
        StatusText().Text(L"순서를 바꿀 북마크를 확인하고 다시 시도하세요.");
        return;
    }
    auto backup = mBookmarks;
    const auto draft = BookmarkNameEdit().Text();
    if (!mBookmarks.moveAdjacent(static_cast<std::size_t>(selected), offset)) {
        StatusText().Text(L"선택한 북마크를 이 방향으로 더 이동할 수 없습니다.");
        return;
    }
    if (!mBookmarks.save()) {
        const bool conflict = mBookmarks.lastSaveConflicted();
        mBookmarks = std::move(backup);
        if (conflict) {
            mBookmarkStoreLoaded = false;
            StatusText().Text(L"다른 창에서 북마크가 변경되었습니다. 다시 불러온 뒤 대상을 확인하세요.");
            return;
        }
        StatusText().Text(L"북마크 순서 변경을 저장하지 못했습니다.");
        return;
    }
    RefreshBookmarks();
    RefreshBookmarkManager(selected + offset);
    // The moved record, not the row index, owns this unsaved draft.
    BookmarkNameEdit().Text(draft);
    StatusText().Text(L"북마크 순서를 변경했습니다.");
}

void MainWindow::OnImportBookmarks(
    IInspectable const&, RoutedEventArgs const&)
{
    if (mClosing || mPopulatingBookmarks ||
        BookmarkPanel().Visibility() != Visibility::Visible) return;
    if (!EnsureBookmarkStoreWritable()) return;
    const auto source = std::wstring(BookmarkImportPathBox().Text().c_str());
    if (source.empty()) {
        StatusText().Text(L"가져올 기존 북마크 파일의 전체 경로를 입력하세요.");
        return;
    }

    const int selected = BookmarkManagerBox().SelectedIndex();
    const bool preserveSelection = BookmarkEditorMatchesSelection(selected);
    auto backup = mBookmarks;
    const auto imported = mBookmarks.importLegacy(source);
    if (!imported.loaded) {
        StatusText().Text(
            L"기존 북마크 파일을 읽지 못했거나 bookmark 섹션이 없습니다.");
        return;
    }
    if (imported.added && !mBookmarks.save()) {
        const bool conflict = mBookmarks.lastSaveConflicted();
        mBookmarks = std::move(backup);
        if (conflict) {
            mBookmarkStoreLoaded = false;
            StatusText().Text(L"다른 창에서 북마크가 변경되었습니다. 다시 불러온 뒤 대상을 확인하세요.");
            return;
        }
        StatusText().Text(L"가져온 북마크를 안전하게 저장하지 못했습니다.");
        return;
    }

    // Legacy import appends only; the existing selection keeps its index.
    // A no-op import need not rebuild rows or discard the current draft.
    if (imported.added) {
        RefreshBookmarks();
        RefreshBookmarkManager(preserveSelection ? selected : -1);
    }
    StatusText().Text(hstring(
        L"기존 북마크 " + std::to_wstring(imported.added) +
        L"개를 가져왔고 " + std::to_wstring(imported.skipped) +
        L"개를 건너뛰었습니다."));
}

} // namespace winrt::FlyExplorer::implementation
