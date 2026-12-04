// The production consent and queue preflight run with in-memory UI doubles.
#include <array>
#include <cstdint>
#include <iostream>
#include <string>

struct IInspectable {};
struct RoutedEventArgs {};
struct Button {
 std::wstring label,accessible;
 void Content(wchar_t const* text){label=text;}
};
namespace winrt {
 wchar_t const* box_value(wchar_t const* text){return text;}
}
namespace Microsoft::UI::Xaml::Automation {
 struct AutomationProperties {
  static void SetName(Button& b,wchar_t const* text){b.accessible=text;}
 };
}
struct TextBox {
 std::wstring value;
 void Text(wchar_t const* text){value=text;}
};
struct MainWindow {
 struct State {
  bool fileInfoPaneVisible=true;
#ifdef LOCAL_CONSENT
#include "preview-consent-state.inc"
#else
  bool textPreviewEnabled=false;
#endif
 };
 std::array<State,2> tabs;
 int active=0,starts=0,cancels=0;
 bool mClosing=false,mTextPreviewEnabled=false;
 std::uint64_t mTextPreviewSuspendedNavigation=0;
 Button button;
 TextBox contents,status;
 State& ActiveWindowTab(){return tabs[active];}
 TextBox& TextPreviewBody(){return contents;}
 TextBox& TextPreviewStatus(){return status;}
 Button& TextPreviewToggleButton(){return button;}
 void CancelTextPreview() noexcept{++cancels;}
 void SyncTextPreviewToggle();
 void OnToggleTextPreview(IInspectable const&,RoutedEventArgs const&);
 void QueueTextPreview();
 void ShowTab(int index){
  active=index;
#include "preview-consent-layout.inc"
  QueueTextPreview();
 }
 void ClosePane(){
  auto& state=ActiveWindowTab();
  state.fileInfoPaneVisible=false;
#include "preview-consent-close.inc"
  ShowTab(active);
 }
};
#include "preview-consent-actions.inc"

int main(){
 int failed=0;
 for(int k=0;k<7;++k){
  MainWindow w;
  const auto labelOff=std::wstring(L"텍스트 미리보기 켜기");
  const auto labelOn=std::wstring(L"텍스트 미리보기 끄기");
  w.OnToggleTextPreview({},{});
  bool ok=w.starts==1&&w.button.label==labelOn&&w.button.accessible==labelOn;
  switch(k){
  case 0:break;
  case 1:w.contents.value=L"previous";w.mTextPreviewSuspendedNavigation=77;w.ShowTab(1);
         ok=ok&&w.starts==1&&w.contents.value.empty()&&
            w.button.label==labelOff&&w.button.accessible==labelOff&&
            w.mTextPreviewSuspendedNavigation==0;break;
  case 2:w.ShowTab(1);w.OnToggleTextPreview({},{});
         ok=ok&&w.starts==2&&w.button.label==labelOn;break;
  case 3:w.ShowTab(1);w.ClosePane();w.ShowTab(0);
         ok=ok&&w.starts==2&&w.button.label==labelOn;break;
  case 4:w.ClosePane();w.tabs[0].fileInfoPaneVisible=true;w.ShowTab(0);
         ok=ok&&w.starts==1&&w.button.label==labelOff;break;
  case 5:w.OnToggleTextPreview({},{});ok=ok&&w.starts==1&&w.button.label==labelOff;break;
  case 6:w.ShowTab(1);w.ShowTab(0);ok=ok&&w.starts==2&&w.button.label==labelOn;break;
  }
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
  failed+=!ok;
 }
 return failed?1:0;
}
