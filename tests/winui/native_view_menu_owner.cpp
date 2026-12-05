#include <cstdint>
#include <functional>
#include <iostream>
#include <optional>
struct IInspectable {};
struct RoutedEventArgs {};
struct FileToolbar {
 bool viewFlyoutOpen_=true,loaded=true;
 std::optional<std::uint64_t> fileInfoPaneOpenIdentity_=0,current=0;
 std::function<std::optional<std::uint64_t>()> fileInfoPaneContext_=[this]{return current;};
 std::function<void(int)> view_=[this](int index){++updates;last=index;};
 std::function<void(int)> listDisplay_=[this](int index){++updates;last=index;};
 bool OwnsOpenViewMenu();
 void OnViewFileExtensions(IInspectable const&,RoutedEventArgs const&);
 void OnViewHiddenItems(IInspectable const&,RoutedEventArgs const&);
 bool IsLoaded()const{return loaded;}
 int updates{},last=-1,checked=-1;
 void SetViewIndex(int index){checked=index;}
 void ChooseView(int);
};
#include "view-menu-owner.inc"
int main(){
 int failed=0;
 for(int mode=0;mode<9;++mode){
  FileToolbar tb;
  int modeIndex=3;
  if(mode==1)tb.viewFlyoutOpen_=false;
  if(mode==2)tb.current=15;
  if(mode==3)tb.fileInfoPaneOpenIdentity_.reset();
  if(mode==4)tb.current.reset();
  if(mode==5)tb.fileInfoPaneContext_={};
  if(mode==6)tb.loaded=false;
  if(mode==7)tb.view_={};
  if(mode==8)modeIndex=8;
  tb.ChooseView(modeIndex);
  const bool ok=mode==0?tb.updates==1&&tb.checked==3&&tb.last==3:
      tb.updates==0&&tb.checked==-1;
  std::cout<<(ok?"PASS ":"FAIL ")<<mode<<'\n';failed+=!ok;
 }
 for(int option=2;option<=3;++option){
  for(int mode=0;mode<6;++mode){
   FileToolbar tb;
   if(mode==1)tb.viewFlyoutOpen_=false;
   if(mode==2)tb.current=52;
   if(mode==3)tb.loaded=false;
   if(mode==4)tb.fileInfoPaneOpenIdentity_.reset();
   if(mode==5)tb.listDisplay_={};
   if(option==2)tb.OnViewFileExtensions({},{});
   else tb.OnViewHiddenItems({},{});
   const bool ok=mode==0?tb.updates==1&&tb.last==option:tb.updates==0;
   std::cout<<(ok?"PASS ":"FAIL ")<<option<<':'<<mode<<'\n';failed+=!ok;
  }
 }
 return failed?1:0;
}
