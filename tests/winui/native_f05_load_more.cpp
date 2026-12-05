#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <string_view>

struct Button {
    std::wstring_view name;
    explicit operator bool() const { return !name.empty(); }
    auto Name() const { return name; }
};
struct IInspectable {
    Button button;
    template<class T> T try_as() const { return button; }
};
namespace Microsoft::UI::Xaml { struct RoutedEventArgs {}; }

struct Snapshot {
    std::size_t nextOffset{500}, residentEnd{320},baseOffset{};
    bool truncated{};
    auto residentEndOffset() const { return residentEnd; }
};
struct Session {
    Snapshot value;
    std::size_t frontier{500};
    auto const& snapshot() const { return value; }
    auto indexedFrontier() const { return frontier; }
    auto nameIndex() const { return std::array<int,1>{}; }
};
struct State {
    int visibleRoute{3}, visibleTab{0}, sortMode{};
    std::size_t displayableCount{320}, visibleCount{160};
    bool indexedNameProjection{}, indexToComplete{}, indexedMetadataSort{}, metadataReady{},streamToComplete{},fullModelLimitReached{};
    bool metadataCurrent(int,int,std::size_t) const { return metadataReady; }
};
struct Pane {
    int active{};
    bool pending[1]{};
    int routeIds[1]{3};
    Session tabs[1]{};
};
struct MainWindow {
    struct Model { Pane panes[2]; bool split=true; int activePane=0; };
    struct Window { Model model; State fileLists[2]; } window;
    struct Navigation {
        int requests=0;
        std::uint64_t submitPreviousPage(Model&,int){++requests;return 77;}
    } navigation;
    Navigation* mShellNavigation=&navigation;
    bool mClosing=false;
    int fills{},reads{},chrome{},status{};
    void UpdateNavigationChrome(){++chrome;}
    MainWindow& StatusText(){return *this;}
    void Text(const wchar_t*){++status;}

    bool submitted{true}, lastComplete{};
    auto& ActiveWindowTab() { return window; }
    void FillFiles(int) { ++fills; }
    bool QueueNextFolderPage(int, bool complete) {
        ++reads; lastComplete=complete; return submitted;
    }
    void OnLoadMoreFiles(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
    void OnLoadPreviousFiles(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
};
#include "load-more.inc"

int main() {
    int failures=0;
    auto check=[&](bool pass, char const* name){
        std::cout << (pass?"PASS ":"FAIL ") << name << '\n';
        failures+=!pass;
    };
    const IInspectable left{{L"LeftLoadMoreButton"}};
    MainWindow indexed;
    auto& state=indexed.window.fileLists[0];
    state.indexedNameProjection=true;
    indexed.OnLoadMoreFiles(left,{});
    check(state.visibleCount==320 && indexed.fills==1 && !indexed.reads,"complete_names_last_local_page");
    indexed.OnLoadMoreFiles(left,{});
    check(state.visibleCount==320 && !indexed.reads,"complete_names_late_click");
    MainWindow meta;
    auto& ms=meta.window.fileLists[0];
    ms.indexedNameProjection=ms.indexedMetadataSort=ms.metadataReady=true;
    ms.sortMode=4;
    meta.OnLoadMoreFiles(left,{});
    check(ms.visibleCount==320 && !meta.reads,"complete_metadata_last_local_page");
    MainWindow incomplete;
    auto& inc=incomplete.window.fileLists[0];
    inc.indexedNameProjection=inc.indexToComplete=true;
    incomplete.OnLoadMoreFiles(left,{});
    check(inc.visibleCount==320 && incomplete.reads==1 && incomplete.lastComplete,"incomplete_index_still_streams");
    MainWindow retry;
    auto& retryState=retry.window.fileLists[0];
    retryState.indexedNameProjection=true;
    retryState.visibleCount=retryState.displayableCount;
    auto& retrySnapshot=retry.window.model.panes[0].tabs[0].value;
    retrySnapshot.truncated=true;
    retry.submitted=false;
    retry.OnLoadMoreFiles(left,{});
    check(retry.reads==1&&retry.lastComplete&&retryState.visibleCount==320,
          "partial_name_retry_reenters_bounded_collection_and_keeps_budget_on_rejection");
    retry.submitted=true;
    retry.OnLoadMoreFiles(left,{});
    check(retry.reads==2&&retry.lastComplete&&retryState.visibleCount==480,
          "partial_name_retry_can_succeed_after_rejection");
    retry.OnLoadMoreFiles(left,{});
    check(retry.reads==3&&retryState.visibleCount==480,
          "repeated_async_failure_does_not_inflate_index_display_budget");
    retryState.fullModelLimitReached=true;
    retry.OnLoadMoreFiles(left,{});
    check(retry.reads==3,"explicit_name_index_limit_does_not_retry");
    retryState.fullModelLimitReached=false;
    retry.window.model.panes[0].pending[0]=true;
    retry.OnLoadMoreFiles(left,{});
    check(retry.reads==3,"pending_name_index_continuation_does_not_duplicate");
    MainWindow resident;
    resident.OnLoadMoreFiles(left,{});
    check(resident.window.fileLists[0].visibleCount==320 && resident.fills==1 && resident.reads==1
          && !resident.lastComplete,"resident_stream_next_page");
    resident.submitted=false;
    resident.OnLoadMoreFiles(left,{});
    check(resident.window.fileLists[0].visibleCount==320 && resident.reads==2,"resident_rejected_submit_rolls_back");
    MainWindow fewerVisibleMatches;
    auto& reduced=fewerVisibleMatches.window.fileLists[0];
    reduced.visibleCount=320;
    reduced.displayableCount=23; // Hidden files reduced the matches, not the requested window.
    fewerVisibleMatches.submitted=false;
    fewerVisibleMatches.OnLoadMoreFiles(left,{});
    check(reduced.visibleCount==320 && fewerVisibleMatches.reads==1,
          "rejected_hidden_page_retains_previous_display_budget");
    MainWindow unmatched;
    unmatched.window.fileLists[0].indexedNameProjection=true;
    unmatched.window.model.panes[0].tabs[0].frontier=499;
    unmatched.OnLoadMoreFiles(left,{});
    check(unmatched.reads==1,"frontier_gap_still_streams");
    MainWindow stale;
    stale.window.fileLists[0].visibleRoute=2;
    stale.OnLoadMoreFiles(left,{});
    check(!stale.reads && !stale.fills,"stale_route_does_not_load");
    const IInspectable right{{L"RightLoadMoreButton"}};
    const IInspectable previousLeft{{L"LeftLoadPreviousButton"}};
    const IInspectable previousRight{{L"RightLoadPreviousButton"}};
    MainWindow closing;
    closing.mClosing=true;
    closing.window.model.panes[0].tabs[0].value.baseOffset=160;
    closing.OnLoadMoreFiles(left,{});
    closing.OnLoadPreviousFiles(previousLeft,{});
    check(!closing.fills&&!closing.reads&&!closing.navigation.requests&&!closing.status,
          "closing_ignores_queued_page_buttons");
    MainWindow unsplit;
    unsplit.window.model.split=false;
    unsplit.window.model.panes[1].tabs[0].value.baseOffset=160;
    unsplit.OnLoadMoreFiles(right,{});
    unsplit.OnLoadPreviousFiles(previousRight,{});
    check(!unsplit.fills&&!unsplit.reads&&!unsplit.navigation.requests&&!unsplit.status,
          "hidden_right_ignores_queued_page_buttons");
    MainWindow active;
    active.window.model.panes[0].tabs[0].value.baseOffset=160;
    active.OnLoadPreviousFiles(previousLeft,{});
    check(active.navigation.requests==1&&active.chrome==1&&active.status==1,
          "visible_active_previous_publishes_pending");
    MainWindow background;
    background.window.model.panes[1].tabs[0].value.baseOffset=160;
    background.OnLoadPreviousFiles(previousRight,{});
    check(background.navigation.requests==1&&!background.chrome&&!background.status,
          "visible_background_previous_keeps_shared_chrome");
    return failures!=0;
}
