#include <cstddef>
#include <cstdint>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

using hstring=std::wstring;
struct IInspectable {
 int id=0;
 IInspectable(std::nullptr_t=nullptr){}
 explicit IInspectable(int value):id(value){}
 explicit operator bool() const {return id!=0;}
 bool operator==(IInspectable const&) const=default;
};
struct ComboBoxItem : IInspectable {
 ComboBoxItem(){static int serial=0;id=++serial;}
 void Content(hstring const&){}
};
hstring box_value(hstring const& v){return v;}
struct ToolTipService {
 static void SetToolTip(ComboBoxItem const&,hstring const&){}
};
struct Rows {
 std::shared_ptr<std::vector<IInspectable>> rows=std::make_shared<std::vector<IInspectable>>();
 unsigned Size() const{return static_cast<unsigned>(rows->size());}
 IInspectable GetAt(unsigned i) const{return rows->at(i);}
 void Clear(){rows->clear();}
 void Append(IInspectable const& item){rows->push_back(item);}
};
struct SelectionChangedEventArgs {
 Rows added;
 SelectionChangedEventArgs(IInspectable item){added.Append(item);}
 Rows const& AddedItems() const{return added;}
};
struct RoutedEventArgs{};
enum class Visibility{Collapsed,Visible};
enum class FocusState {Programmatic};
struct Control {
 int selected=-1;
 std::shared_ptr<hstring> text=std::make_shared<hstring>();
 Rows rows;
 ::Visibility visibility=::Visibility::Visible;
 int SelectedIndex()const{return selected;}
 void SelectedIndex(int i){selected=i;}
 IInspectable SelectedItem() const{
  return selected>=0&&static_cast<unsigned>(selected)<rows.Size()?rows.GetAt(selected):nullptr;
 }
 Rows Items()const{return rows;}
 void Text(hstring const& s){*text=s;}
 hstring Text()const{return *text;}
 ::Visibility Visibility()const{return visibility;}
 void Visibility(::Visibility v){visibility=v;}
 void Focus(FocusState){}
 double Opacity()const{return 1;}
 void SelectAll(){}
};
namespace fxfile::filterrules {
enum class MutationResult {Applied,Full,Duplicate};
struct Store {
 struct Rule {hstring name,masks;int color=0,icon=0;};
 std::vector<Rule> rules{{L"Alpha",L"*.a"},{L"Beta",L"*.b"}};
 bool load(){return true;}
 bool save(){return true;}
 auto const& items()const{return rules;}
 MutationResult update(std::size_t i,hstring n,hstring m,int c,int x){
  rules.at(i)={n,m,c,x};return MutationResult::Applied;
 }
 MutationResult add(hstring n,hstring m,int c,int x){
  rules.push_back({n,m,c,x});return MutationResult::Applied;
 }
 bool erase(std::size_t i){if(i>=rules.size())return false;rules.erase(rules.begin()+i);return true;}
 static hstring normalizeExpression(hstring const& s){return s;}
};
}
struct MainWindow {
 bool mClosing=false,mPopulatingFilterRules=false;
 IInspectable mFilterRuleEditorItem{nullptr};
 fxfile::filterrules::Store mFilterRules;
 struct {
  struct {int activePane=0;} model;
  struct {hstring filenameFilter=L"*.initial";} fileLists[2];
 } state;
 auto& ActiveWindowTab(){return state;}
 #define CONTROL(name) Control control_##name; Control& name(){return control_##name;}
 CONTROL(FilterRuleManagerBox)
 CONTROL(FilterRuleNameEdit)
 CONTROL(FilterRuleMasksEdit)
 CONTROL(FilterRuleColorBox)
 CONTROL(FilterRuleIconBox)
 CONTROL(FilterRulePanel)
 CONTROL(BookmarkPanel)
 CONTROL(WorkspacePanel)
 CONTROL(RecentActivityPanel)
 CONTROL(HomeOverviewPanel)
 CONTROL(LeftNameFilterBox)
 CONTROL(RightNameFilterBox)
 CONTROL(StatusText)
 #undef CONTROL
 void CloseSearchPanel(){}
 void EnsureExpandedPanelFits(){}
 void FillFiles(int){}
 void ToggleNameFilter(int){}
 bool FilterRuleEditorMatchesSelection(int);
 void InitializeFilterRules();
 void RefreshFilterRuleManager(int);
 #define EVENT(name) void name(IInspectable const&,RoutedEventArgs const&);
 EVENT(OnToggleFilterRules)
 EVENT(OnNewFilterRule)
 EVENT(OnSaveFilterRule)
 EVENT(OnDeleteFilterRule)
 EVENT(OnApplyFilterRule)
 #undef EVENT
 void OnFilterRuleSelectionChanged(IInspectable const&,SelectionChangedEventArgs const&);
};
#include "filter-rule-events.inc"

int main(){
 int failed=0;
 auto check=[&](bool ok,char const* what){std::cout<<(ok?"PASS ":"FAIL ")<<what<<'\n';failed+=!ok;};
 const RoutedEventArgs event{};
 {
  MainWindow w;w.RefreshFilterRuleManager(0);
  const auto removed=w.FilterRuleManagerBox().SelectedItem();
  w.RefreshFilterRuleManager(0);
  w.FilterRuleNameEdit().Text(L"draft");
  w.OnFilterRuleSelectionChanged(nullptr,{removed});
  check(w.FilterRuleNameEdit().Text()==L"draft","replaced row preserves draft");
  const auto current=w.FilterRuleManagerBox().SelectedItem();
  w.OnFilterRuleSelectionChanged(nullptr,{current});
  check(w.FilterRuleNameEdit().Text()==L"draft","duplicate event preserves draft");
 }
 {
  MainWindow w;w.RefreshFilterRuleManager(0);
  w.FilterRuleNameEdit().Text(L"draft");
  w.FilterRuleManagerBox().SelectedIndex(1);
  w.OnSaveFilterRule(nullptr,event);
  check(w.mFilterRules.items()[1].name==L"Beta","save cannot overwrite newly selected rule");
  w.OnApplyFilterRule(nullptr,event);
  check(w.LeftNameFilterBox().Text().empty(),"apply cannot use a different rule's draft");
  w.OnDeleteFilterRule(nullptr,event);
  check(w.mFilterRules.items().size()==2,"delete cannot remove newly selected rule");
 }
 {
  MainWindow w;w.RefreshFilterRuleManager(0);
  w.FilterRuleManagerBox().SelectedIndex(1);
  const auto current=w.FilterRuleManagerBox().SelectedItem();
  w.OnFilterRuleSelectionChanged(nullptr,{current});
  check(w.FilterRuleNameEdit().Text()==L"Beta","genuine selection loads fields");
  w.FilterRuleMasksEdit().Text(L"*.new");
  w.OnSaveFilterRule(nullptr,event);
  check(w.mFilterRules.items()[1].masks==L"*.new","matching existing rule saves");
  w.OnApplyFilterRule(nullptr,event);
  check(w.LeftNameFilterBox().Text()==L"*.new","matching existing rule applies");
  w.OnDeleteFilterRule(nullptr,event);
  check(w.mFilterRules.items().size()==1&&w.mFilterRules.items()[0].name==L"Alpha","matching rule deletes");
 }
 {
  MainWindow w;w.RefreshFilterRuleManager(0);
  w.OnNewFilterRule(nullptr,event);
  w.FilterRuleNameEdit().Text(L"Gamma");
  w.OnSaveFilterRule(nullptr,event);
  check(w.mFilterRules.items().size()==3&&w.mFilterRules.items()[2].name==L"Gamma","new draft saves");
 }
 for(bool closing:{false,true}){
  MainWindow w;w.RefreshFilterRuleManager(0);
  w.FilterRuleMasksEdit().Text(L"*.changed");
  if(closing)w.mClosing=true;
  else w.FilterRulePanel().Visibility(Visibility::Collapsed);
  w.StatusText().Text(L"keep current status");
  w.OnSaveFilterRule(nullptr,event);
  check(w.mFilterRules.items()[0].masks==L"*.a" &&
        w.StatusText().Text()==L"keep current status",
        closing?"closing save is inert":"hidden save is inert");
  w.StatusText().Text(L"keep current status");
  w.OnApplyFilterRule(nullptr,event);
  check(w.LeftNameFilterBox().Text().empty() &&
        w.StatusText().Text()==L"keep current status",
        closing?"closing apply is inert":"hidden apply is inert");
  w.StatusText().Text(L"keep current status");
  w.OnDeleteFilterRule(nullptr,event);
  check(w.mFilterRules.items().size()==2 &&
        w.StatusText().Text()==L"keep current status",
        closing?"closing delete is inert":"hidden delete is inert");
 }
 return failed?1:0;
}
