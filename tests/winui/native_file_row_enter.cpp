// Replay the actual WinUI row callback with memory-only row and keyboard doubles.
#include <cstdint>
#include <iostream>
#include <vector>
#include <algorithm>
namespace Windows::System {enum class VirtualKey { Enter, Other };}
namespace Microsoft::UI::Xaml::Input {
struct KeyRoutedEventArgs {
 Windows::System::VirtualKey key=Windows::System::VirtualKey::Enter;
 mutable bool handled=false;
 auto Key() const{return key;}
 void Handled(bool b) const{handled=b;}
};
}
using Args=Microsoft::UI::Xaml::Input::KeyRoutedEventArgs;
using IInspectable=int;
enum {VK_CONTROL,VK_SHIFT,VK_MENU};
int modifier=-1;
int GetKeyState(int key){return key==modifier?0x8000:0;}
struct Rows {
 std::vector<int> rows;
 bool IndexOf(int row,std::uint32_t& index) const{
  auto i=std::find(rows.begin(),rows.end(),row);
  if(i==rows.end())return false;
  index=static_cast<std::uint32_t>(i-rows.begin());
  return true;
 }
};
struct View {
 Rows listed{{11,22}},selected{{11}};
 Rows Items()const{return listed;}
 Rows SelectedItems()const{return selected;}
 int SelectedItem()const{return selected.rows.empty()?0:selected.rows.front();}
};
struct Window {
 bool mClosing{},inputOwned=true;
 View left,right;
 int opened{},properties{};
 View& LeftFiles(){return left;}
 View& RightFiles(){return right;}
 bool FileListOwnsShortcutInput(View const&,Args const&)const{return inputOwned;}
 void OpenSelectedFolder(int side){opened=side+1;}
 void ShowExternalWindowsContextMenu(int side,bool){properties=side+1;}
};
struct Weak { Window* p; Window* get()const{return p;} };
struct Row {
 Window* window;
 int sender;
 Args const& args;
 template<class F>void KeyDown(F handler){handler(sender,args);}
};
void replay(Window& window,int side,int sender,Args const& args){
 const Weak weak{&window};
 Row row{&window,sender,args};
#include "file-row-enter.inc"
}
int main(){
 int failed=0;
 for(int mode=0;mode<12;++mode){
  Window w;
  Args args;
  int side=0,sender=11;
  modifier=-1;
  if(mode==1)w.left.selected.rows={22};
  if(mode==2)sender=9;
  if(mode==3)modifier=VK_CONTROL;
  if(mode==4)modifier=VK_MENU;
  if(mode==5){modifier=VK_MENU;w.left.selected.rows={22};}
  if(mode==6){modifier=VK_MENU;w.left.selected.rows={22,11};}
  if(mode==7)args.key=Windows::System::VirtualKey::Other;
  if(mode==8)w.mClosing=true;
  if(mode==9){side=1;w.right.selected.rows={22};}
  if(mode==10||mode==11)w.inputOwned=false;
  if(mode==11)modifier=VK_MENU;
  replay(w,side,sender,args);
  const bool ok=args.handled==(mode!=3&&mode!=7&&mode!=8&&mode<10)&&
      w.opened==(mode==0?1:0)&&w.properties==((mode==4||mode==6)?1:0);
  std::cout<<(ok?"PASS ":"FAIL ")<<mode<<'\n';failed+=!ok;
 }
 return failed?1:0;
}
