// Compile the production gesture handlers with in-memory XAML object identities.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <string>
#include <type_traits>
#include <vector>
struct Node {
 enum Kind {Child,List,Row} kind=Child;
 Node* parent{};
 std::uint64_t tag{};
 Node* selected{};
 std::vector<Node*> items;
};
struct ListView;
struct ListViewItem;
struct IInspectable {
 Node* node{};
 explicit operator bool()const{return node!=nullptr;}
 bool operator==(IInspectable const&)const=default;
 template<class T>T try_as()const{
  if constexpr(std::is_same_v<T,ListView>)return {node&&node->kind==Node::List?node:nullptr};
  else if constexpr(std::is_same_v<T,ListViewItem>)return {node&&node->kind==Node::Row?node:nullptr};
  else return {node};
 }
};
using DependencyObject=IInspectable;
struct ListViewItem:IInspectable {
 ListViewItem(Node* n):IInspectable{n}{}
 auto Tag()const{return node->tag;}
};
struct ListView:IInspectable {
 ListView(Node* n):IInspectable{n}{}
 auto Tag()const{return node->tag;}
 IInspectable SelectedItem()const{return {node->selected};}
 struct Collection {
  Node* owner;
  bool IndexOf(IInspectable row,std::uint32_t& index)const{
   const auto found=std::find(owner->items.begin(),owner->items.end(),row.node);
   index=static_cast<std::uint32_t>(found-owner->items.begin());
   return found!=owner->items.end();
  }
 };
 Collection Items()const{return {node};}
};
namespace winrt {template<class T>T unbox_value(std::uint64_t n){return static_cast<T>(n);}}
namespace Microsoft::UI::Xaml::Media {
 struct VisualTreeHelper {
  static DependencyObject GetParent(DependencyObject item){return {item.node->parent};}
 };
}
namespace Input {
 struct DoubleTappedRoutedEventArgs {
  Node* source{};
  mutable bool handled{};
  bool Handled()const{return handled;}
  void Handled(bool value)const{handled=value;}
  IInspectable OriginalSource()const{return {source};}
 };
}
struct Folder {std::wstring parsingName=L"current";Folder snapshot()const{return *this;}};
struct Pane {unsigned active{};std::vector<Folder> tabs{Folder{}};std::vector<int> routeIds{1},pending{0};};
struct State {
 std::uint64_t identity=1;
 struct Model {bool split=true;std::array<Pane,2> panes;} model;
 struct View {unsigned visibleTab=0;int visibleRoute=1;std::wstring renderedFolder=L"current";};
 std::array<View,2> fileLists;
};
struct MainWindow {
 State w;
 Node left{Node::List,nullptr,1},right{Node::List,nullptr,1};
 bool mClosing{},mPopulatingFileLists{};
 int opened=-1;
 ListView LeftFiles(){return {&left};}
 ListView RightFiles(){return {&right};}
 State& ActiveWindowTab(){return w;}
 void OpenSelectedFolder(int side){opened=side;}
 void OpenDoubleTappedFile(int,IInspectable const&,Input::DoubleTappedRoutedEventArgs const&);
 void OnLeftFileDoubleTapped(IInspectable const&,Input::DoubleTappedRoutedEventArgs const&);
 void OnRightFileDoubleTapped(IInspectable const&,Input::DoubleTappedRoutedEventArgs const&);
};
#include "file-double-tap.inc"

int main(){
 int failures=0;
 for(int n=0;n<13;++n){
  MainWindow ui;
  const int side=n==1||n==9?1:0;
  auto list=side?&ui.right:&ui.left;
  Node selected{Node::Row,list,2},alt{Node::Row,list,3};
  Node hit{Node::Child,&selected},background{Node::Child,list};
  list->selected=&selected;list->items={&selected,&alt};
  Input::DoubleTappedRoutedEventArgs args{&hit};
  if(n==2)args.source=&background;
  if(n==3)selected.tag=0;
  if(n==4)args.source=&alt;
  if(n==5)list->items.erase(list->items.begin());
  if(n==6)selected.parent=&ui.right;
  if(n==7)ui.w.fileLists[side].visibleRoute=8;
  if(n==8)ui.w.fileLists[side].renderedFolder=L"old";
  if(n==9)ui.w.model.split=false;
  if(n==10)ui.w.model.panes[side].pending[0]=1;
  if(n==11)list->tag=9;
  if(n==12)args.handled=true;
  if(side)ui.OnRightFileDoubleTapped({list},args);
  else ui.OnLeftFileDoubleTapped({list},args);
  const bool ok=n<2?ui.opened==side:ui.opened<0;
  std::cout<<(ok?"PASS ":"FAIL ")<<n<<'\n';
  failures+=!ok;
 }
 return failures?1:0;
}
