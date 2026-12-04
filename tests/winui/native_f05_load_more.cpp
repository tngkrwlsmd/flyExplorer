#include <algorithm>
#include <array>
#include <cstddef>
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
    std::size_t nextOffset{500}, residentEnd{320};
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
    bool indexedNameProjection{}, indexToComplete{}, indexedMetadataSort{}, metadataReady{};
    bool metadataCurrent(int,int,std::size_t) const { return metadataReady; }
};
struct Pane {
    int active{};
    bool pending[1]{};
    int routeIds[1]{3};
    Session tabs[1]{};
};
struct MainWindow {
    struct Window { struct Model { Pane panes[2]; } model; State fileLists[2]; } window;
    int fills{}, reads{};
    bool submitted{true}, lastComplete{};
    auto& ActiveWindowTab() { return window; }
    void FillFiles(int) { ++fills; }
    bool QueueNextFolderPage(int, bool complete) {
        ++reads; lastComplete=complete; return submitted;
    }
    void OnLoadMoreFiles(IInspectable const&, Microsoft::UI::Xaml::RoutedEventArgs const&);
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
    MainWindow resident;
    resident.OnLoadMoreFiles(left,{});
    check(resident.window.fileLists[0].visibleCount==320 && resident.fills==1 && resident.reads==1
          && !resident.lastComplete,"resident_stream_next_page");
    resident.submitted=false;
    resident.OnLoadMoreFiles(left,{});
    check(resident.window.fileLists[0].visibleCount==320 && resident.reads==2,"resident_rejected_submit_rolls_back");
    MainWindow unmatched;
    unmatched.window.fileLists[0].indexedNameProjection=true;
    unmatched.window.model.panes[0].tabs[0].frontier=499;
    unmatched.OnLoadMoreFiles(left,{});
    check(unmatched.reads==1,"frontier_gap_still_streams");
    MainWindow stale;
    stale.window.fileLists[0].visibleRoute=2;
    stale.OnLoadMoreFiles(left,{});
    check(!stale.reads && !stale.fills,"stale_route_does_not_load");
    return failures!=0;
}
