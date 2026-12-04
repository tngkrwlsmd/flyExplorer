#include "../../app/winui/file_group_presentation.h"
#include <iostream>
#include <vector>

using namespace fxfile::filegroup;

int main(){
    const std::vector<Row> rows{{1,true,false,true,L".txt"},
        {2,true,false,true,L".txt"},{3,true,false,true,L".md"},
        {4,true,false,true,L".md"},{5,true,false,true,L".log"}};
    int failed=0;
    for(int x=0;x<6;++x){
        const Request request{91,91,0,0,rows.size(),true,false};
        auto projection=projectByType(request,rows);
        if(!projection.ready())return 2;
        CollapseState groups;
        groups.resetFor(91,0);
        if(x==1||x==3||x==5)groups.toggle(91,0,L".txt");
        if(x==2||x==3||x==5)groups.toggle(91,0,L".md");
        if(x==3||x==5)groups.toggle(91,0,L".log");
        const bool grouped=x!=5;
        const auto groupPage=present(request,projection,groups,x==4?2:160);
        if(!groupPage.ready())return 3;
        const std::vector<int> order{0,1,2,3,4};
        struct State {
            std::size_t matchedFilterCount{},displayableCount{},filteredCount{};
        } state;
        std::size_t count=0;
#include "group-count-bridge.inc"
        const std::size_t expanded=x==1||x==2?3:x==3?0:5;
        const bool ok=count==order.size()&&available==expanded&&
            (!grouped||groupPage.visibleFileRows==(x==4?2:expanded))&&
            (!grouped||groupPage.hasMore==(x==4));
        std::cout<<(ok?"PASS ":"FAIL ")<<x<<'\n';
        failed+=!ok;
    }
    return failed?1:0;
}
