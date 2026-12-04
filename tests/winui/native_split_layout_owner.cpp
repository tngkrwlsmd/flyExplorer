// Use real split-layout code and narrow call-site excerpts with XAML doubles.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>

enum class Visibility {Visible,Collapsed};
enum class GridUnitType {Star,Pixel};
struct GridLength {double weight;GridUnitType unit;};
struct Column {
 double measured;
 GridLength value{1,GridUnitType::Star};
 double ActualWidth() const {return measured;}
 void Width(GridLength width){value=width;}
};
struct Element {
 ::Visibility value=::Visibility::Visible;
 void Visibility(::Visibility state){value=state;}
};
struct MainWindow {
 struct Tab {struct Model {bool split=true;} model;std::uint32_t splitPermille=500;};
 std::array<Tab,2> tabs;
 unsigned active{};
 Column first{300},second{700};
 Element secondary,divider;
 Tab& ActiveWindowTab(){return tabs[active];}
 Column& PrimaryColumn(){return first;}
 Column& SecondaryColumn(){return second;}
 Element& SecondaryPane(){return secondary;}
 Element& PaneDivider(){return divider;}
 void ApplyPaneSplitLayout();
 void SuspendRatio(){
  [[maybe_unused]] auto& state=ActiveWindowTab();
#include "split-suspend.inc"
 }
 void SaveRatio(){
#include "split-save.inc"
 }
 void RestoreWorkspaceLayout(){
#include "split-workspace.inc"
 }
 void ActivateLayout(){
  [[maybe_unused]] auto& state=ActiveWindowTab();
  [[maybe_unused]] const auto split=state.model.split;
#include "split-tab.inc"
 }
 void ToggleLayout(){
#include "split-toggle.inc"
 }
};
#include "split-common.inc"

int main(){
 for(int k=0;k<9;++k){
  MainWindow w;
  w.tabs[0].splitPermille=600;
  w.tabs[1].splitPermille=400;
  bool ok=false;
  auto weights=[&](double a,double b,GridUnitType right=GridUnitType::Star){
   return w.first.value.weight==a&&w.first.value.unit==GridUnitType::Star&&
          w.second.value.weight==b&&w.second.value.unit==right&&
          w.secondary.value==(b?Visibility::Visible:Visibility::Collapsed)&&
          w.divider.value==(b?Visibility::Visible:Visibility::Collapsed);
  };
  switch(k){
  case 0:w.SuspendRatio();ok=w.tabs[0].splitPermille==600;break;
  case 1:w.active=1;w.SaveRatio();ok=w.tabs[1].splitPermille==400;break;
  case 2:w.RestoreWorkspaceLayout();ok=weights(600,400);break;
  case 3:w.tabs[0].model.split=false;w.RestoreWorkspaceLayout();
         ok=weights(1000,0,GridUnitType::Pixel);break;
  case 4:w.ActivateLayout();ok=weights(600,400);break;
  case 5:w.active=1;w.ActivateLayout();ok=weights(400,600);break;
  case 6:w.tabs[0].model.split=false;w.ToggleLayout();
         ok=weights(1000,0,GridUnitType::Pixel);
         w.tabs[0].model.split=true;w.ToggleLayout();
         ok=ok&&weights(600,400);break;
  case 7:w.first.measured=w.second.measured=0;w.active=1;w.SuspendRatio();
         ok=w.tabs[0].splitPermille==600&&w.tabs[1].splitPermille==400;break;
  case 8:w.first.measured=401;w.second.measured=599;
         w.active=0;w.SuspendRatio();w.active=1;w.SaveRatio();
         ok=w.tabs[0].splitPermille==600&&w.tabs[1].splitPermille==400;break;
  }
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
 }
}
