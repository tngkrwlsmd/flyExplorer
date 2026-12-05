#include <cstdint>
#include <iostream>
#include <memory>
#include <string>
#include <utility>

using hstring=std::wstring;
struct Workspace{};
struct Session {
    std::uint64_t epoch=17;
    std::uint64_t restoreEpoch() const noexcept { return epoch; }
};
struct Window {
    Session mSessionCoordinator;
    bool mClosing=false;
    int replacements=0;
    std::wstring notice=L"newer view";
    void ApplyWorkspace(Workspace&&){++replacements;}
    Window& StatusText(){return *this;}
    void Text(hstring message){notice=std::move(message);}
};
struct WeakWindow {
    Window* ptr;
    Window* get() const noexcept {return ptr;}
};
void complete(WeakWindow weak,std::uint64_t requestEpoch,bool good)
{
    auto prepared=std::make_shared<Workspace>();
    auto reason=std::make_shared<std::wstring>(L"invalid");
#include "workspace-import.inc"
}

int main()
{
    int failures=0;
    auto check=[&](const char* label,std::uint64_t epoch,bool closed,bool live,
                   bool good,int replacements,std::wstring expected) {
        Window w;
        w.mSessionCoordinator.epoch=epoch;
        w.mClosing=closed;
        complete({live?&w:nullptr},17,good);
        bool ok=w.replacements==replacements&&w.notice==expected;
        failures+=!ok;
        std::cout<<(ok?"PASS ":"FAIL ")<<label<<'\n';
    };
    check("current success",17,false,true,true,1,L"newer view");
    check("current validation error",17,false,true,false,0,L"작업 공간 파일이 올바르지 않습니다: invalid");
    check("late success after navigation",18,false,true,true,0,L"newer view");
    check("late failure after navigation",18,false,true,false,0,L"newer view");
    check("closed owner success",17,true,true,true,0,L"newer view");
    check("closed owner failure",17,true,true,false,0,L"newer view");
    check("destroyed owner",17,false,false,true,0,L"newer view");
    return failures!=0;
}
