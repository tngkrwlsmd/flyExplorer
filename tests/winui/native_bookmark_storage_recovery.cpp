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
struct Disk {bool readable=false;std::vector<std::wstring> saved{L"existing"};int writes=0;bool failSave=false;};
struct Store {
 Disk* disk;
 std::vector<std::wstring> live;
 bool load(){
  if(!disk->readable)return false;
  live=disk->saved;
  return true;
 }
 bool conflict=false;
 bool lastSaveConflicted()const{return conflict;}
 bool save(){
  if(!disk->readable||disk->failSave||conflict)return false;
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
 bool moveAdjacent(std::size_t i,int offset){
  if(i>=live.size()|| (offset!=-1&&offset!=1)||
     (offset==-1&&i==0)|| (offset==1&&i+1==live.size())) return false;
  std::swap(live[i],live[offset==-1?i-1:i+1]);return true;
 }
 struct Import {bool loaded;int added,skipped;};
 Import importLegacy(std::wstring const& source){
  if(source==L"duplicate")return {true,0,1};
  if(source==L"unreadable")return {false,0,0};
  live.push_back(L"imported");return {true,1,0};
 }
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
 } status,name,path,importSource;
 struct Panel { ::Visibility value=::Visibility::Visible;
  auto Visibility()const -> ::Visibility{return value;}
 } panel;
 Panel& BookmarkPanel(){return panel;}
 Tab& ActiveWindowTab(){return tab;}
 Control& StatusText(){return status;}
 Combo const& BookmarkManagerBox(){return box;}
 Control& BookmarkNameEdit(){return name;}
 Control& BookmarkSelectedPathText(){return path;}
 Control& BookmarkImportPathBox(){return importSource;}
 void RefreshBookmarks(){}
 void RefreshBookmarkManager(int selected){
  box.rows.values.clear();mBookmarkEditorItem=nullptr;
  for(auto const& unused:mBookmarks.items()){
   (void)unused;box.rows.values.push_back(std::make_shared<Row>());
  }
  box.index=box.rows.values.empty()?-1:
      (selected<0||static_cast<std::size_t>(selected)>=box.rows.values.size()?0:selected);
  if(box.index>=0){
   mBookmarkEditorItem=box.SelectedItem();
   name.value=mBookmarks.live[box.index];path.value=L"path:"+name.value;
  }
 }
 bool BookmarkEditorMatchesSelection(int);
 void OnBookmarkSelectionChanged(IInspectable const&,SelectionChangedEventArgs const&);
 void InitializeBookmarks();
 bool EnsureBookmarkStoreWritable();
 void OnAddBookmark(IInspectable const&,RoutedEventArgs const&);
 void OnRenameBookmark(IInspectable const&,RoutedEventArgs const&);
 void OnDeleteBookmark(IInspectable const&,RoutedEventArgs const&);
 void OnImportBookmarks(IInspectable const&,RoutedEventArgs const&);
 void OnMoveBookmarkUp(IInspectable const&,RoutedEventArgs const&);
 void OnMoveBookmarkDown(IInspectable const&,RoutedEventArgs const&);
 void MoveSelectedBookmark(int offset);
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
 for(int k=20;k<25;++k){
  MainWindow ui;
  ui.disk.readable=true;
  ui.disk.saved={L"A",L"B"};
  ui.InitializeBookmarks();
  ui.box.index=1;
  if(k!=24)ui.OnBookmarkSelectionChanged({},{{{ui.box.SelectedItem()}}});
  ui.name.value=L"draft";
  auto before=ui.box.SelectedItem();
  if(k==21)ui.importSource.value=L"duplicate";
  if(k==22)ui.disk.failSave=true;
  if(k==23)ui.importSource.value=L"unreadable";
  ui.OnImportBookmarks({},0);
  bool ok=false;
  if(k==20||k==24){
   const int expected=k==20?1:0;
   ok=ui.box.index==expected&&ui.box.SelectedItem()!=before&&
      ui.mBookmarkEditorItem==ui.box.SelectedItem()&&
      ui.path.value==(k==20?L"path:B":L"path:A")&&ui.disk.writes==1&&
      ui.disk.saved==std::vector<std::wstring>{L"A",L"B",L"imported"};
  }else{
   ok=ui.box.index==1&&ui.box.SelectedItem()==before&&ui.name.value==L"draft"&&
      ui.path.value==L"path:B"&&ui.disk.writes==0&&
      ui.disk.saved==std::vector<std::wstring>{L"A",L"B"}&&ui.mBookmarks.live==ui.disk.saved;
  }
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';fails+=!ok;
 }
 {
  MainWindow ui;
  ui.disk.readable=true;
  ui.disk.saved={L"A",L"B"};
  ui.InitializeBookmarks();
  ui.disk.saved={L"A",L"C"};
  ui.mBookmarks.conflict=true;
  ui.OnDeleteBookmark({},0);
  const bool blocked=!ui.mBookmarkStoreLoaded&&ui.disk.writes==0&&
      ui.disk.saved==std::vector<std::wstring>{L"A",L"C"}&&
      ui.status.value.find(L"북마크가 변경")!=std::wstring::npos;
  ui.OnDeleteBookmark({},0);
  const bool reloaded=ui.mBookmarkStoreLoaded&&ui.disk.writes==0&&
      ui.mBookmarks.live==std::vector<std::wstring>{L"A",L"C"};
  const bool ok=blocked&&reloaded;
  std::cout<<(ok?"PASS ":"FAIL ")<<"stale window restores fresh rows without automatically retrying delete"<<'\n';
  fails+=!ok;
 }
 for(int k=26;k<34;++k){
  MainWindow ui;
  ui.disk.readable=true;
  ui.disk.saved={L"A",L"B",L"C"};
  ui.InitializeBookmarks();
  ui.name.value=L"draft";
  ui.status.value=L"unchanged";
  auto first=ui.box.SelectedItem();
  if(k==27)ui.disk.failSave=true;
  if(k==28){ui.disk.saved={L"C",L"B",L"A"};ui.mBookmarks.conflict=true;}
  if(k==29)ui.box.index=1;
  if(k==30)ui.panel.value=Visibility::Collapsed;
  if(k==31)ui.mClosing=true;
  if(k==32)ui.OnMoveBookmarkUp({},0);
  else ui.OnMoveBookmarkDown({},0);
  bool ok=ui.name.value==L"draft";
  if(k==26){
   ok=ok&&ui.disk.writes==1&&ui.disk.saved==std::vector<std::wstring>{L"B",L"A",L"C"}&&
      ui.box.index==1&&ui.mBookmarkEditorItem==ui.box.SelectedItem()&&ui.path.value==L"path:A";
  }else if(k==28){
   ok=ok&&!ui.mBookmarkStoreLoaded&&ui.disk.writes==0&&
      ui.disk.saved==std::vector<std::wstring>{L"C",L"B",L"A"}&&
      ui.mBookmarks.live==std::vector<std::wstring>{L"A",L"B",L"C"};
  }else if(k==33){
   // Moving back up preserves the same item, editing draft and persisted order.
   ui.OnMoveBookmarkUp({},0);
   ok=ok&&ui.disk.writes==2&&ui.disk.saved==std::vector<std::wstring>{L"A",L"B",L"C"}&&
      ui.box.index==0&&ui.name.value==L"draft"&&ui.path.value==L"path:A";
  }else{
   ok=ok&&ui.disk.writes==0&&ui.mBookmarks.live==ui.disk.saved&&
      ui.disk.saved==std::vector<std::wstring>{L"A",L"B",L"C"}&&
      ui.mBookmarkEditorItem==first;
   if(k==30||k==31)ok=ok&&ui.status.value==L"unchanged";
  }
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';fails+=!ok;
 }
 return fails?1:0;
}
