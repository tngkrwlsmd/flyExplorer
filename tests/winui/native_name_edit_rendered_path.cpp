// Rendered row identity versus the action model, without a filesystem.
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
struct Presented{
    std::wstring renderedFolder=L"folder";
    std::vector<std::uint64_t> renderedLogical{9,4};
    std::vector<std::wstring> renderedPaths{L"file-B",L"file-A"};
};
#include "name-edit-rendered.inc"
template<class R>
bool check(R const& r,std::wstring const& f,std::uint64_t row,std::wstring const& path) {
#if FLY_HAS_RENDERED_NAME_GUARD
    return fxfile::nameedit::sameRenderedSource(r,f,row,path);
#else
    // Exact pre-fix behavior: the source came straight from the current
    // index, after route and row membership were independently accepted.
    return !path.empty();
#endif
}
int main(){
    Presented r;
    int failed=0;
    auto test=[&](char const* name,bool got,bool expected){
        const bool ok=got==expected;
        std::cout<<(ok?"PASS ":"FAIL ")<<name<<'\n';failed+=!ok;
    };
    test("sorted row matches its logical tag",check(r,L"folder",4,L"file-A"),true);
    test("reused index points to a different file",check(r,L"folder",4,L"file-B"),false);
    test("same index and path from the old folder",check(r,L"other",4,L"file-A"),false);
    test("unrendered logical id",check(r,L"folder",7,L"file-A"),false);
    test("exact Windows spelling",check(r,L"folder",4,L"FILE-A"),false);
    test("blank current path",check(r,L"folder",4,L""),false);
    test("blank folder identity",check(r,L"",4,L"file-A"),false);
    r.renderedPaths.pop_back();
    test("rendered path entry missing",check(r,L"folder",4,L"file-A"),false);
    return failed?1:0;
}
