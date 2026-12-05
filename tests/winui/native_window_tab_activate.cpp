// Execute the real WinUI controller against in-memory presentation controls.
#include <array>
#include <iostream>
#include <string>
using hstring=std::wstring;
std::wstring FriendlyAddress(std::wstring const& path){return path;}
bool ILIsEmpty(int){return false;}
namespace fxfile::explorerui { enum class Command {ActivatePane}; }
namespace winrt {
template<class T> T box_value(T value){return value;}
template<class T> T* get_self(T* ptr){return ptr;}
namespace FlyExplorer::implementation {
struct NavigationSidebar{void SyncTreeContext(){}};
}}
struct MainWindow {
 struct Nav {
  struct Folder {bool valid()const{return true;} int get()const{return 1;}};
  struct Snapshot {std::wstring parsingName; Folder folder;};
  Snapshot snap;
  Snapshot const& snapshot()const{return snap;}
  bool canBack()const{return false;}
  bool canForward()const{return false;}
 };
 struct Pane {unsigned active=0;std::array<int,1> pending{};Nav nav;};
 struct Window {
  struct Model {int activePane=0;std::array<Pane,2> panes;} model;
  struct FileList {int sortMode{},viewMode{},groupMode{};
   bool showSelectionCheckboxes{},compactRows{},showFileExtensions{},showHiddenItems{},groupByType{};};
  std::array<FileList,2> fileLists;
 } w;
 struct Workspace {
  Window& current;
  bool reject=false;
  struct Result{bool accepted;};
  Result dispatch(fxfile::explorerui::Command,int side){
   if(reject)return {false};
   current.model.activePane=side;return {true};
  }
 } mWorkspace{w};
 struct Operations {void invalidateRenameOwnerOnNavigation(){}} mFileOperations;
 struct {void invalidateOpen(){}} mFileFavorites;
 struct Search {void invalidate(){}} mSearchController;
 struct Widget {void Text(hstring const&){} void Content(hstring const&){} void IsEnabled(bool){}};
 struct Toolbar {
  void SetSortIndex(int){} void SetViewIndex(int){} void SetGroupState(int){}
  void SetListDisplayState(bool,bool,bool,bool){}
 } bar;
 winrt::FlyExplorer::implementation::NavigationSidebar sidebar;
 hstring title,tab;
 int publishes=0,closedSuggestions=0;
 MainWindow(){
  w.model.panes[0].nav.snap.parsingName=L"left";
  w.model.panes[1].nav.snap.parsingName=L"right";
  Title(L"flyExplorer · left");tab=L"left";
 }
 Window& ActiveWindowTab(){return w;}
 Nav const& Current(){return w.model.panes[w.model.activePane].nav;}
 static hstring WindowTabLabel(Window const& win){return win.model.panes[win.model.activePane].nav.snap.parsingName;}
 void Title(hstring const& value){title=value;}
 void RefreshWindowTabs(){tab=WindowTabLabel(w);++publishes;}
 void CancelTextPreview(){}
 void HideAddressSuggestions(){++closedSuggestions;}
 void ResetInterruptedSearchPresentation(hstring const&){}
 Widget AddressBox(){return {};} Widget BackButton(){return {};} Widget ForwardButton(){return {};}
 Widget UpButton(){return {};} Widget ActivePaneText(){return {};}
 Widget PrimaryPaneTitle(){return {};} Widget SecondaryPaneTitle(){return {};}
 auto SidebarView(){return &sidebar;}
 auto fileBar(){return &bar;}
 void UpdateBreadcrumb(hstring const&){}
 void UpdateActivePaneChrome(){} void UpdateSortPresentation(int){}
 void UpdateSelectionChrome(){} void UpdateFooterSummary(){} void QueueTextPreview(){}
 void ActivatePane(int side);
};
#include "window-tab-activate.inc"
int main(){
 MainWindow w;
 int failures=0;
 auto check=[&](int side,hstring const& label,int publishes,int closedSuggestions,char const* test){
  w.ActivatePane(side);
  bool ok=w.tab==label&&w.title==L"flyExplorer · "+label&&w.publishes==publishes&&w.closedSuggestions==closedSuggestions;
  std::cout<<(ok?"PASS ":"FAIL ")<<test<<'\n';failures+=!ok;
 };
 check(0,L"left",0,0,"same pane does not republish the strip");
 check(1,L"right",1,1,"right activation synchronizes tab and window title");
 w.mWorkspace.reject=true;
 check(0,L"right",1,1,"rejected activation does not change either title");
 w.mWorkspace.reject=false;
 check(0,L"left",2,2,"return to left restores both titles");
 return failures?1:0;
}
