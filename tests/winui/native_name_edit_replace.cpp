// Run the real edit-start handler without filesystem access or native controls.
#include <array>
#include <cstdint>
#include <filesystem>
#include <iostream>
#include <optional>
#include <string>
#include <vector>
using hstring=std::wstring;
namespace fxfile {
namespace filecommand { enum class Kind {CreateFolder,CreateTextFile,CreateMarkdownFile,CreateShortcut,CreateCsvFile,RenameSelected}; }
namespace nameedit {
bool sameRenderedSource(int,std::wstring const&,std::uint64_t,std::wstring const&){return true;}
}}
namespace winrt {template<class T>T unbox_value(int i){return static_cast<T>(i);}}
using fxfile::filecommand::Kind;
struct ListViewItem {
 explicit operator bool()const{return true;}
 int Tag()const{return 1;}
};
struct MainWindow {
 struct Ops {bool locked=false;bool busy()const{return locked;}int pendingConfirmationToken()const{return 0;}} mFileOperations;
 struct Context {int side;std::wstring visibleFolder;};
 struct PendingNameEdit {Kind kind;Context context;std::wstring source;};
 std::optional<PendingNameEdit> mPendingNameEdit{PendingNameEdit{Kind::CreateFolder,{0,L"fixture"},{}}};
 struct Bar {
  bool visible=true;int ends=0;int starts=0;int mode=-1;hstring initial;
  void EndNameEdit(){visible=false;++ends;}
  void BeginNameEdit(int value,hstring const& name,bool){visible=true;++starts;mode=value;initial=name;}
 } bar;
 struct Tab {
  struct Item {std::wstring parsingName=L"fixture.txt",label=L"fixture.txt";
   bool isFolder()const{return false;}bool isFileSystem()const{return true;}
  } item;
  Item* indexedItem(std::size_t){return &item;}
  Item snapshot()const{return item;}
 };
 struct Pane {
  std::size_t active=0;
  std::array<Tab,1> tabs;
  std::array<int,1> pending{};
  std::array<std::wstring,1> filesystemPaths{L"fixture"};
 };
 struct Window {
  struct Model {int activePane=0;std::array<Pane,2> panes;} model;
  std::array<int,2> fileLists{};
 } window;
 struct View {
  int count=1;
  View SelectedItems()const{return *this;}
  int Size()const{return count;}
  View SelectedItem()const{return *this;}
  template<class T>T try_as()const{return {};}
 } view;
 MainWindow& StatusText(){return *this;}void Text(hstring const&){}
 Window& ActiveWindowTab(){return window;}
 Context FileOperationContext(int side){return {side,L"fixture"};}
 View LeftFiles(){return view;}View RightFiles(){return view;}
 bool IsCurrentFileListSelection(int,View,View){return currentRow;}
 bool currentRow=true;
 Bar* fileBar(){return &bar;}
 void BeginFileNameCommand(Kind);
};
#include "name-edit-replace.inc"
int main(){
 int failures=0;
 auto check=[&](bool ok,char const* name){
  std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';failures+=!ok;
 };
 MainWindow noFile;noFile.view.count=0;noFile.BeginFileNameCommand(Kind::RenameSelected);
 check(!noFile.mPendingNameEdit&&!noFile.bar.visible&&noFile.bar.starts==0,"no selection clears old edit");
 MainWindow waiting;waiting.window.model.panes[0].pending[0]=1;waiting.BeginFileNameCommand(Kind::RenameSelected);
 check(!waiting.mPendingNameEdit&&!waiting.bar.visible,"loading folder clears old edit");
 MainWindow stale;stale.currentRow=false;stale.BeginFileNameCommand(Kind::RenameSelected);
 check(!stale.mPendingNameEdit&&!stale.bar.visible,"stale row clears old edit");
 MainWindow ready;ready.BeginFileNameCommand(Kind::RenameSelected);
 check(ready.mPendingNameEdit&&ready.mPendingNameEdit->source==L"fixture.txt"&&ready.bar.visible&&ready.bar.starts==1,"valid replacement opens new editor");
 MainWindow first;first.mPendingNameEdit.reset();first.bar.visible=false;first.BeginFileNameCommand(Kind::RenameSelected);
 check(first.bar.ends==0&&first.bar.starts==1,"first edit has no redundant close");
 MainWindow busy;busy.mFileOperations.locked=true;busy.BeginFileNameCommand(Kind::RenameSelected);
 check(busy.mPendingNameEdit&&busy.bar.visible&&busy.bar.ends==0,"busy response does not supersede edit");
 MainWindow csv;csv.view.count=0;csv.BeginFileNameCommand(Kind::CreateCsvFile);
 check(csv.mPendingNameEdit&&csv.mPendingNameEdit->kind==Kind::CreateCsvFile&&
       csv.mPendingNameEdit->context.side==0&&csv.mPendingNameEdit->source.empty()&&
       csv.bar.mode==5&&csv.bar.initial==L"새 CSV 문서.csv","CSV edit anchors without selection");
 return failures?1:0;
}
