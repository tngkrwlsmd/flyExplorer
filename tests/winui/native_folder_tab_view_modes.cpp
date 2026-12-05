// B22 runtime-only view ownership using production workspace and pane models.
#include "../../app/winui/window_workspace_controller.h"
#include <cassert>
#include <iostream>
#include <utility>
#include <vector>

using fxfile::explorerui::Command;
using fxfile::previewtabs::WindowTabState;
using fxfile::previewtabs::WindowWorkspaceController;
using Mode=WindowTabState::ViewMode;

int main()
{
    WindowWorkspaceController workspace;
    auto& tab=workspace.active();
    tab.fileLists[0].viewMode=Mode::LargeIcons;
    tab.fileLists[1].viewMode=Mode::Content;
    assert(workspace.dispatch(Command::AddTab,0).accepted);
    assert(tab.fileLists[0].viewMode==Mode::LargeIcons);
    tab.fileLists[0].viewMode=Mode::Tiles;
    assert(workspace.dispatch(Command::AddTab,0).accepted);
    tab.fileLists[0].viewMode=Mode::SmallIcons;
    assert(workspace.dispatch(Command::SelectTab,0,0).accepted);
    assert(tab.fileLists[0].viewMode==Mode::LargeIcons);
    assert(workspace.dispatch(Command::SelectTab,0,1).accepted);
    assert(tab.fileLists[0].viewMode==Mode::Tiles);
    assert(!workspace.dispatch(Command::SelectTab,0,8).accepted);
    assert(workspace.dispatch(Command::CloseTabAt,0,0).accepted);
    assert(tab.model.panes[0].active==0&&tab.fileLists[0].viewMode==Mode::Tiles);
    assert(workspace.dispatch(Command::CloseTab,0).accepted);
    assert(tab.fileLists[0].viewMode==Mode::SmallIcons);
    assert(tab.fileLists[1].viewMode==Mode::Content);
    assert(!workspace.dispatch(Command::CloseTab,0).accepted);
    assert(tab.fileLists[0].viewMode==Mode::SmallIcons);

    assert(workspace.create());
    assert(workspace.active().fileLists[0].viewMode==Mode::Details);
    assert(workspace.activate(0));
    assert(workspace.active().fileLists[0].viewMode==Mode::SmallIcons);
    assert(workspace.resetActive(true,{{2,1}},{{0,0}}));
    assert(workspace.dispatch(Command::SelectTab,0,1).accepted);
    assert(workspace.active().fileLists[0].viewMode==Mode::SmallIcons);

    auto payload=[](){
        std::vector<WindowTabState> states;
        states.emplace_back(20);
        auto& tab=states.front();
        assert(tab.model.reset(false,{{2,1}},{{1,0}}));
        tab.tabSortModes[0]={0,0};
        tab.tabViewModes[0]={Mode::Content,Mode::ExtraLargeIcons};
        tab.fileLists[0].viewMode=Mode::ExtraLargeIcons;
        return states;
    };
    auto missing=payload();
    missing.front().tabViewModes[0].pop_back();
    assert(!workspace.replace(std::move(missing),0));
    auto invalid=payload();
    invalid.front().tabViewModes[0][0]=static_cast<Mode>(8);
    assert(!workspace.replace(std::move(invalid),0));
    auto mismatch=payload();
    mismatch.front().fileLists[0].viewMode=Mode::Tiles;
    assert(!workspace.replace(std::move(mismatch),0));
    assert(workspace.count()==2&&workspace.activeIndex()==0);
    assert(workspace.active().fileLists[0].viewMode==Mode::SmallIcons);
    assert(workspace.replace(payload(),0));
    assert(workspace.active().fileLists[0].viewMode==Mode::ExtraLargeIcons);
    assert(workspace.dispatch(Command::SelectTab,0,0).accepted);
    assert(workspace.active().fileLists[0].viewMode==Mode::Content);
    std::cout<<"FOLDER_TAB_VIEW_MODE_RUNTIME_PASS\n";
}
