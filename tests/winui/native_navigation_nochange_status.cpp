// Replay the actual no-change completion branch against an in-memory window.
#include <cstdint>
#include <iostream>
#include <string>

struct Window {
    using HString=std::wstring;
    using hstring=std::wstring;
    enum class Kind{NoChange,Failed};
    struct Completion {bool active=true;int side=0;std::uint64_t request=7;Kind kind=Kind::NoChange;};
    struct TextBlock {
        HString text=L"폴더를 불러오는 중입니다.";
        HString const& Text()const{return text;}
        void Text(HString value){text=std::move(value);}
    } status;
    struct Tab{
        struct{int activePane=0;}model;
        std::wstring fileOperationNotice;
        struct{struct{bool afterRefresh=false;}fileCommandReveal;}fileLists[2];
    } tab;
    std::uint64_t mNavigationLoadingRequest=7;
    bool selectedSearchRow=false;
    int chrome=0,metadata=0,reveal=0,restore=0,previewResumes=0;
    Tab& ActiveWindowTab(){return tab;}
    TextBlock& StatusText(){return status;}
    void UpdateNavigationChrome(){++chrome;}
    void ScheduleFileMetadata(int){++metadata;}
    void ScheduleFileDetails(int){}
    void ResumeTextPreviewAfterNavigation(std::uint64_t request){if(request==7)++previewResumes;}
    void FillFiles(int){++reveal;}
    void UpdateSelectionChrome(){}
    void UpdateFooterSummary(){}
    void Replay(Completion completed,bool continuation=false) {
        const bool acceptedSearchLocate=tab.fileLists[completed.side].fileCommandReveal.afterRefresh;
        auto reportSearchTargetNotShown=[&]{
            if(acceptedSearchLocate&&!selectedSearchRow)status.text=L"search result unavailable";
        };
        auto continueRestore=[&]{++restore;};
#include "navigation-nochange.inc"
    }
};
int main(){
    int failures=0;
    for(int i=0;i<12;++i){
        Window w;
        Window::Completion c;
        if(i==1)c.active=false;
        if(i==2)c.side=1;
        if(i==3)c.request=6;
        if(i==4)w.status.text=L"new notice";
        if(i==5)w.tab.fileLists[0].fileCommandReveal.afterRefresh=true;
        if(i==6)w.mNavigationLoadingRequest=0;
        if(i==7)c.kind=Window::Kind::Failed;
        if(i==8)w.tab.fileOperationNotice=L"existing file warning";
        if(i>=9){
            w.tab.fileLists[0].fileCommandReveal.afterRefresh=true;
            w.selectedSearchRow=true;
        }
        if(i==10)w.tab.fileOperationNotice=L"existing file warning";
        if(i==11)w.status.text=L"new notice";
        const auto initial=w.status.text;
        w.Replay(c,i==6);
        const bool okStatus=i==0?w.status.text==L"현재 폴더가 이미 열려 있습니다.":
            i==5?w.status.text==L"search result unavailable":
            (i==8||i==10)?w.status.text==L"existing file warning":
            i==9?w.status.text==L"검색 결과를 선택했습니다.":w.status.text==initial;
        const bool okTicket=w.mNavigationLoadingRequest==(i==3?7:0);
        const bool okPreview=w.previewResumes==(i==0||i==4||i==5||i>=8?1:0);
        const bool ok=okStatus&&okTicket&&okPreview&&(i==7||w.restore==1);
        std::cout<<(ok?"PASS ":"FAIL ")<<i<<'\n';failures+=!ok;
    }
    return failures?1:0;
}
