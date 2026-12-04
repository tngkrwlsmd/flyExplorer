// UI-independent guard for the exact file-name edit opened by the user.
// This header has no Windows, filesystem-mutation or WinRT dependencies.
#pragma once
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <iterator>
#include <string>

namespace fxfile::nameedit {

template<class Context>
bool sameScope(Context const& opened,Context const& live) noexcept {
 return opened.windowTabIdentity==live.windowTabIdentity&&
        opened.side==live.side&&opened.tab==live.tab&&
        opened.route==live.route&&
        opened.visibleFolder==live.visibleFolder&&
        opened.visibleShellFolder==live.visibleShellFolder;
}

inline bool sameRenameSource(std::wstring const& opened,
                             std::wstring const& selected) noexcept {
 // A blank edit source never authorizes renaming any selected item.
 return !opened.empty()&&!selected.empty()&&opened==selected;
}

template<class Rendered>
bool sameRenderedSource(Rendered const& visible,
                        std::wstring const& folder,
                        std::uint64_t logical,
                        std::wstring const& source) noexcept {
 // The item index can be recycled by a refreshed snapshot while the
 // old row still belongs to the live XAML list.
 if(folder.empty()||visible.renderedFolder!=folder||source.empty())
  return false;
 const auto found=std::find(visible.renderedLogical.begin(),
                            visible.renderedLogical.end(),logical);
 if(found==visible.renderedLogical.end())return false;
 const auto position=static_cast<std::size_t>(
     std::distance(visible.renderedLogical.begin(),found));
 return position<visible.renderedPaths.size()&&
        visible.renderedPaths[position]==source;
}

} // namespace fxfile::nameedit
