#include <iostream>
#include <string>
#include <vector>
using hstring=std::wstring;
struct ComboBox {
 int id=1, index=0, selected=7;
 int SelectedItem()const{return selected;}
 int SelectedIndex()const{return index;}
 bool operator==(ComboBox const& other)const{return id==other.id;}
};
struct IInspectable {
 ComboBox b;
 template<class T>T try_as()const{return b;}
};
struct SelectionChangedEventArgs {
 struct Items {
   std::vector<int> ids;
   auto Size()const{return ids.size();}
   int GetAt(unsigned i)const{return ids.at(i);}
 } items;
 auto const& AddedItems()const{return items;}
};
struct MainWindow {
 bool mClosing=false,mPopulatingSearchPresets=false;
 struct Preset {std::wstring name;};
 struct Store {std::vector<Preset> values{{L"current"}};auto& items(){return values;}} mSearchPresets;
 ComboBox ui;
 int mSearchPresetAppliedRow=0;
 int calls=0;
 void ApplySearchPresetToUi(Preset const& p){if(p.name==L"current")++calls;}
 ComboBox SearchPresetBox(){return ui;}
 MainWindow& SearchPresetNameBox(){return *this;}
 MainWindow& StatusText(){return *this;}
 void Text(hstring const&){}
 void OnSearchPresetSelectionChanged(IInspectable const&,SelectionChangedEventArgs const&);
};
#include "search-selection.inc"
int main(){
 int count=0;
 auto test=[&](IInspectable sender,SelectionChangedEventArgs e,bool expected,
               bool busy,bool closing,char const* name){
  MainWindow w;w.mPopulatingSearchPresets=busy;w.mClosing=closing;
  w.OnSearchPresetSelectionChanged(sender,e);
  const bool pass=w.calls==(expected?1:0);
  std::cout<<(pass?"PASS ":"FAIL ")<<name<<'\n';count+=!pass;
 };
 test({{1}},{{{7}}},true,false,false,"real current choice");
 test({{1}},{{{6}}},false,false,false,"stale different choice");
 test({{1}},{{{}}},false,false,false,"selection cleared");
 test({{2}},{{{7}}},false,false,false,"unrelated sender");
 test({{1}},{{{7,6}}},false,false,false,"ambiguous selection");
 test({{1}},{{{7}}},false,true,false,"programmatic population");
 test({{1}},{{{7}}},false,false,true,"closing");
 MainWindow pending;
 pending.mSearchPresetAppliedRow=7;
 pending.OnSearchPresetSelectionChanged({{1}},{{{7}}});
 const bool preserved=pending.calls==0;
 std::cout<<(preserved?"PASS ":"FAIL ")<<"delayed programmatic event preserves newer editor draft\n";
 count+=!preserved;
 MainWindow duplicate;
 duplicate.OnSearchPresetSelectionChanged({{1}},{{{7}}});
 duplicate.OnSearchPresetSelectionChanged({{1}},{{{7}}});
 const bool once=duplicate.calls==1;
 std::cout<<(once?"PASS ":"FAIL ")<<"same row applies only once\n";
 count+=!once;
 MainWindow changed;
 changed.mSearchPresetAppliedRow=8;
 changed.OnSearchPresetSelectionChanged({{1}},{{{7}}});
 const bool fresh=changed.calls==1;
 std::cout<<(fresh?"PASS ":"FAIL ")<<"different current row still applies\n";
 count+=!fresh;
 return count?1:0;
}
