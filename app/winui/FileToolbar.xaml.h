#pragma once
#include "FileToolbar.g.h"
#include <functional>
#include <cstdint>
#include <optional>
#include <string>
namespace winrt::FlyExplorer::implementation {
struct FileToolbar : FileToolbarT<FileToolbar> {
 FileToolbar();
 void SetAction(std::function<void(int)> action);
 void SetFileInfoPaneContext(std::function<std::optional<std::uint64_t>()> context);
 struct ViewMenuContext {
  std::uint64_t window,route;
  int side;
  std::wstring folder;
  bool operator==(ViewMenuContext const&)const=default;
 };
 void SetViewMenuContext(std::function<std::optional<ViewMenuContext>()> context);
 void SetSort(std::function<void(int)> change);
 void SetSortIndex(int selection);
 void SetView(std::function<void(int)> change);
 void SetViewIndex(int selection);
 void SetFileInfoPaneState(bool visible);
 void SetFolderViewAction(std::function<void(bool)> action);
 void SetListDisplay(std::function<void(int)> change);
 void SetGroup(std::function<void(int)> change);
 void SetGroupState(int mode);
 void SetListDisplayState(bool checkboxes,bool compactRows,bool showExtensions,bool showHidden);
 void BeginNameEdit(int action,winrt::hstring const& initial,bool isFolder);
 void EndNameEdit();
 void OnMoreFlyoutClosed(IInspectable const&,IInspectable const&);
 void OnCreateFolder(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnNewFolderMenu(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnNewTextFileMenu(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnNewCsvFileMenu(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnNewMarkdownFileMenu(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnClearFileSelection(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnInvertFileSelection(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnRenameSelected(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnWindowsCut(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnWindowsCopy(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnWindowsPaste(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnCopy(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnMove(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnRecycle(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnCancel(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnNameKeyDown(IInspectable const&,Microsoft::UI::Xaml::Input::KeyRoutedEventArgs const&);
 void OnToggleLeftFilter(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnToggleRightFilter(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnThemeSystem(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnThemeLight(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnThemeDark(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnSortNameAscending(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnSortNameDescending(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnSortSizeDescending(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnSortDateDescending(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnSortTypeAscending(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnSortTypeDescending(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnSortSizeAscending(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnSortDateAscending(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewDetails(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewList(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewSmallIcons(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewMediumIcons(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewLargeIcons(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewExtraLargeIcons(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewTiles(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewContent(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewFileInfoPane(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewFileInfoPaneTapped(IInspectable const&,Microsoft::UI::Xaml::Input::TappedRoutedEventArgs const&);
 void OnViewFlyoutOpening(IInspectable const&,IInspectable const&);
 void OnViewFlyoutClosed(IInspectable const&,IInspectable const&);
 void OnRememberFolderView(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnForgetFolderView(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewCheckboxes(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewCompactRows(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewFileExtensions(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewHiddenItems(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewGroupByType(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewGroupByName(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewGroupBySize(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnViewGroupByMonth(IInspectable const&,Microsoft::UI::Xaml::RoutedEventArgs const&);
 void OnSortChanged(IInspectable const&,Microsoft::UI::Xaml::Controls::SelectionChangedEventArgs const&);
private:
 void ChooseSort(int index);
 bool OwnsOpenViewMenu();
 void ChooseView(int index);
 std::function<void(int)> action_;
 std::function<std::optional<std::uint64_t>()> fileInfoPaneContext_;
 std::function<void(int)> sort_;
 std::function<void(int)> view_;
 std::function<void(bool)> folderViewAction_;
 std::function<void(int)> listDisplay_;
 std::function<void(int)> group_;
 bool restoring_=false;
 int pendingNameAction_=-1;
 bool nameFocusAfterMoreClosed_=false;
 bool pendingFileInfoPaneToggle_=false;
 bool fileInfoPaneVisible_=false;
 bool viewFlyoutOpen_=false;
 bool viewFileInfoPaneClaimed_=false;
 std::uint64_t viewFlyoutGeneration_=0;
 std::optional<std::uint64_t> fileInfoPaneOpenIdentity_;
 std::function<std::optional<ViewMenuContext>()> viewMenuContext_;
 std::optional<ViewMenuContext> viewMenuOpenContext_;
};
}
namespace winrt::FlyExplorer::factory_implementation { struct FileToolbar : FileToolbarT<FileToolbar,implementation::FileToolbar>{}; }
