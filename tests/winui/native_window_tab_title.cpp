#include <algorithm>
#include <array>
#include <cwctype>
#include <iostream>
#include <string>
#include <vector>

// Windows filesystem::path filename semantics for the baseline only.
struct FixturePath {
    std::wstring path;
    FixturePath(std::wstring value):path(std::move(value)){}
    FixturePath filename()const{
        const auto index=path.find_last_of(L"\\/");
        return {path.substr(index==path.npos?0:index+1)};
    }
    const auto& native()const{return path;}
};

namespace fxfile::previewtabs {
struct WindowTabState {
    struct Snapshot {std::wstring displayName,parsingName;};
    struct Tab {Snapshot value;const Snapshot& snapshot()const{return value;}};
    struct Pane {size_t active=0;std::vector<Tab> tabs{{}};};
    struct Model {int activePane=0;std::array<Pane,2> panes;} model;
};
}
struct MainWindow {
    std::wstring WindowTabLabel(fxfile::previewtabs::WindowTabState const&)const;
};

#include "window-tab-title.inc"

int main(){
    using fxfile::previewtabs::WindowTabState;
    using S=WindowTabState::Snapshot;
    MainWindow w;
    WindowTabState state;
    int failures=0;
    auto run=[&](int side,S snap,std::wstring expected,const char* label){
        state.model.activePane=side;
        state.model.panes[side].tabs[0].value=std::move(snap);
        const bool pass=w.WindowTabLabel(state)==expected;
        std::cout<<(pass?"PASS ":"FAIL ")<<label<<'\n';failures+=!pass;
    };
    run(0,{},L"새 창 탭","new tab has text before first location");
    run(0,{L"Friendly name",L"C:\\parent\\leaf"},L"Friendly name","Shell display name is authoritative");
    run(0,{L"",L"C:\\parent\\leaf\\"},L"leaf","trailing separator should not hide folder name");
    run(0,{L"",L"C:\\"},L"C:\\","drive root displayed as a root");
    run(0,{L"",L"C:/"},L"C:/","forward slash drive root");
    run(0,{L"",L"shell:MyComputerFolder"},L"내 PC","known virtual root uses friendly display");
    run(1,{L"",L"C:\\other\\right"},L"right","right side uses its own current folder");
    return failures?1:0;
}
