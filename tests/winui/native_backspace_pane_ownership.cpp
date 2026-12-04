// Compile the actual Backspace dispatch branch with a controlled pane activation.
#include <array>
#include <iostream>

namespace Windows::System { enum class VirtualKey { Back }; }
struct Window {
    struct FileOperations {
        bool pending{};
        bool pendingConfirmationToken() const { return pending; }
    } mFileOperations;
    struct Workspace {
        struct Model {
            struct Pane { unsigned active=1; std::array<unsigned,2> routeIds{1,2}; };
            int activePane=0;
            bool split=true;
            std::array<Pane,2> panes{};
        } model;
        unsigned identity=11;
    } workspace;
    struct Input {
        mutable bool handled{};
        void Handled(bool value) const { handled=value; }
    };
    bool mClosing{};
    int mode{}, activations{}, requests{}, target=-1;
    Workspace& ActiveWindowTab() { return workspace; }
    void ActivatePane(int side) {
        ++activations;
        if(mode==1||mode==5) return; // hidden pane or rejected dispatch
        workspace.model.activePane=side;
        if(mode==6) ++workspace.identity;
        if(mode==7) ++workspace.model.panes[side].active;
        if(mode==8) mFileOperations.pending=true;
        if(mode==9) mClosing=true;
        if(mode==10) ++workspace.model.panes[side].routeIds[1];
    }
    void OnBackClicked(void*,void*) {
        ++requests;
        target=workspace.model.activePane;
    }
    void Replay(int side, Input const& args){
        auto vk=Windows::System::VirtualKey::Back;
        bool ctrl=false,shift=false,alt=false;
#include "backspace-ownership.inc"
    }
};
int main() {
    int failed=0;
    for(int mode=0;mode<12;++mode) {
        Window w;
        w.mode=mode;
        if(mode==1)w.workspace.model.split=false;
        if(mode==2)w.mClosing=true;
        if(mode==3)w.mFileOperations.pending=true;
        if(mode==11)w.workspace.model.panes[1].routeIds[1]=0;
        const int side=mode==0?0:mode==4?2:1;
        Window::Input args;
        w.Replay(side,args);
        const bool allowed=mode==0;
        const bool early=(mode>=1&&mode<=4)||mode==11;
        const bool ok=args.handled==allowed&&w.requests==static_cast<int>(allowed)&&
            w.target==(allowed?side:-1)&&w.activations==((early||mode==0)?0:1);
        std::cout<<(ok?"PASS ":"FAIL ")<<mode<<'\n';
        failed+=!ok;
    }
    Window w;
    Window::Input args;
    w.Replay(1,args);
    const bool ok=args.handled&&w.requests==1&&w.target==1&&w.activations==1;
    std::cout<<(ok?"PASS ":"FAIL ")<<"visible inactive pane"<<'\n';
    return failed||!ok;
}
