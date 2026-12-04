#include <cstdint>
#include <iostream>

struct UIElement {
 int id{};
 explicit operator bool() const{return id!=0;}
 bool operator==(UIElement const&) const=default;
};
struct IInspectable {
 int id{};
 template<class T>T try_as()const{return T{id};}
};
namespace Microsoft::UI::Xaml::Input {
struct PointerRoutedEventArgs {
 std::uint32_t id=51;
 struct PointerValue{
  std::uint32_t id;
  std::uint32_t PointerId()const{return id;}
 };
 PointerValue Pointer()const{return {id};}
};
}
using Event=Microsoft::UI::Xaml::Input::PointerRoutedEventArgs;
struct MainWindow {
 bool mFileRowPointerArmed=true;
 int mFileRowPointerSide=1;
 std::uint32_t mFileRowPointerId=51;
 UIElement mFileRowPointerElement{31};
 int resets{};
 void ResetFileRowPointerDrag(){++resets;mFileRowPointerArmed=false;}
 void OnFileRowPointerReleased(int,IInspectable const&,Event const&);
};
#include "file-drag-release.inc"

int main(){
 int failed=0;
 for(int test=0;test<7;++test){
  MainWindow win;
  if(test==4)win.mFileRowPointerArmed=false;
  if(test==5)win.mFileRowPointerElement={};
  const int side=test==2?0:1;
  const IInspectable sender{test==1?30:test==6?0:31};
  const Event args{test==3?52u:51u};
  win.OnFileRowPointerReleased(side,sender,args);
  const bool ok=win.resets==(test==0?1:0)&&win.mFileRowPointerArmed==(test!=0&&test!=4);
  std::cout<<(ok?"PASS ":"FAIL ")<<test<<'\n';failed+=!ok;
 }
 return failed?1:0;
}
