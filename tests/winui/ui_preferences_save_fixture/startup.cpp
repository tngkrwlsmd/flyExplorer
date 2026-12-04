#include <windows.h>
#include "preferences_coordinator.h"
#include <iostream>
#include <utility>

// Execute production worker bodies synchronously against the in-memory Win32 fixture.
struct FixtureThread {
    template<class Task> explicit FixtureThread(Task task){task();}
    void detach(){}
};
#include "coordinator.inc"

int main(){
    using fxfile::previewprefs::PreferencesCoordinator;
    using namespace fxfile::uisettings;
    const std::string original="schema=3\r\nlanguage=ko-KR\r\ntheme=dark\r\n"
        "view=tiles\r\naddress-shortcut=3\r\nsearch-shortcut=5\r\n";
    auto reset=[&](bool present,bool accessible){
        exists=present;readable=accessible;stored=original;
        temporary.clear();replacements=0;
    };
    int failed=0;
    auto check=[&](bool ok,const char* scenario){
        std::cout<<(ok?"PASS ":"FAIL ")<<scenario<<'\n';failed+=!ok;
    };

    reset(true,false);
    {
        PreferencesCoordinator w;
        const bool loaded=w.load();
        readable=true; // The original settings become readable after window startup.
        w.setDefaultViewMode(1);
        const bool scheduled=w.persist({},{});
        check(!loaded&&!scheduled&&stored==original&&!replacements&&
              w.current().defaultViewMode==1,"recovered original is protected; view works for this session");
    }
    {
        PreferencesCoordinator w;
        const bool loaded=w.load();
        w.setDefaultViewMode(1);
        const bool scheduled=w.persist({},{});
        Preferences disk;
        check(loaded&&scheduled&&load(disk)&&disk.defaultViewMode==1&&
              disk.theme==Theme::Dark&&disk.addressShortcut==3&&disk.searchShortcut==5,
              "clean startup after recovery loads original settings before saving");
    }
    reset(false,true);
    {
        PreferencesCoordinator w;
        const bool loaded=w.load();
        w.setDefaultViewMode(1);
        const bool scheduled=w.persist({},{});
        Preferences disk;
        check(!loaded&&scheduled&&load(disk)&&disk.defaultViewMode==1&&
              disk.addressShortcut==0&&disk.searchShortcut==2,
              "first install may still create a profile");
    }
    reset(true,true);
    stored="truncated";
    {
        PreferencesCoordinator w;
        const bool loaded=w.load();
        w.setFocusShortcuts(1,4);
        const bool scheduled=w.persist({},{});
        check(!loaded&&!scheduled&&stored=="truncated"&&!replacements&&temporary.empty(),
              "invalid startup file not written or replaced");
    }
    return failed?1:0;
}
