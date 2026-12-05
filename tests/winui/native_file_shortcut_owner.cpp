#include <cstdint>
#include <iostream>
#include <type_traits>

enum class Kind { List, Row, Text, RichEdit, Password, Combo, Suggest, Dialog, Popup };
struct Node {Kind kind; Node* parent=nullptr; bool displayed=true;};
struct ListViewItem{static constexpr Kind kind=Kind::Row;};
struct TextBox{static constexpr Kind kind=Kind::Text;};
struct RichEditBox{static constexpr Kind kind=Kind::RichEdit;};
struct PasswordBox{static constexpr Kind kind=Kind::Password;};
struct ComboBox{static constexpr Kind kind=Kind::Combo;};
struct AutoSuggestBox{static constexpr Kind kind=Kind::Suggest;};
struct ContentDialog{static constexpr Kind kind=Kind::Dialog;};
struct MenuFlyoutPresenter{static constexpr Kind kind=Kind::Popup;};
struct DependencyObject{
 Node* node=nullptr;
 struct ItemsView{
  Node* owner;
  bool IndexOf(DependencyObject item,std::uint32_t& index) const {
   index=0;
   return item.node&&item.node->displayed&&item.node->parent==owner;
  }
 };
 ItemsView Items()const{return {node};}
 explicit operator bool()const{return node;}
 bool operator==(DependencyObject const&)const=default;
 template<class T> auto try_as()const {
  if constexpr(std::is_same_v<T,DependencyObject>)return *this;
  else return DependencyObject{node&&node->kind==T::kind?node:nullptr};
 }
};
using IInspectable=DependencyObject;
using ListView=DependencyObject;
namespace Windows::System{enum class VirtualKey{Enter,Back,Delete};}
using Key=Windows::System::VirtualKey;
namespace Input {
struct KeyRoutedEventArgs{
 Windows::System::VirtualKey key;
 DependencyObject origin;
 mutable bool handled=false;
 auto Key()const{return key;}
 auto OriginalSource()const{return origin;}
 bool Handled()const{return handled;}
 void Handled(bool v)const{handled=v;}
};
}
namespace Microsoft::UI::Xaml {
struct Root {int XamlRoot()const{return 1;}};
namespace Input {
struct FocusManager {
 static inline DependencyObject focused;
 static DependencyObject GetFocusedElement(int){return focused;}
};
}
namespace Media {
struct VisualTreeHelper {
 static DependencyObject GetParent(DependencyObject n){return {n.node->parent};}
};
}
}
using Microsoft::UI::Xaml::Input::FocusManager;
constexpr int VK_CONTROL=1,VK_SHIFT=2,VK_MENU=3;
int GetKeyState(int){return 0;}
struct MainWindow{
 Node left{Kind::List},right{Kind::List};
 bool mClosing=false;
 struct {bool active=false;bool pendingConfirmationToken()const{return active;}} mFileOperations;
 int opened=0,forwarded=0,lastSide=-1;
 ListView LeftFiles(){return {&left};}
 ListView RightFiles(){return {&right};}
 Microsoft::UI::Xaml::Root RootShell(){return {};}
 bool FileListOwnsShortcutInput(ListView const&, Input::KeyRoutedEventArgs const&);
 void OnLeftFileKeyDown(IInspectable const&,Input::KeyRoutedEventArgs const&);
 void OnRightFileKeyDown(IInspectable const&,Input::KeyRoutedEventArgs const&);
 void OpenSelectedFolder(int side){++opened;lastSide=side;}
 void HandleFileShortcut(int side,Input::KeyRoutedEventArgs const&){++forwarded;lastSide=side;}
};
#include "file-shortcut-owner.inc"

int main(){
 int failures=0;
 auto run=[&](MainWindow& w, Node* focus, Node* source, Key key, bool handled,
              int side, bool allowed, char const* label){
  FocusManager::focused={focus};
  w.opened=w.forwarded=0;
  Input::KeyRoutedEventArgs event{key,{source},handled};
  if(side==0)w.OnLeftFileKeyDown({},event);
  else w.OnRightFileKeyDown({},event);
  const bool exact=allowed?
   (key==Key::Enter?w.opened==1&&w.forwarded==0:w.opened==0&&w.forwarded==1)&&
    w.lastSide==side : w.opened==0&&w.forwarded==0&&event.Handled()==handled;
  std::cout<<(exact?"PASS ":"FAIL ")<<label<<'\n';failures+=!exact;
 };
 MainWindow w;
 Node leftRow{Kind::Row,&w.left},rightRow{Kind::Row,&w.right},inlineEditor{Kind::Text,&leftRow};
 Node innerEditor{Kind::Row,&inlineEditor},search{Kind::Text},dialog{Kind::Dialog,&w.left};
 run(w,&search,&leftRow,Key::Delete,false,0,false,"stale Delete after focus moved to search");
 run(w,&rightRow,&leftRow,Key::Back,false,0,false,"stale Backspace after focus moved to other pane");
 run(w,&innerEditor,&innerEditor,Key::Delete,false,0,false,"inline editor's Delete remains local");
 run(w,&leftRow,&innerEditor,Key::Back,false,0,false,"delayed editor key never becomes a list shortcut");
 run(w,&leftRow,&rightRow,Key::Enter,false,0,false,"other list's Enter is rejected");
 run(w,&leftRow,&leftRow,Key::Delete,true,0,false,"already handled Delete stays handled");
 run(w,&dialog,&dialog,Key::Delete,false,0,false,"dialog keeps its own key");
 run(w,&leftRow,&leftRow,Key::Back,false,0,true,"live row routes Backspace");
 run(w,&w.right,&w.right,Key::Delete,false,1,true,"focused list routes Delete");
 run(w,&rightRow,&rightRow,Key::Enter,false,1,true,"live right row opens once");
 Node retiredRow{Kind::Row,&w.left,false};
 run(w,&leftRow,&retiredRow,Key::Enter,false,0,false,"retired row Enter does not open a current selection");
 run(w,&leftRow,&retiredRow,Key::Delete,false,0,false,"retired row Delete does not act on a current selection");
 run(w,&retiredRow,&w.left,Key::Back,false,0,false,"retired focused row does not lend ownership to list");
 retiredRow.displayed=true;
 run(w,&retiredRow,&retiredRow,Key::Enter,false,0,true,"reattached current row opens normally");
 w.mFileOperations.active=true;
 run(w,&rightRow,&rightRow,Key::Enter,false,1,false,"confirmation keeps its own Enter");
 return failures?1:0;
}
