#include <array>
#include <iostream>
#include <string>

using hstring=std::wstring;
enum class FocusState {Programmatic};
struct TextBox {
    std::wstring text;
    double width=1,height=1,opacity=0;
    bool hit=false,tab=false;
    int focused=0,selected=0;
    void Width(double w){width=w;}
    void Height(double h){height=h;}
    double Opacity()const{return opacity;}
    void Opacity(double o){opacity=o;}
    void IsHitTestVisible(bool value){hit=value;}
    void IsTabStop(bool value){tab=value;}
    void Focus(FocusState){++focused;}
    void SelectAll(){++selected;}
    auto Text()const{return text;}
    void Text(hstring value){text=value;}
};
struct MainWindow {
    struct FileList {hstring filenameFilter;bool nameFilterEditorOpen=false;};
    struct WindowTab {std::array<FileList,2> fileLists;};
    std::array<WindowTab,2> states;
    std::size_t active=0;
    TextBox boxes[2],status;
    WindowTab& ActiveWindowTab(){return states[active];}
    TextBox& LeftNameFilterBox(){return boxes[0];}
    TextBox& RightNameFilterBox(){return boxes[1];}
    TextBox& StatusText(){return status;}
    void ToggleNameFilter(int);
    void ApplyNameFilter(int side,std::wstring text){states[active].fileLists[side].filenameFilter=std::move(text);}
    void ApplyFilterEditorTest();
};
#include "name-filter.inc"

int main(){
    MainWindow w;
    auto shown=[&](int side){const auto& b=w.boxes[side];return b.width==125&&
        b.height==32&&b.opacity==1&&b.hit&&b.tab;};
    auto hidden=[&](int side){const auto& b=w.boxes[side];return b.width==1&&
        b.height==1&&b.opacity==0&&!b.hit&&!b.tab;};
    int failed=0;
    auto check=[&](bool pass,const char* label){
        std::cout<<(pass?"PASS ":"FAIL ")<<label<<'\n';failed+=!pass;
    };
    w.ToggleNameFilter(0);
    w.states[0].fileLists[0].filenameFilter=L"보고서";
    w.boxes[0].text=L"보고서";
    check(shown(0)&&hidden(1)&&w.boxes[0].focused==1,"explicit show is pane-local and takes focus");
    w.active=1;w.ApplyFilterEditorTest();
    check(hidden(0)&&hidden(1)&&w.boxes[0].text.empty(),"new tab gets closed editors, not the previous appearance");
    w.ToggleNameFilter(1);
    check(hidden(0)&&shown(1)&&w.boxes[1].focused==1,"new tab opts into right editor only");
    w.active=0;w.ApplyFilterEditorTest();
    check(shown(0)&&hidden(1)&&w.boxes[0].text==L"보고서"&&
          w.boxes[0].focused==1&&w.boxes[1].focused==1,"return restores right/left ownership without stealing focus");
    w.active=1;w.ApplyFilterEditorTest();
    check(hidden(0)&&shown(1)&&w.boxes[1].text.empty(),"empty filter can still intentionally be open");
    w.states[1].fileLists[1].filenameFilter=L"current draft";
    w.boxes[1].text=L"current draft";
    w.ToggleNameFilter(1);
    check(w.states[1].fileLists[1].filenameFilter.empty()&&w.boxes[1].text.empty()&&
          w.states[0].fileLists[0].filenameFilter==L"보고서",
          "closing clears the owned filter even without a TextChanged notification");
    w.active=0;w.ApplyFilterEditorTest();
    w.active=1;w.ApplyFilterEditorTest();
    check(hidden(0)&&hidden(1),"explicit close persists when returning to this tab");
    return failed?1:0;
}
