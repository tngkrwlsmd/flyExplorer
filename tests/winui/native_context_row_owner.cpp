// Compile the production routed handler against memory-only list doubles.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <string>
#include <type_traits>
#include <vector>

struct Node {
 enum Kind { Child, List, Row } kind=Child;
 Node* parent{};
 std::uint64_t tag{};
 bool selected{};
 std::vector<Node*> items, selection;
};
struct ListView;
struct ListViewItem;
struct IInspectable {
 Node* node{};
 explicit operator bool() const {return node!=nullptr;}
 bool operator==(IInspectable const& other) const {return node==other.node;}
 template<class T> T try_as() const;
};
using DependencyObject=IInspectable;
struct ListViewItem:IInspectable {
 ListViewItem(Node* n):IInspectable{n}{}
 auto Tag() const {return node->tag;}
 bool IsSelected() const {return node->selected;}
 void IsSelected(bool on) const {node->selected=on;}
};
struct Items {
 std::vector<Node*>& v;
 bool IndexOf(IInspectable q,std::uint32_t& i) const {
  const auto found=std::find(v.begin(),v.end(),q.node);
  i=static_cast<std::uint32_t>(found-v.begin());
  return found!=v.end();
 }
 void Clear() const {for(auto n:v)n->selected=false;v.clear();}
};
struct ListView:IInspectable {
 ListView(Node* n):IInspectable{n}{}
 auto Tag() const {return node->tag;}
 ::Items Items() const {return {node->items};}
 ::Items SelectedItems() const {return {node->selection};}
};
template<class T> T IInspectable::try_as() const {
 if constexpr (std::is_same_v<T,ListView>) return {node&&node->kind==Node::List?node:nullptr};
 else if constexpr (std::is_same_v<T,ListViewItem>) return {node&&node->kind==Node::Row?node:nullptr};
 else return {node};
}
template<class T> T unbox_value(std::uint64_t tag){return static_cast<T>(tag);}
namespace Microsoft::UI::Xaml {
 namespace Media {struct VisualTreeHelper {
  static DependencyObject GetParent(DependencyObject node){return {node.node->parent};}
 };}
 namespace Input {struct RightTappedRoutedEventArgs {
  Node* source;
  mutable bool handled{};
  IInspectable OriginalSource() const {return {source};}
  int GetPosition(IInspectable) const {return 1;}
  void Handled(bool on) const {handled=on;}
 };}
}
using Microsoft::UI::Xaml::Input::RightTappedRoutedEventArgs;
struct Folder {std::wstring parsingName=L"current";Folder snapshot() const {return *this;}};
struct Pane {unsigned active=0;std::vector<Folder> tabs{Folder{}};std::vector<int> pending{0},routeIds{42};};
struct View {unsigned visibleTab=0;int visibleRoute=42;std::wstring renderedFolder=L"current";};
struct Model {bool split=true;int activePane=0;std::array<Pane,2> panes;};
struct Workspace {std::uint64_t identity=1;Model model;std::array<View,2> fileLists;};
struct MainWindow {
 Node left{Node::List,nullptr,1},right{Node::List,nullptr,1};
 Workspace workspace;
 bool mClosing{},mPopulatingFileLists{};
 int activations{},updates{},file{},background{};
 ListView LeftFiles(){return {&left};} ListView RightFiles(){return {&right};}
 Workspace& ActiveWindowTab(){return workspace;}
 int activationCase=0;
 void ActivatePane(int side){
  ++activations;
  if(activationCase==1)return;
  workspace.model.activePane=side;
  if(activationCase==2){right.items.pop_back();}
  if(activationCase==3){workspace.model.panes[side].routeIds[0]=57;workspace.fileLists[side].visibleRoute=57;}
  if(activationCase==4){right.items.back()->tag=20;}
  if(activationCase==5){workspace.identity=2;right.tag=2;}
 }
 void QueueSelectionPresentationUpdate(){++updates;}
 void ShowAppFileContextMenu(int,ListViewItem,int){++file;}
 void ShowAppBackgroundContextMenu(int,ListView,int){++background;}
 void OnFileRightTapped(IInspectable const&,RightTappedRoutedEventArgs const&);
};
#include "context-row-owner.inc"
int main(){
 int failed=0;
 for(int k=0;k<18;++k){
  MainWindow w;
  const bool opposite=k==2||k==4||k==8||k>=12;
  auto* list=opposite?&w.right:&w.left;
  const int side=opposite?1:0;
  Node selected{Node::Row,list,1,true},row{Node::Row,list,2,k==0};
  Node other{Node::Row,&w.right,2},detached{Node::Row,nullptr,2};
  Node background{Node::Child,list},source{Node::Child,&row};
  list->items={&selected,&row};list->selection={&selected};
  if(k==0)list->selection.push_back(&row);
  RightTappedRoutedEventArgs arg{&source};
  if(k==3)arg.source=&background;
  if(k==4)arg.source=&detached;
  if(k==5)arg.source=&other;
  if(k==6)list->items.pop_back(); // old row still in its visual parent chain
  if(k==7)w.workspace.fileLists[side].visibleRoute=20;
  if(k==8)list->tag=9;
  if(k==9)w.workspace.fileLists[side].renderedFolder=L"previous";
  if(k==10)w.mClosing=true;
  if(k==11)w.workspace.model.panes[side].pending[0]=1;
  if(k==12||k==13)w.activationCase=1;
  if(k==13)arg.source=&background;
  if(k>=14)w.activationCase=k-12;
  w.OnFileRightTapped({list},arg);
  const bool ok=k<4 ?
   arg.handled&&w.activations==(k==2)&&w.file==(k!=3)&&w.background==(k==3)&&
   w.updates==1&&selected.selected==(k==0)&&(k==3||row.selected) :
   !arg.handled&&w.activations==(k>=12)&&!w.file&&!w.background&&!w.updates&&selected.selected&&!row.selected;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
  failed+=!ok;
 }
 return failed?1:0;
}
