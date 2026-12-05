#include <array>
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
 std::vector<Rule> disk=rules;
 bool readable=true,conflict=false;
 int writes=0;
 bool load(){if(!readable)return false;rules=disk;conflict=false;return true;}
 bool save(){if(!readable||conflict)return false;disk=rules;++writes;return true;}
 bool lastSaveConflicted()const{return conflict;}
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
 bool mClosing=false,mPopulatingFilterRules=false,mFilterRuleStoreLoaded=false;
 bool mFilterRuleEditorNeedsSelection=false;
 bool EnsureFilterRuleStoreWritable();
 IInspectable mFilterRuleEditorItem{nullptr};
 fxfile::filterrules::Store mFilterRules;
 struct FilterRuleApplyOwner final {
  std::uint64_t window=0,route=0;
  int side=-1;
  std::wstring folder;
  bool operator==(FilterRuleApplyOwner const&) const=default;
 } mFilterRuleApplyOwner;
 FilterRuleApplyOwner CaptureFilterRuleApplyOwner();
 struct {
  struct Location {bool available=true;bool valid()const{return available;}};
  struct Snapshot {Location folder;hstring parsingName=L"C:/owned";};
  struct Tab {Snapshot data;auto const& snapshot()const{return data;}};
  struct Pane {
   std::size_t active=0;
   std::vector<Tab> tabs{{}};
   std::vector<std::uint64_t> routeIds{4};
   std::vector<std::uint64_t> pending{0};
  };
  struct {int activePane=0;std::array<Pane,2> panes;} model;
  std::uint64_t identity=2;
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
 auto open=[&](MainWindow& w){
  w.InitializeFilterRules();
  w.FilterRulePanel().Visibility(Visibility::Collapsed);
  w.OnToggleFilterRules(nullptr,event);
 };
 {
  MainWindow w;open(w);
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
  MainWindow w;open(w);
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
  MainWindow w;open(w);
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
  MainWindow w;open(w);
  w.OnNewFilterRule(nullptr,event);
  w.FilterRuleNameEdit().Text(L"Gamma");
  w.OnSaveFilterRule(nullptr,event);
  check(w.mFilterRules.items().size()==3&&w.mFilterRules.items()[2].name==L"Gamma","new draft saves");
 }
 for(bool closing:{false,true}){
  MainWindow w;open(w);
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
 for(int k=0;k<7;++k){
  MainWindow w;open(w);
  auto& pane=w.state.model.panes[0];
  if(k==0)++w.state.identity;
  if(k==1)w.state.model.activePane=1;
  if(k==2)++pane.routeIds[0];
  if(k==3)pane.tabs[0].data.parsingName=L"C:/another";
  if(k==4)pane.pending[0]=29;
  if(k==5)pane.tabs[0].data.folder.available=false;
  if(k==6){++w.state.identity;open(w);}
  w.OnApplyFilterRule(nullptr,event);
  check(k==6?w.LeftNameFilterBox().Text()==L"*.a":
        w.LeftNameFilterBox().Text().empty()&&w.RightNameFilterBox().Text().empty(),
        "apply only affects the owner captured on open");
 }
 {
  MainWindow w;
  w.mFilterRules.readable=false;
  w.mFilterRules.rules.clear();
  open(w);
  w.OnNewFilterRule(nullptr,event);
  w.FilterRuleNameEdit().Text(L"Gamma");
  w.OnSaveFilterRule(nullptr,event);
  check(w.mFilterRules.writes==0&&w.mFilterRules.disk.size()==2,
        "unreadable preset file not written");
  w.mFilterRules.readable=true;
  w.OnSaveFilterRule(nullptr,event);
  check(w.mFilterRules.writes==0&&w.mFilterRules.disk.size()==2,
        "repaired preset file not overwritten by stale empty editor");
  check(w.mFilterRules.items().size()==2&&w.FilterRuleNameEdit().Text()==L"Gamma"&&
        w.FilterRuleManagerBox().SelectedIndex()==-1,
        "recovered presets preserve draft and clear the target");
  w.OnNewFilterRule(nullptr,event);
  w.FilterRuleNameEdit().Text(L"Gamma");
  w.OnSaveFilterRule(nullptr,event);
  check(w.mFilterRules.writes==1&&w.mFilterRules.disk.size()==3&&
        w.mFilterRules.disk.front().name==L"Alpha"&&w.mFilterRules.disk.back().name==L"Gamma",
        "explicit retry adds to recovered presets");
 }
 {
  MainWindow w;
  w.mFilterRules.readable=false;
  w.mFilterRules.rules.clear();
  open(w);
  w.mFilterRules.readable=true;
  w.OnDeleteFilterRule(nullptr,event);
  check(w.mFilterRules.writes==0&&w.mFilterRules.items().size()==2,
        "delete reloads restored profile without deleting any preset");
  w.OnDeleteFilterRule(nullptr,event);
  check(w.mFilterRules.writes==0&&w.mFilterRules.disk.size()==2,
        "delete retry without explicit selection cannot remove the first recovered preset");
  w.FilterRuleManagerBox().SelectedIndex(1);
  w.OnFilterRuleSelectionChanged(nullptr,{w.FilterRuleManagerBox().SelectedItem()});
  w.OnDeleteFilterRule(nullptr,event);
  check(w.mFilterRules.writes==1&&w.mFilterRules.disk.size()==1&&
        w.mFilterRules.disk.front().name==L"Alpha",
        "delete after explicit selection removes only that preset");
 }
 for(bool deleting:{false,true}){
  MainWindow w;open(w);
  w.mFilterRules.disk[0].name=L"Newer";
  w.mFilterRules.conflict=true;
  w.FilterRuleNameEdit().Text(L"draft");
  auto mutate=[&]{if(deleting)w.OnDeleteFilterRule(nullptr,event);
                  else w.OnSaveFilterRule(nullptr,event);};
  mutate();
  check(!w.mFilterRuleStoreLoaded&&w.mFilterRules.writes==0&&
        w.mFilterRules.rules[0].name==L"Alpha"&&w.FilterRuleNameEdit().Text()==L"draft",
        "conflict retains previous screen and draft without writing");
  mutate();
  check(w.mFilterRuleStoreLoaded&&w.mFilterRules.writes==0&&
        w.FilterRuleNameEdit().Text()==L"draft"&&w.FilterRuleManagerBox().SelectedIndex()==-1,
        "first retry reloads without replacing the draft or selecting another target");
  w.OnToggleFilterRules(nullptr,event);
  w.OnToggleFilterRules(nullptr,event);
  mutate();
  check(w.mFilterRules.writes==0&&w.FilterRuleNameEdit().Text()==L"draft"&&
        w.FilterRuleManagerBox().SelectedIndex()==-1,
        "reopening cannot silently bind the detached draft to a new target");
  w.OnApplyFilterRule(nullptr,event);
  check(w.LeftNameFilterBox().Text().empty(),"detached draft cannot apply until explicit selection");
 }
 return failed?1:0;
}
