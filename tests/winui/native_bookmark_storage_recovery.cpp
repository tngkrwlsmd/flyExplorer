// Compile the real UI handlers against a memory-only model of the disk store.
#include <string>
#include <vector>
#include <array>
#include <utility>
#include <iostream>
using IInspectable=int;
using RoutedEventArgs=int;
using hstring=std::wstring;
namespace fxfile::bookmarks {enum class MutationResult {Applied,Duplicate,Full};}
using Result=fxfile::bookmarks::MutationResult;
struct Disk {bool readable=false;std::vector<std::wstring> saved{L"existing"};int writes=0;};
struct Store {
 Disk* disk;
 std::vector<std::wstring> live;
 bool load(){
  if(!disk->readable)return false;
  live=disk->saved;
  return true;
 }
 bool save(){
  if(!disk->readable)return false;
  disk->saved=live;
  ++disk->writes;
  return true;
 }
 auto const& items()const{return live;}
 Result add(std::wstring,std::wstring const& path){live.push_back(path);return Result::Applied;}
 Result rename(std::size_t i,std::wstring const& name){
  if(i>=live.size())return Result::Full;
  live[i]=name;return Result::Applied;
 }
 bool erase(std::size_t i){
  if(i>=live.size())return false;
  live.erase(live.begin()+i);return true;
 }
 struct Import {bool loaded;int added,skipped;};
 Import importLegacy(std::wstring const&){live.push_back(L"imported");return {true,1,0};}
};
std::wstring defaultBookmarkName(std::wstring const& path){return path;}
struct MainWindow {
 Disk disk;
 Store mBookmarks{&disk};
 bool mClosing{},mBookmarkStoreLoaded{};
 struct Tab {struct Model {
  int activePane=0;
  struct Pane{unsigned active{};std::vector<std::wstring> filesystemPaths{L"new"};};
  std::array<Pane,2> panes;
 } model;} tab;
 struct Control {
  std::wstring value=L"new";
  std::wstring Text()const{return value;}
  void Text(std::wstring const& x){value=x;}
  int SelectedIndex()const{return 0;}
 } status;
 Tab& ActiveWindowTab(){return tab;}
 Control& StatusText(){return status;}
 Control BookmarkManagerBox(){return {};}
 Control BookmarkNameEdit(){return {};}
 Control BookmarkImportPathBox(){return {};}
 void RefreshBookmarks(){}
 void RefreshBookmarkManager(int){}
 void InitializeBookmarks();
 bool EnsureBookmarkStoreWritable();
 void OnAddBookmark(IInspectable const&,RoutedEventArgs const&);
 void OnRenameBookmark(IInspectable const&,RoutedEventArgs const&);
 void OnDeleteBookmark(IInspectable const&,RoutedEventArgs const&);
 void OnImportBookmarks(IInspectable const&,RoutedEventArgs const&);
};
#include "bookmark-recovery-actions.inc"

int main(){
 int fails=0;
 for(int k=0;k<8;++k){
  MainWindow ui;
  if(k==4)ui.disk.readable=true;
  ui.InitializeBookmarks();
  if(k!=5)ui.disk.readable=true;
  if(k==7)ui.mClosing=true;
  if(k==1)ui.OnImportBookmarks(0,0);
  else if(k==2)ui.OnRenameBookmark(0,0);
  else if(k==3)ui.OnDeleteBookmark(0,0);
  else ui.OnAddBookmark(0,0);
  const bool preserved=ui.disk.writes==0&&
      ui.disk.saved==std::vector<std::wstring>{L"existing"};
  bool ok=false;
  if(k==4)ok=ui.disk.writes==1&&ui.disk.saved==std::vector<std::wstring>{L"existing",L"new"};
  else if(k==5||k==7)ok=preserved&&ui.mBookmarks.live.empty();
  else if(k==6){
   ui.OnAddBookmark(0,0);
   ok=preserved&&ui.disk.writes==1&&
      ui.disk.saved==std::vector<std::wstring>{L"existing",L"new"};
  }else ok=preserved&&ui.mBookmarks.live==ui.disk.saved;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
  fails+=!ok;
 }
 return fails?1:0;
}
