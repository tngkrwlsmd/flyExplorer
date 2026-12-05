#include "pch.h"
#include "MainWindow.xaml.h"

using namespace winrt;
using namespace Microsoft::UI::Xaml;
using namespace Microsoft::UI::Xaml::Controls;

namespace winrt::FlyExplorer::implementation {

void MainWindow::InitializeFilterRules()
{
    mFilterRuleStoreLoaded=mFilterRules.load();
    RefreshFilterRuleManager(-1);
    if(!mFilterRuleStoreLoaded)
        StatusText().Text(
            L"필터 프리셋 파일을 읽지 못했습니다. 기존 파일은 변경하지 않았습니다.");
}

bool MainWindow::EnsureFilterRuleStoreWritable()
{
    if(mFilterRuleStoreLoaded)return true;
    // A repaired profile may now pass save() validation, but this editor
    // never saw its contents. Reload first and discard the old command.
    mFilterRuleStoreLoaded=mFilterRules.load();
    if(!mFilterRuleStoreLoaded){
        StatusText().Text(L"기존 필터 프리셋을 읽지 못해 변경하지 않았습니다.");
        return false;
    }
    // Keep the draft, but do not let the previous editor acquire a new
    // target by index after an external change or recovery.
    mFilterRuleEditorNeedsSelection=true;
    RefreshFilterRuleManager(-1);
    FillFiles(0);FillFiles(1);
    StatusText().Text(L"필터 프리셋을 다시 불러왔습니다. 대상을 다시 선택하거나 새 프리셋을 시작하세요.");
    return false;
}

void MainWindow::RefreshFilterRuleManager(int selected)
{
    struct Guard final{
        bool& flag;
        explicit Guard(bool& value):flag(value){flag=true;}
        ~Guard(){flag=false;}
    } guard(mPopulatingFilterRules);

    mFilterRuleEditorItem=nullptr;
    auto rows=FilterRuleManagerBox().Items();
    rows.Clear();
    for(auto const& rule:mFilterRules.items()){
        ComboBoxItem item;
        item.Content(box_value(hstring(rule.name)));
        ToolTipService::SetToolTip(item,box_value(hstring(rule.masks)));
        rows.Append(item);
    }

    if(mFilterRuleEditorNeedsSelection){
        FilterRuleManagerBox().SelectedIndex(-1);
        return;
    }
    if(mFilterRules.items().empty()){
        FilterRuleManagerBox().SelectedIndex(-1);
        FilterRuleNameEdit().Text(L"");
        FilterRuleColorBox().SelectedIndex(0);
        FilterRuleIconBox().SelectedIndex(0);
        const int side=ActiveWindowTab().model.activePane;
        FilterRuleMasksEdit().Text(hstring(
            ActiveWindowTab().fileLists[side].filenameFilter));
        return;
    }

    if(selected<0||
       static_cast<std::size_t>(selected)>=mFilterRules.items().size())
        selected=0;
    FilterRuleManagerBox().SelectedIndex(selected);
    mFilterRuleEditorItem=rows.GetAt(static_cast<std::uint32_t>(selected));
    auto const& rule=mFilterRules.items()[static_cast<std::size_t>(selected)];
    FilterRuleNameEdit().Text(hstring(rule.name));
    FilterRuleMasksEdit().Text(hstring(rule.masks));
    FilterRuleColorBox().SelectedIndex(rule.color);
    FilterRuleIconBox().SelectedIndex(rule.icon);
}

MainWindow::FilterRuleApplyOwner MainWindow::CaptureFilterRuleApplyOwner()
{
    auto const& window=ActiveWindowTab();
    const int side=window.model.activePane;
    if(side<0||side>1)return {};
    auto const& pane=window.model.panes[side];
    const auto tab=pane.active;
    if(tab>=pane.tabs.size()||tab>=pane.routeIds.size()||
       tab>=pane.pending.size()||pane.pending[tab]||!pane.routeIds[tab])
        return {};
    auto const& snapshot=pane.tabs[tab].snapshot();
    if(!snapshot.folder.valid())return {};
    return {window.identity,pane.routeIds[tab],side,snapshot.parsingName};
}

void MainWindow::OnToggleFilterRules(
    IInspectable const&,RoutedEventArgs const&)
{
    if(mClosing)return;
    const auto next=FilterRulePanel().Visibility()==Visibility::Collapsed?
                    Visibility::Visible:Visibility::Collapsed;
    BookmarkPanel().Visibility(Visibility::Collapsed);
    WorkspacePanel().Visibility(Visibility::Collapsed);
    CloseSearchPanel();
    RecentActivityPanel().Visibility(Visibility::Collapsed);
    HomeOverviewPanel().Visibility(Visibility::Collapsed);
    mFilterRuleApplyOwner=next==Visibility::Visible?
        CaptureFilterRuleApplyOwner():FilterRuleApplyOwner{};
    FilterRulePanel().Visibility(next);
    if(next==Visibility::Visible){
        RefreshFilterRuleManager(FilterRuleManagerBox().SelectedIndex());
        EnsureExpandedPanelFits();
        StatusText().Text(
            L"이름 일부 또는 *.cpp;*.h 같은 마스크 규칙을 저장하고 활성 창에 적용할 수 있습니다.");
    }
}

bool MainWindow::FilterRuleEditorMatchesSelection(int selected)
{
    if(mClosing||mPopulatingFilterRules||mFilterRuleEditorNeedsSelection)return false;
    const auto box=FilterRuleManagerBox();
    const auto current=box.SelectedItem();
    if(selected==-1)return !current&&!mFilterRuleEditorItem;
    const auto rows=box.Items();
    return selected>=0&&static_cast<std::size_t>(selected)<mFilterRules.items().size()&&
           static_cast<std::uint32_t>(selected)<rows.Size()&&current&&
           current==rows.GetAt(static_cast<std::uint32_t>(selected))&&
           current==mFilterRuleEditorItem;
}

void MainWindow::OnFilterRuleSelectionChanged(
    IInspectable const&,SelectionChangedEventArgs const& args)
{
    if(mClosing||mPopulatingFilterRules)return;
    const auto box=FilterRuleManagerBox();
    const int selected=box.SelectedIndex();
    const auto rows=box.Items();
    if(selected<0||static_cast<std::size_t>(selected)>=mFilterRules.items().size()||
       static_cast<std::uint32_t>(selected)>=rows.Size())return;
    const auto current=box.SelectedItem();
    const auto added=args.AddedItems();
    if(!current||current!=rows.GetAt(static_cast<std::uint32_t>(selected))||
       added.Size()!=1||added.GetAt(0)!=current||current==mFilterRuleEditorItem)return;
    mFilterRuleEditorNeedsSelection=false;
    mFilterRuleEditorItem=current;
    auto const& rule=mFilterRules.items()[static_cast<std::size_t>(selected)];
    FilterRuleNameEdit().Text(hstring(rule.name));
    FilterRuleMasksEdit().Text(hstring(rule.masks));
    FilterRuleColorBox().SelectedIndex(rule.color);
    FilterRuleIconBox().SelectedIndex(rule.icon);
}

void MainWindow::OnNewFilterRule(
    IInspectable const&,RoutedEventArgs const&)
{
    if(mClosing||mPopulatingFilterRules)return;
    mPopulatingFilterRules=true;
    mFilterRuleEditorNeedsSelection=false;
    mFilterRuleEditorItem=nullptr;
    FilterRuleManagerBox().SelectedIndex(-1);
    mPopulatingFilterRules=false;
    FilterRuleNameEdit().Text(L"");
    FilterRuleColorBox().SelectedIndex(0);
    FilterRuleIconBox().SelectedIndex(0);
    const int side=ActiveWindowTab().model.activePane;
    FilterRuleMasksEdit().Text(hstring(
        ActiveWindowTab().fileLists[side].filenameFilter));
    FilterRuleNameEdit().Focus(FocusState::Programmatic);
}

void MainWindow::OnSaveFilterRule(
    IInspectable const&,RoutedEventArgs const&)
{
    if(mClosing||mPopulatingFilterRules||
       FilterRulePanel().Visibility()!=Visibility::Visible)return;
    if(!EnsureFilterRuleStoreWritable())return;
    const int selected=FilterRuleManagerBox().SelectedIndex();
    if(!FilterRuleEditorMatchesSelection(selected)){
        StatusText().Text(L"편집할 필터 프리셋을 다시 선택하세요.");
        return;
    }
    const auto name=std::wstring(FilterRuleNameEdit().Text().c_str());
    const auto masks=std::wstring(FilterRuleMasksEdit().Text().c_str());
    const int color=FilterRuleColorBox().SelectedIndex();
    const int icon=FilterRuleIconBox().SelectedIndex();
    auto backup=mFilterRules;
    const auto result=selected>=0?
        mFilterRules.update(static_cast<std::size_t>(selected),name,masks,color,icon):
        mFilterRules.add(name,masks,color,icon);
    using Result=fxfile::filterrules::MutationResult;
    if(result==Result::Duplicate){
        StatusText().Text(L"같은 이름의 필터 프리셋이 이미 있습니다.");
        return;
    }
    if(result==Result::Full){
        StatusText().Text(L"필터 프리셋은 최대 20개까지 저장할 수 있습니다.");
        return;
    }
    if(result!=Result::Applied){
        StatusText().Text(
            L"이름은 1~56자, 규칙은 1~260자의 한 줄 텍스트여야 합니다.");
        return;
    }
    if(!mFilterRules.save()){
        const bool conflict=mFilterRules.lastSaveConflicted();
        mFilterRules=std::move(backup);
        if(conflict)mFilterRuleStoreLoaded=false;
        StatusText().Text(conflict?
            L"다른 창에서 필터 프리셋을 변경했습니다. 다시 불러온 뒤 대상을 확인하세요.":
            L"필터 프리셋을 안전하게 저장하지 못했습니다.");
        return;
    }
    const int next=selected>=0?selected:
        static_cast<int>(mFilterRules.items().size()-1);
    RefreshFilterRuleManager(next);
    FillFiles(0);FillFiles(1);
    StatusText().Text(L"필터 프리셋을 저장했습니다.");
}

void MainWindow::OnApplyFilterRule(
    IInspectable const&,RoutedEventArgs const&)
{
    if(mClosing||mPopulatingFilterRules||
       FilterRulePanel().Visibility()!=Visibility::Visible)return;
    const auto owner=CaptureFilterRuleApplyOwner();
    if(!owner.route||owner!=mFilterRuleApplyOwner){
        StatusText().Text(L"현재 폴더에 적용하려면 필터 프리셋 패널을 다시 여세요.");
        return;
    }
    if(!FilterRuleEditorMatchesSelection(FilterRuleManagerBox().SelectedIndex())){
        StatusText().Text(L"적용할 필터 프리셋을 다시 선택하세요.");
        return;
    }
    const auto masks=fxfile::filterrules::Store::normalizeExpression(
        std::wstring(FilterRuleMasksEdit().Text().c_str()));
    if(masks.empty()){
        StatusText().Text(
            L"필터 규칙을 확인하세요. 세미콜론 사이에는 비어 있지 않은 이름/마스크가 필요합니다.");
        return;
    }
    const int side=owner.side;
    auto box=side==0?LeftNameFilterBox():RightNameFilterBox();
    if(box.Opacity()<0.5)ToggleNameFilter(side);
    box.Text(hstring(masks));
    box.Focus(FocusState::Programmatic);
    box.SelectAll();
    StatusText().Text(
        side==0?L"왼쪽 창에 필터 프리셋을 적용했습니다.":
                L"오른쪽 창에 필터 프리셋을 적용했습니다.");
}

void MainWindow::OnDeleteFilterRule(
    IInspectable const&,RoutedEventArgs const&)
{
    if(mClosing||mPopulatingFilterRules||
       FilterRulePanel().Visibility()!=Visibility::Visible)return;
    if(!EnsureFilterRuleStoreWritable())return;
    const int selected=FilterRuleManagerBox().SelectedIndex();
    if(selected<0){
        StatusText().Text(L"삭제할 필터 프리셋을 선택하세요.");
        return;
    }
    if(!FilterRuleEditorMatchesSelection(selected)){
        StatusText().Text(L"삭제할 필터 프리셋을 다시 선택하세요.");
        return;
    }
    auto backup=mFilterRules;
    if(!mFilterRules.erase(static_cast<std::size_t>(selected))){
        StatusText().Text(L"선택한 필터 프리셋을 찾지 못했습니다.");
        return;
    }
    if(!mFilterRules.save()){
        const bool conflict=mFilterRules.lastSaveConflicted();
        mFilterRules=std::move(backup);
        if(conflict)mFilterRuleStoreLoaded=false;
        StatusText().Text(conflict?
            L"다른 창에서 필터 프리셋을 변경했습니다. 다시 불러온 뒤 대상을 확인하세요.":
            L"필터 프리셋 삭제를 저장하지 못했습니다.");
        return;
    }
    RefreshFilterRuleManager(selected);
    FillFiles(0);FillFiles(1);
    StatusText().Text(L"필터 프리셋을 삭제했습니다.");
}

} // namespace winrt::FlyExplorer::implementation
