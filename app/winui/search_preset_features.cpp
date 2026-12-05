#include "pch.h"
#include "MainWindow.xaml.h"

using namespace winrt;
using namespace Microsoft::UI::Xaml;
using namespace Microsoft::UI::Xaml::Controls;

namespace winrt::FlyExplorer::implementation {
namespace {

fxfile::preview::SearchQuery queryFromPreset(
    fxfile::searchpresets::Preset const& p)
{
    fxfile::preview::SearchQuery q{};
    q.term=p.term;
    q.contentTerm=p.contentTerm;
    q.contentEncoding=p.contentEncoding==1?
        fxfile::preview::SearchContentEncoding::Korean949:
        p.contentEncoding==2?
          fxfile::preview::SearchContentEncoding::Windows1252:
          fxfile::preview::SearchContentEncoding::AutoUtf;
    q.extension=p.extension;
    q.minSizeKb=p.minSizeKb;
    q.maxSizeKb=p.maxSizeKb;
    q.modifiedAfter=p.modifiedAfter;
    q.modifiedBefore=p.modifiedBefore;
    q.regex=p.regex;
    q.contentRegex=p.contentRegex;
    q.caseSensitive=p.caseSensitive;
    q.kind=p.kind==1?fxfile::preview::SearchEntryKind::Folders:
           p.kind==2?fxfile::preview::SearchEntryKind::FilesAndFolders:
                     fxfile::preview::SearchEntryKind::Files;
    return q;
}

} // namespace

void MainWindow::InitializeSearchPresets()
{
    mSearchPresetStoreLoaded=mSearchPresets.load();
    RefreshSearchPresetManager(-1);
    if(!mSearchPresetStoreLoaded)
        StatusText().Text(
            L"저장된 검색 조건 파일이 손상되어 기존 조건을 불러오지 않았습니다.");
}

bool MainWindow::EnsureSearchPresetStoreWritable()
{
    if(mClosing||mPopulatingSearchPresets)return false;
    if(mSearchPresetStoreLoaded)return true;

    // A repaired file can pass save() validation even though the UI never
    // loaded its contents. Reload it before permitting another edit.
    mSearchPresetStoreLoaded=mSearchPresets.load();
    if(!mSearchPresetStoreLoaded){
        StatusText().Text(L"기존 검색 조건을 읽을 수 없어 변경하지 않았습니다.");
        return false;
    }

    RefreshSearchPresetManager(-1, true);
    StatusText().Text(L"기존 검색 조건을 다시 불러왔습니다. 대상을 확인하고 다시 시도하세요.");
    return false;
}

fxfile::searchpresets::Preset MainWindow::SearchPresetFromUi()
{
    fxfile::searchpresets::Preset p{};
    p.name=std::wstring(SearchPresetNameBox().Text().c_str());
    p.term=std::wstring(SearchTermBox().Text().c_str());
    p.contentTerm=std::wstring(SearchContentBox().Text().c_str());
    p.contentEncoding=SearchContentEncodingBox().SelectedIndex();
    if(p.contentEncoding<0||p.contentEncoding>2)p.contentEncoding=0;
    p.extension=std::wstring(SearchExtensionBox().Text().c_str());
    p.minSizeKb=std::wstring(SearchMinSizeBox().Text().c_str());
    p.maxSizeKb=std::wstring(SearchMaxSizeBox().Text().c_str());
    p.modifiedAfter=std::wstring(SearchModifiedAfterBox().Text().c_str());
    p.modifiedBefore=std::wstring(SearchModifiedBeforeBox().Text().c_str());
    p.regex=SearchRegexBox().IsChecked().GetBoolean();
    p.contentRegex=SearchContentRegexBox().IsChecked().GetBoolean();
    p.caseSensitive=SearchCaseBox().IsChecked().GetBoolean();
    p.kind=SearchTargetBox().SelectedIndex();
    if(p.kind<0||p.kind>2)p.kind=0;
    return p;
}

void MainWindow::ApplySearchPresetToUi(
    fxfile::searchpresets::Preset const& p)
{
    SearchTermBox().Text(hstring(p.term));
    SearchContentBox().Text(hstring(p.contentTerm));
    SearchContentEncodingBox().SelectedIndex((std::clamp)(p.contentEncoding,0,2));
    SearchExtensionBox().Text(hstring(p.extension));
    SearchMinSizeBox().Text(hstring(p.minSizeKb));
    SearchMaxSizeBox().Text(hstring(p.maxSizeKb));
    SearchModifiedAfterBox().Text(hstring(p.modifiedAfter));
    SearchModifiedBeforeBox().Text(hstring(p.modifiedBefore));
    SearchRegexBox().IsChecked(p.regex);
    SearchContentRegexBox().IsChecked(p.contentRegex);
    SearchCaseBox().IsChecked(p.caseSensitive);
    SearchTargetBox().SelectedIndex((std::clamp)(p.kind,0,2));
}

void MainWindow::RefreshSearchPresetManager(int selected, bool preserveNameDraft)
{
    struct Guard final{
        bool& value;
        explicit Guard(bool& target):value(target){value=true;}
        ~Guard(){value=false;}
    } guard(mPopulatingSearchPresets);

    mSearchPresetAppliedRow=nullptr;
    auto rows=SearchPresetBox().Items();
    rows.Clear();
    for(auto const& p:mSearchPresets.items()){
        ComboBoxItem item;
        item.Content(box_value(hstring(p.name)));
        rows.Append(item);
    }
    // Population alone does not load the selected row's search conditions.
    // Never pair the previous query draft with a newly selected row name.
    if(selected<0||
       static_cast<std::size_t>(selected)>=mSearchPresets.items().size()){
        SearchPresetBox().SelectedIndex(-1);
        if(!preserveNameDraft)SearchPresetNameBox().Text(L"");
        return;
    }
    SearchPresetBox().SelectedIndex(selected);
    mSearchPresetAppliedRow=SearchPresetBox().SelectedItem();
    auto const& p=mSearchPresets.items()[static_cast<std::size_t>(selected)];
    SearchPresetNameBox().Text(hstring(p.name));
}

void MainWindow::OnSearchPresetSelectionChanged(
    IInspectable const& sender,SelectionChangedEventArgs const& args)
{
    if(mClosing||mPopulatingSearchPresets)return;
    auto const box=SearchPresetBox();
    if(sender.try_as<ComboBox>()!=box)return;
    const int selected=box.SelectedIndex();
    if(selected<0||
       static_cast<std::size_t>(selected)>=mSearchPresets.items().size())
        return;
    auto const live=box.SelectedItem();
    auto const added=args.AddedItems();
    // A delayed event must not read a different preset from the current index.
    if(!live||added.Size()!=1||added.GetAt(0)!=live)return;
    // Population and prior delivery can both leave a queued event for this row.
    if(live==mSearchPresetAppliedRow)return;
    mSearchPresetAppliedRow=live;
    auto const& p=mSearchPresets.items()[static_cast<std::size_t>(selected)];
    SearchPresetNameBox().Text(hstring(p.name));
    ApplySearchPresetToUi(p);
    StatusText().Text(L"저장된 검색 조건을 입력란에 불러왔습니다.");
}

void MainWindow::OnNewSearchPreset(
    IInspectable const&,RoutedEventArgs const&)
{
    mPopulatingSearchPresets=true;
    mSearchPresetAppliedRow=nullptr;
    SearchPresetBox().SelectedIndex(-1);
    mPopulatingSearchPresets=false;
    SearchPresetNameBox().Text(L"");
    SearchPresetNameBox().Focus(FocusState::Programmatic);
}

void MainWindow::OnSaveSearchPreset(
    IInspectable const&,RoutedEventArgs const&)
{
    if(!EnsureSearchPresetStoreWritable())return;
    auto const box=SearchPresetBox();
    const int selected=box.SelectedIndex();
    const auto live=box.SelectedItem();
    // If selection has changed but its editor event has not been applied,
    // do not update a different saved preset with this draft.
    if(selected>=0?(!live||live!=mSearchPresetAppliedRow):
                   (bool(live)||bool(mSearchPresetAppliedRow))){
        StatusText().Text(L"선택한 검색 조건이 변경되었습니다. 저장할 조건을 다시 선택해 주세요.");
        return;
    }
    auto value=SearchPresetFromUi();
    const auto validation=fxfile::preview::validateSearchQuery(
        queryFromPreset(value));
    if(validation!=fxfile::preview::SearchQueryValidation::Valid){
        StatusText().Text(
            L"검색 조건을 먼저 확인하세요. 잘못된 크기/날짜/내용/정규식 조건은 저장하지 않습니다.");
        return;
    }

    auto backup=mSearchPresets;
    const auto result=selected>=0?
        mSearchPresets.update(static_cast<std::size_t>(selected),value):
        mSearchPresets.add(value);
    using Result=fxfile::searchpresets::MutationResult;
    if(result==Result::Duplicate){
        StatusText().Text(L"같은 이름의 검색 조건 세트가 이미 있습니다.");
        return;
    }
    if(result==Result::Full){
        StatusText().Text(L"검색 조건 세트는 최대 20개까지 저장할 수 있습니다.");
        return;
    }
    if(result!=Result::Applied){
        StatusText().Text(L"검색 조건 세트 이름과 입력 길이를 확인하세요.");
        return;
    }
    if(!mSearchPresets.save()){
        const bool conflict=mSearchPresets.lastSaveConflicted();
        mSearchPresets=std::move(backup);
        if(conflict){
            mSearchPresetStoreLoaded=false;
            StatusText().Text(L"다른 창에서 저장된 검색 조건이 변경되었습니다. 다시 불러온 뒤 대상을 확인하세요.");
            return;
        }
        StatusText().Text(L"검색 조건 세트를 안전하게 저장하지 못했습니다.");
        return;
    }
    const int next=selected>=0?selected:
        static_cast<int>(mSearchPresets.items().size()-1);
    RefreshSearchPresetManager(next);
    StatusText().Text(L"검색 조건 세트를 저장했습니다.");
}

void MainWindow::OnApplySearchPreset(
    IInspectable const&,RoutedEventArgs const&)
{
    const int selected=SearchPresetBox().SelectedIndex();
    if(selected<0||
       static_cast<std::size_t>(selected)>=mSearchPresets.items().size()){
        StatusText().Text(L"적용할 검색 조건 세트를 선택하세요.");
        return;
    }
    ApplySearchPresetToUi(
        mSearchPresets.items()[static_cast<std::size_t>(selected)]);
    StatusText().Text(L"검색 조건 세트를 적용했습니다. 검색 위치는 변경하지 않았습니다.");
}

void MainWindow::OnDeleteSearchPreset(
    IInspectable const&,RoutedEventArgs const&)
{
    if(!EnsureSearchPresetStoreWritable())return;
    const int selected=SearchPresetBox().SelectedIndex();
    if(selected<0){
        StatusText().Text(L"삭제할 검색 조건 세트를 선택하세요.");
        return;
    }
    auto backup=mSearchPresets;
    if(!mSearchPresets.erase(static_cast<std::size_t>(selected))){
        StatusText().Text(L"선택한 검색 조건 세트를 찾지 못했습니다.");
        return;
    }
    if(!mSearchPresets.save()){
        const bool conflict=mSearchPresets.lastSaveConflicted();
        mSearchPresets=std::move(backup);
        if(conflict){
            mSearchPresetStoreLoaded=false;
            StatusText().Text(L"다른 창에서 저장된 검색 조건이 변경되었습니다. 다시 불러온 뒤 대상을 확인하세요.");
            return;
        }
        StatusText().Text(L"검색 조건 세트 삭제를 저장하지 못했습니다.");
        return;
    }
    RefreshSearchPresetManager(-1);
    StatusText().Text(L"검색 조건 세트를 삭제했습니다.");
}

} // namespace winrt::FlyExplorer::implementation
