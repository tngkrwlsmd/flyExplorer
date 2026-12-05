// WinUI-preview file-list cache state; no UI objects or Shell COM interfaces.
#pragma once
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>
#include "file_group_presentation.h"
#include "file_group_modes.h"
#include "file_group_tab_cache.h"

namespace fxfile::previewlist {
enum class FileViewMode : int { Details=0, List=1, SmallIcons=2, MediumIcons=3, LargeIcons=4, ExtraLargeIcons=5, Tiles=6, Content=7 };

// Shell display names may already omit a registered extension. Prefer the
// physical leaf for regular rooted paths; preserve provider and folder labels.
constexpr std::wstring_view fileLabelForDisplay(std::wstring_view shellLabel,
    std::wstring_view parsingPath,bool folder,bool filesystem) noexcept {
    // Give a navigable virtual item a visible and accessible name without
    // presenting the provider's opaque parsing target as a user-facing label.
    if(!filesystem){
        if(!shellLabel.empty()||parsingPath.empty())return shellLabel;
        return folder?L"가상 폴더":L"가상 항목";
    }
    if(folder||parsingPath.size()<4)return shellLabel;
    const auto separator=[](wchar_t ch){return ch==L'\\'||ch==L'/';};
    const auto first=parsingPath.front();
    const bool drive=((first>=L'A'&&first<=L'Z')||(first>=L'a'&&first<=L'z'))&&
        parsingPath[1]==L':'&&separator(parsingPath[2]);
    auto last=parsingPath.find_last_of(L"\\/");
    if(!drive){
        if(!separator(first)||!separator(parsingPath[1])||
           parsingPath[2]==L'?'||parsingPath[2]==L'.')return shellLabel;
        const auto serverEnd=parsingPath.find_first_of(L"\\/",2);
        if(serverEnd==std::wstring_view::npos||serverEnd==2)return shellLabel;
        const auto shareEnd=parsingPath.find_first_of(L"\\/",serverEnd+1);
        if(shareEnd==std::wstring_view::npos||shareEnd==serverEnd+1)return shellLabel;
    }
    if(last==std::wstring_view::npos||last+1>=parsingPath.size())return shellLabel;
    const auto leaf=parsingPath.substr(last+1);
    if(leaf==L"."||leaf==L".."||leaf.find_first_of(L":*?\"<>|")!=std::wstring_view::npos)
        return shellLabel;
    return leaf;
}

// F01-B: display-only name. Never use for Shell identity, rename, or transfer.
constexpr std::wstring_view visibleFileName(std::wstring_view name,
    bool folder,bool filesystem,bool showExtensions) noexcept {
    if(showExtensions||folder||!filesystem)return name;
    const auto dot=name.find_last_of(L'.');
    if(dot==std::wstring_view::npos||dot==0||dot+1==name.size())return name;
    return name.substr(0,dot);
}
static_assert(visibleFileName(L"notes.txt",false,true,false)==L"notes");
static_assert(visibleFileName(L"archive.tar.gz",false,true,false)==L"archive.tar");
static_assert(visibleFileName(L"report.txt",false,true,true)==L"report.txt");
static_assert(visibleFileName(L"folder.ext",true,true,false)==L"folder.ext");
static_assert(visibleFileName(L"virtual.pdf",false,false,false)==L"virtual.pdf");
static_assert(visibleFileName(L".gitignore",false,true,false)==L".gitignore");
static_assert(visibleFileName(L"name.",false,true,false)==L"name.");
static_assert(visibleFileName(L"한글.문서",false,true,false)==L"한글");
static_assert(visibleFileName(L"plain",false,true,false)==L"plain");
struct FileMetadata final {
    std::uint64_t bytes=0;
    std::uint64_t modified=0;
    std::wstring bytesLabel;
    std::wstring dateLabel;
    std::wstring typeKey;
    bool sizeKnown=false;
    bool dateKnown=false;
};
struct FileDetail final {
    std::wstring typeLabel;
    std::vector<unsigned char> iconBgra; // optional isolated system item icon
    std::uint32_t iconWidth=0,iconHeight=0;
    bool knownFolderVisual=false;
    std::vector<unsigned char> thumbnailBgra;
    std::uint32_t thumbnailWidth=0,thumbnailHeight=0;
};
struct PaneState final {
    int sortMode=0;
    FileViewMode viewMode=FileViewMode::Details;
    // F01: view-only, owned by one WindowTab/pane; explicit private session v3 persists these.
    bool showSelectionCheckboxes=false;
    bool compactRows=false;
    bool showFileExtensions=true; // pane-local display default, no user filesystem mutation.
    bool showHiddenItems=false; // ordinary Shell-hidden items; no OS-global setting.
    bool groupByType=false; // F05 opt-in and pane-local, never OS-global
    fxfile::filegroup::CollapseState groupCollapse{};
    fxfile::filegroup::Mode groupMode=fxfile::filegroup::Mode::Type;
    fxfile::filegroup::TabGrouping groupTabCache{};
    std::uint64_t groupRenderGeneration=0;
    // Rendering inputs of the cached details, independent of the active view.
    std::uint32_t visualPixels=0;
    std::uint32_t detailThumbnailPixels=0;
    FileViewMode detailViewMode=FileViewMode::Details;
    double nameColumnWidth=168.0;
    double typeColumnWidth=180.0;
    double sizeColumnWidth=80.0;
    // Render a bounded first view page. Large Shell folders keep only the
    // currently streamed native pages; route/tab identity resets both view
    // paging and continuation intent on navigation without stale UI rows.
    std::wstring filenameFilter;
    bool nameFilterEditorOpen=false; // Transient, per WindowTab and pane.
    // Collapsing a group changes paging, not which files match the filter.
    std::size_t matchedFilterCount=0;
    std::size_t displayableCount=0;
    std::size_t visibleCount=160;
    std::uint64_t visibleRoute=0;
    std::size_t visibleTab=0;
    bool streamToComplete=false;
    bool indexToComplete=false;
    bool indexedNameSort=false;
    bool indexedMetadataSort=false;
    bool indexedNameProjection=false; // projected logical item index
    bool fullModelLimitReached=false;
    std::vector<FileMetadata> metadata;
    std::vector<FileDetail> details;
    std::size_t renderedBaseOffset=0;
    // Runtime-only identity of the folder which produced renderedPaths.
    // A tab navigation can retain its route while changing the folder.
    std::wstring renderedFolder;
    // One-shot UI reveal after a successful local create/rename refresh
    // or the exact navigation requested by a search-result locate command.
    // Owned by this WindowTab/pane; never persisted or used as a Shell path.
    struct FileCommandReveal final {
        std::wstring target;
        std::wstring folder;
        std::uint64_t route=0;
        std::size_t tab=0;
        std::uint64_t navigationRequest=0;
        bool afterRefresh=false;
        bool exactTarget=false;
        void clear() noexcept {
            target.clear();
            folder.clear();
            route=0;
            tab=0;
            navigationRequest=0;
            afterRefresh=false;
            exactTarget=false;
        }
        void completeNavigation(std::uint64_t request,
            std::uint64_t currentRoute,std::size_t currentTab,
            bool applied,bool sameFolder) noexcept {
            if(!navigationRequest||navigationRequest!=request||
               route!=currentRoute||tab!=currentTab||
               target.empty()||!applied||!sameFolder){
                clear();
                return;
            }
            navigationRequest=0;
            afterRefresh=true;
        }
    } fileCommandReveal{};
    std::vector<std::uint64_t> renderedLogical;
    std::vector<std::wstring> renderedPaths;
    std::uint64_t metadataRoute=0,metadataEpoch=0;
    std::size_t metadataTab=0;
    bool metadataPublished=false;
    std::uint64_t route=0,epoch=0;
    std::size_t tab=0;
    // A background tab may be removed before the visible PaneTab. Rebase
    // route-owned view state, not file paths or the selected model session.
    // Keep metadataTab/detail tab unchanged so the previous worker cannot
    // be mistaken for a new request: the UI schedules new tab-indexed work.
    void onTabClosed(std::size_t removed,std::uint64_t closedRoute,int side) {
        groupTabCache.onTabClosed(removed,closedRoute,side);
        if(groupCollapse.matches(closedRoute,removed,side))
            groupCollapse.resetFor(0,0,side);
        else groupCollapse.shiftTabAfterClose(removed,side);
        if(fileCommandReveal.route==closedRoute)
            fileCommandReveal.clear();
        else if(fileCommandReveal.route&&fileCommandReveal.tab>removed)
            --fileCommandReveal.tab;
        if(visibleRoute==closedRoute)visibleRoute=0;
        else if(visibleRoute&&visibleTab>removed)--visibleTab;
        if(metadataRoute==closedRoute)invalidateMetadata();
        if(route==closedRoute)invalidateDetails();
    }
    void invalidateMetadata() noexcept {
        ++metadataEpoch;
        metadataPublished=false;
        metadata.clear();
        metadataRoute=0;
    }
    void invalidateDetails() noexcept {
        ++epoch;
        details.clear();
        visualPixels=0;
        detailThumbnailPixels=0;
        detailViewMode=FileViewMode::Details;
        route=0;
    }
    void invalidate() noexcept {
        invalidateMetadata();
        invalidateDetails();
    }
    std::uint64_t beginMetadata(
        std::uint64_t nextRoute,std::size_t nextTab) {
        ++metadataEpoch;
        metadataPublished=false;
        metadataRoute=nextRoute;
        metadataTab=nextTab;
        metadata.clear();
        return metadataEpoch;
    }
    bool metadataCurrent(
        std::uint64_t expectedRoute,std::size_t expectedTab,
        std::size_t expectedItems) const noexcept {
        return metadataRoute!=0 && metadataRoute==expectedRoute &&
               metadataTab==expectedTab && metadata.size()==expectedItems;
    }
    bool acceptsMetadata(
        std::uint64_t ticket,std::uint64_t expectedRoute,
        std::size_t expectedTab) const noexcept {
        return metadataEpoch==ticket && metadataRoute!=0 &&
               metadataRoute==expectedRoute && metadataTab==expectedTab;
    }
    std::uint64_t begin(std::uint64_t nextRoute,std::size_t nextTab) {
        ++epoch;
        route=nextRoute;
        tab=nextTab;
        details.clear();
        return epoch;
    }
    bool isCurrent(std::uint64_t expectedRoute,std::size_t expectedTab,
                   std::size_t expectedItems) const noexcept {
        return route!=0 && route==expectedRoute && tab==expectedTab &&
               details.size()==expectedItems;
    }
    bool accepts(std::uint64_t ticket,std::uint64_t expectedRoute,
                 std::size_t expectedTab) const noexcept {
        return epoch==ticket && route!=0 && route==expectedRoute &&
               tab==expectedTab;
    }
};
} // namespace fxfile::previewlist
