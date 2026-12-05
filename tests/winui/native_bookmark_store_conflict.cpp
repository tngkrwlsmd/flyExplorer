#include "bookmark_store.h"
#include <algorithm>
#include <iostream>
#include <iterator>
#include <sstream>
#include <utility>

using DWORD=unsigned long;
using HANDLE=int;
constexpr HANDLE INVALID_HANDLE_VALUE=-1,kLockHandle=1,kStageHandle=2;
constexpr DWORD GENERIC_READ=1,GENERIC_WRITE=2,OPEN_ALWAYS=4;
constexpr DWORD FILE_FLAG_OPEN_REPARSE_POINT=8,FILE_ATTRIBUTE_DIRECTORY=16;
constexpr DWORD TRUNCATE_EXISTING=32,FILE_ATTRIBUTE_NORMAL=128;
constexpr DWORD FILE_ATTRIBUTE_REPARSE_POINT=1024,INVALID_FILE_ATTRIBUTES=~0UL;
constexpr DWORD ERROR_FILE_NOT_FOUND=2,ERROR_PATH_NOT_FOUND=3;
constexpr DWORD ERROR_FILE_EXISTS=80,ERROR_ALREADY_EXISTS=183,FALSE=0;
constexpr DWORD MOVEFILE_REPLACE_EXISTING=1,MOVEFILE_WRITE_THROUGH=8,MAX_PATH=260;

constexpr auto profilePath=L"dir\\bookmarks";
constexpr wchar_t stagingPath[]=L"dir\\stand-in";
constexpr auto initialProfile="schema=1\r\nA\tC:\\A\r\nB\tC:\\B\r\nC\tC:\\C\r\n";
constexpr auto newerProfile="schema=1\r\nD\tC:\\D\r\n";
bool lockBusy=false,lockReparse=false,readFails=false;
DWORD lastError=ERROR_FILE_NOT_FOUND;
std::optional<std::string> profile=initialProfile;
std::optional<std::string> temporary;
enum class DuringFlush { None, ExternalSave, ExternalDelete, ReadFailure };
DuringFlush duringFlush=DuringFlush::None;

struct BY_HANDLE_FILE_INFORMATION { DWORD dwFileAttributes=0; };
HANDLE CreateFileW(const wchar_t* path,DWORD access,DWORD share,void*,
                   DWORD disposition,DWORD flags,void*){
    const std::wstring file=path;
    if(share)return INVALID_HANDLE_VALUE;
    if(file==std::wstring(profilePath)+L".lock"&&!lockBusy&&
       access==(GENERIC_READ|GENERIC_WRITE)&&disposition==OPEN_ALWAYS&&
       flags==FILE_FLAG_OPEN_REPARSE_POINT){
        lockBusy=true;
        return kLockHandle;
    }
    if(file==stagingPath&&temporary&&access==GENERIC_WRITE&&
       disposition==TRUNCATE_EXISTING&&flags==FILE_ATTRIBUTE_NORMAL)
        return kStageHandle;
    return INVALID_HANDLE_VALUE;
}
bool CloseHandle(HANDLE handle){
    if(handle==kLockHandle)lockBusy=false;
    return handle==kLockHandle||handle==kStageHandle;
}
bool GetFileInformationByHandle(HANDLE handle,BY_HANDLE_FILE_INFORMATION* info){
    info->dwFileAttributes=lockReparse?FILE_ATTRIBUTE_REPARSE_POINT:0;
    return handle==kLockHandle;
}
bool CreateDirectoryW(const wchar_t*,void*){return true;}
DWORD GetLastError(){return lastError;}
DWORD GetFileAttributesW(const wchar_t* path){
    const std::wstring file=path;
    if(file==L"dir")return FILE_ATTRIBUTE_DIRECTORY;
    if(file==profilePath&&profile)return FILE_ATTRIBUTE_NORMAL;
    lastError=ERROR_FILE_NOT_FOUND;
    return INVALID_FILE_ATTRIBUTES;
}
bool GetTempFileNameW(const wchar_t* parent,const wchar_t*,DWORD,wchar_t* output){
    if(temporary||std::wstring(parent)!=L"dir")return false;
    std::copy(std::begin(stagingPath),std::end(stagingPath),output);
    temporary.emplace();
    return true;
}
bool WriteFile(HANDLE handle,const char* data,DWORD count,DWORD* written,void*){
    if(handle!=kStageHandle||!temporary)return false;
    temporary->assign(data,count);
    *written=count;
    return true;
}
bool FlushFileBuffers(HANDLE handle){
    if(handle!=kStageHandle||!temporary)return false;
    switch(std::exchange(duringFlush,DuringFlush::None)){
    case DuringFlush::ExternalSave: profile=newerProfile; break;
    case DuringFlush::ExternalDelete: profile.reset(); break;
    case DuringFlush::ReadFailure: readFails=true; break;
    case DuringFlush::None: break;
    }
    return true;
}
bool MoveFileExW(const wchar_t* source,const wchar_t* destination,DWORD flags){
    if(source!=std::wstring(stagingPath)||destination!=std::wstring(profilePath)||
       !temporary||!(flags&MOVEFILE_WRITE_THROUGH))return false;
    if(profile&&!(flags&MOVEFILE_REPLACE_EXISTING)){
        lastError=ERROR_ALREADY_EXISTS;
        return false;
    }
    profile=std::move(temporary);
    temporary.reset();
    return true;
}
bool DeleteFileW(const wchar_t* path){
    if(path!=std::wstring(stagingPath))return false;
    temporary.reset();
    return true;
}

namespace fxfile::bookmarks {
constexpr std::size_t kBookmarkFileMaxBytes=256*1024;
std::wstring directory(){return L"dir";}
std::wstring Store::privatePath(){return profilePath;}
bool readBytes(std::wstring const& path,std::size_t limit,std::vector<unsigned char>& bytes){
    if(path!=profilePath||!profile||readFails||profile->size()>limit)return false;
    bytes.assign(profile->begin(),profile->end());
    return true;
}
bool utf8ToWide(std::string const& input,std::wstring& output){
    output.assign(input.begin(),input.end());
    return true;
}
bool wideToUtf8(std::wstring const& input,std::string& output){
    output.assign(input.begin(),input.end());
    return true;
}
MutationResult Store::add(std::wstring name,std::wstring path) noexcept {
    mItems.push_back({std::move(name),std::move(path)});
    return MutationResult::Applied;
}
#include "bookmark-store-atomic.inc"
#include "bookmark-store-conflict.inc"
}

int main(){
    using namespace fxfile::bookmarks;
    int failures=0;
    auto check=[&](bool pass,const char* description){
        failures+=!pass;
        std::cout<<(pass?"PASS ":"FAIL ")<<description<<'\n';
    };
    for(bool deleteFromOtherWindow:{false,true}){
        profile=initialProfile;
        Store stale,other;
        check(stale.load()&&other.load(),"both loaded same baseline");
        if(deleteFromOtherWindow){
            if(!other.erase(1)||!other.save())return 2;
        }else{
            profile=newerProfile;
        }
        const auto current=profile;
        stale.erase(0);
        check(!stale.save()&&stale.lastSaveConflicted(),"stale write rejected as conflict");
        check(profile==current&&!temporary,
              deleteFromOtherWindow?"stale delete cannot resurrect a removed item":
                                    "stale delete cannot erase a newer item");
    }
    profile.reset();
    Store first,second;
    check(first.load()&&second.load(),"both start before first save");
    check(first.save()&&profile=="schema=1\r\n","first write creates profile");
    check(!second.save()&&second.lastSaveConflicted(),"first write survives a stale new-profile window");
    check(second.load()&&second.save(),"reload allows normal retry");
    profile.reset();
    Store racing;
    if(!racing.load())return 2;
    duringFlush=DuringFlush::ExternalSave;
    check(!racing.save()&&racing.lastSaveConflicted()&&profile==newerProfile&&!temporary,
          "external first publication is preserved");

    profile="schema=1\r\n";
    lockBusy=true;
    check(!second.save()&&!second.lastSaveConflicted()&&lockBusy,"leave another writer's lock held");
    lockBusy=false;
    lockReparse=true;
    check(!second.save()&&!lockBusy,"reparse lock refused and released");
    lockReparse=false;
    check(second.save()&&second.save()&&!lockBusy,"success refreshes the baseline");

    for(const auto change:{DuringFlush::ExternalSave,DuringFlush::ExternalDelete,DuringFlush::ReadFailure}){
        profile=initialProfile;
        Store editing;
        if(!editing.load()||!editing.erase(0))return 2;
        duringFlush=change;
        const bool saved=editing.save();
        const bool preserved=change==DuringFlush::ExternalSave?profile==newerProfile:
            change==DuringFlush::ExternalDelete?!profile:profile==initialProfile;
        check(!saved&&preserved&&!temporary&&!lockBusy&&editing.items().size()==2&&
              editing.items()[0].name==L"B"&&
              editing.lastSaveConflicted()==(change!=DuringFlush::ReadFailure),
              change==DuringFlush::ExternalSave?"external save during flush survives":
              change==DuringFlush::ExternalDelete?"external deletion during flush survives":
                  "unreadable profile during flush remains unchanged");
        readFails=false;
    }
    {
        profile=initialProfile;
        Store reorder,stale,reloaded;
        const auto reordered="schema=1\r\nB\tC:\\B\r\nA\tC:\\A\r\nC\tC:\\C\r\n";
        check(reorder.load()&&stale.load()&&!reorder.moveAdjacent(0,-1)&&
              !reorder.moveAdjacent(2,1)&&!reorder.moveAdjacent(1,0)&&
              !reorder.moveAdjacent(1,2)&&!reorder.moveAdjacent(3,-1)&&profile==initialProfile,
              "invalid offsets and edges leave order unchanged");
        check(reorder.moveAdjacent(0,1)&&reorder.save()&&profile==reordered&&
              reloaded.load()&&reloaded.items()==reorder.items(),
              "reordered names and paths survive reload in the same order");
        check(stale.moveAdjacent(2,-1)&&!stale.save()&&stale.lastSaveConflicted()&&profile==reordered,
              "stale reorder cannot overwrite the new order");
        check(reloaded.moveAdjacent(1,-1)&&reloaded.save()&&profile==initialProfile,
              "exact inverse restores order without changing the format");
    }
    profile=newerProfile;
    Store exported;
    check(exported.add(L"Export",L"C:\\Example")==MutationResult::Applied&&
          exported.saveTo(profilePath)&&profile=="schema=1\r\nExport\tC:\\Example\r\n",
          "explicit saveTo keeps its replacement behavior");
    return failures!=0;
}
