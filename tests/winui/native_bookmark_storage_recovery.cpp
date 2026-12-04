// Compile the real UI handlers against a memory-only model of the disk store.
#include <string>
#include <vector>
#include <array>
#include <utility>
#include <iostream>
#include <memory>
#include <cstdint>
struct Row {};
using IInspectable=std::shared_ptr<Row>;
struct Rows {
 std::vector<IInspectable> values;
 std::uint32_t Size()const{return static_cast<std::uint32_t>(values.size());}
 IInspectable GetAt(std::uint32_t i)const{return values.at(i);}
};
struct SelectionChangedEventArgs {
 Rows added;
 Rows AddedItems()const{return added;}
};
using RoutedEventArgs=int;
using hstring=std::wstring;
enum class Visibility{Collapsed,Visible};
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
 struct Item{std::wstring name,path;};
 mutable std::vector<Item> itemsCache;
 auto const& items()const{
  auto& items=itemsCache;items.clear();
  for(auto const& value:live)items.push_back({value,L"path:"+value});
  return items;
 }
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
 bool mClosing{},mBookmarkStoreLoaded{},mPopulatingBookmarks{};
 IInspectable mBookmarkEditorItem;
 struct Combo {
  int index=-1;
  Rows rows;
  int SelectedIndex()const{return index;}
  IInspectable SelectedItem()const{return index<0?nullptr:rows.GetAt(static_cast<std::uint32_t>(index));}
  Rows Items()const{return rows;}
 } box;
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
 } status,name,path;
 struct Panel { ::Visibility value=::Visibility::Visible;
  auto Visibility()const -> ::Visibility{return value;}
 } panel;
 Panel& BookmarkPanel(){return panel;}
 Tab& ActiveWindowTab(){return tab;}
 Control& StatusText(){return status;}
 Combo const& BookmarkManagerBox(){return box;}
 Control& BookmarkNameEdit(){return name;}
 Control& BookmarkSelectedPathText(){return path;}
 Control BookmarkImportPathBox(){return {};}
 void RefreshBookmarks(){}
 void RefreshBookmarkManager(int){
  box.rows.values.clear();mBookmarkEditorItem=nullptr;
  for(auto const& unused:mBookmarks.items()){
   (void)unused;box.rows.values.push_back(std::make_shared<Row>());
  }
  box.index=box.rows.values.empty()?-1:0;
  if(box.index>=0){mBookmarkEditorItem=box.SelectedItem();name.value=mBookmarks.live.front();}
 }
 bool BookmarkEditorMatchesSelection(int);
 void OnBookmarkSelectionChanged(IInspectable const&,SelectionChangedEventArgs const&);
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
  if(k==1)ui.OnImportBookmarks({},0);
  else if(k==2)ui.OnRenameBookmark({},0);
  else if(k==3)ui.OnDeleteBookmark({},0);
  else ui.OnAddBookmark({},0);
  const bool preserved=ui.disk.writes==0&&
      ui.disk.saved==std::vector<std::wstring>{L"existing"};
  bool ok=false;
  if(k==4)ok=ui.disk.writes==1&&ui.disk.saved==std::vector<std::wstring>{L"existing",L"new"};
  else if(k==5||k==7)ok=preserved&&ui.mBookmarks.live.empty();
  else if(k==6){
   ui.OnAddBookmark({},0);
   ok=preserved&&ui.disk.writes==1&&
      ui.disk.saved==std::vector<std::wstring>{L"existing",L"new"};
  }else ok=preserved&&ui.mBookmarks.live==ui.disk.saved;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
  fails+=!ok;
 }
 // Row ownership and draft invariants.
 for(int k=8;k<16;++k){
  MainWindow ui;
  ui.disk.readable=true;
  ui.disk.saved={L"A",L"B"};
  ui.InitializeBookmarks();
  auto old=ui.box.SelectedItem();
  ui.name.value=L"draft";
  bool ok=false;
  if(k==8||k==9){
   ui.box.index=1;
   if(k==8)ui.OnRenameBookmark({},0);else ui.OnDeleteBookmark({},0);
   ok=ui.disk.writes==0&&ui.disk.saved==std::vector<std::wstring>{L"A",L"B"};
  }else if(k==10){
   ui.box.index=1;
   ui.OnBookmarkSelectionChanged({},{{{old}}});
   ok=ui.name.value==L"draft";
  }else if(k==11){
   ui.OnBookmarkSelectionChanged({},{{{old}}});
   ok=ui.name.value==L"draft";
  }else if(k==12){
   ui.box.index=1;
   ui.OnBookmarkSelectionChanged({},{{{ui.box.SelectedItem()}}});
   const bool synced=ui.name.value==L"B"&&ui.path.value==L"path:B";
   ui.name.value=L"renamed";
   ui.OnRenameBookmark({},0);
   ok=synced&&ui.disk.writes==1&&ui.disk.saved==std::vector<std::wstring>{L"A",L"renamed"};
  }else if(k==13){
   ui.box.index=1;
   ui.OnBookmarkSelectionChanged({},{{{ui.box.SelectedItem()}}});
   ui.OnDeleteBookmark({},0);
   ok=ui.disk.writes==1&&ui.disk.saved==std::vector<std::wstring>{L"A"};
  }else if(k==14){
   ui.RefreshBookmarkManager(0);
   ui.name.value=L"new generation";
   ui.OnBookmarkSelectionChanged({},{{{old}}});
   ok=ui.name.value==L"new generation";
  }else{
   ui.box.index=1;
   ui.mClosing=true;
   ui.OnBookmarkSelectionChanged({},{{{ui.box.SelectedItem()}}});
   ok=ui.name.value==L"draft";
  }
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
  fails+=!ok;
 }
 for(int k=16;k<20;++k){
  MainWindow ui;
  ui.disk.readable=true;
  ui.disk.saved={L"A",L"B"};
  ui.InitializeBookmarks();
  if(k!=19)ui.panel.value=Visibility::Collapsed;
  ui.status.value=L"unchanged";
  ui.name.value=L"late";
  if(k==16)ui.OnRenameBookmark({},0);
  else if(k==17)ui.OnDeleteBookmark({},0);
  else ui.OnImportBookmarks({},0);
  const bool ok=k==19?
      (ui.disk.writes==1 && ui.disk.saved==std::vector<std::wstring>{L"A",L"B",L"imported"}):
      (ui.disk.writes==0 && ui.disk.saved==std::vector<std::wstring>{L"A",L"B"} &&
       ui.status.value==L"unchanged");
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
  fails+=!ok;
 }
 return fails?1:0;
}
