#include "filter_rule_store.h"
#include <algorithm>
#include <iostream>
#include <sstream>
#include <utility>

using DWORD=unsigned long;
using HANDLE=int;
constexpr HANDLE INVALID_HANDLE_VALUE=-1,kLockHandle=1,kStageHandle=2;
constexpr DWORD GENERIC_READ=1,GENERIC_WRITE=2,OPEN_ALWAYS=4;
constexpr DWORD FILE_FLAG_OPEN_REPARSE_POINT=8,FILE_ATTRIBUTE_DIRECTORY=16;
constexpr DWORD CREATE_NEW=32,FILE_ATTRIBUTE_NORMAL=128;
constexpr DWORD FILE_ATTRIBUTE_REPARSE_POINT=1024,INVALID_FILE_ATTRIBUTES=~0UL;
constexpr DWORD ERROR_FILE_NOT_FOUND=2,ERROR_PATH_NOT_FOUND=3;
constexpr DWORD ERROR_FILE_EXISTS=80,ERROR_ALREADY_EXISTS=183,FALSE=0;
constexpr DWORD MOVEFILE_REPLACE_EXISTING=1,MOVEFILE_WRITE_THROUGH=8;

constexpr auto profilePath=L"dir\\presets";
constexpr auto initialProfile="schema=1\r\nA\t*.txt\r\nB\t*.log\r\n";
constexpr auto newerProfile="schema=2\r\nA\t*.txt\t3\t0\r\n";
constexpr auto externalProfile="schema=1\r\nExternal\towned*\r\n";
bool lockBusy=false,lockReparse=false,readingFails=false,flushFails=false;
DWORD lastError=ERROR_FILE_NOT_FOUND;
std::optional<std::string> profile=initialProfile;
std::optional<std::string> staged;
enum class DuringFlush { None, ExternalSave, ExternalDelete, ReadFailure };
DuringFlush duringFlush=DuringFlush::None;

HANDLE CreateFileW(const wchar_t* path,DWORD access,DWORD share,void*,
                   DWORD disposition,DWORD flags,void*){
    const std::wstring file=path;
    if(share)return INVALID_HANDLE_VALUE;
    if(file==std::wstring(profilePath)+L".lock"&&
       access==(GENERIC_READ|GENERIC_WRITE)&&disposition==OPEN_ALWAYS&&
       flags==FILE_FLAG_OPEN_REPARSE_POINT&&!lockBusy){
        lockBusy=true;
        return kLockHandle;
    }
    if(file.starts_with(std::wstring(profilePath)+L".tmp.")&&
       access==GENERIC_WRITE&&disposition==CREATE_NEW&&
       flags==FILE_ATTRIBUTE_NORMAL&&!staged){
        staged.emplace();
        return kStageHandle;
    }
    return INVALID_HANDLE_VALUE;
}
bool CloseHandle(HANDLE handle){
    if(handle==kLockHandle)lockBusy=false;
    return handle==kLockHandle||handle==kStageHandle;
}
struct BY_HANDLE_FILE_INFORMATION { DWORD dwFileAttributes=0; };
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
DWORD GetCurrentProcessId(){return 1;}
DWORD GetTickCount64(){return 2;}
bool WriteFile(HANDLE handle,const char* bytes,DWORD count,DWORD* used,void*){
    if(handle!=kStageHandle||!staged)return false;
    staged->assign(bytes,count);
    *used=count;
    return true;
}
bool FlushFileBuffers(HANDLE handle){
    if(handle!=kStageHandle||!staged)return false;
    switch(std::exchange(duringFlush,DuringFlush::None)){
    case DuringFlush::ExternalSave: profile=externalProfile; break;
    case DuringFlush::ExternalDelete: profile.reset(); break;
    case DuringFlush::ReadFailure: readingFails=true; break;
    case DuringFlush::None: break;
    }
    return !flushFails;
}
bool MoveFileExW(const wchar_t*,const wchar_t* path,DWORD flags){
    if(!staged||path!=std::wstring(profilePath)||!(flags&MOVEFILE_WRITE_THROUGH))return false;
    if(profile&&!(flags&MOVEFILE_REPLACE_EXISTING)){
        lastError=ERROR_ALREADY_EXISTS;
        return false;
    }
    profile=std::move(staged);
    staged.reset();
    return true;
}
bool DeleteFileW(const wchar_t* path){
    if(!std::wstring(path).starts_with(std::wstring(profilePath)+L".tmp."))return false;
    staged.reset();
    return true;
}

namespace fxfile::filterrules {
std::wstring directory(){return L"dir";}
std::wstring Store::privatePath(){return profilePath;}
bool readBytes(std::wstring const& path,std::vector<unsigned char>& bytes){
    if(path!=profilePath||!profile||readingFails)return false;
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
MutationResult Store::add(std::wstring name,std::wstring masks,int color,int icon) noexcept {
    mItems.push_back({std::move(name),std::move(masks),color,icon});
    return MutationResult::Applied;
}
#include "filter-store-atomic.inc"
#include "filter-store-load-save.inc"
}

int main(){
    using namespace fxfile::filterrules;
    int failures=0;
    auto check=[&](bool ok,const char* description){
        failures+=!ok;
        std::cout<<(ok?"PASS ":"FAIL ")<<description<<'\n';
    };
    Store first,second;
    check(first.load()&&second.load(),"read same baseline");
    first.erase(1);
    check(first.save(),"first window deletes rule");
    second.erase(0);
    check(!second.save()&&second.lastSaveConflicted()&&profile=="schema=1\r\nA\t*.txt\r\n",
          "older window cannot resurrect rule");
    check(second.load()&&second.save(),"reload with unchanged rules");
    profile=newerProfile;
    check(!second.save()&&second.lastSaveConflicted()&&profile==newerProfile,
          "newer styling on same name survives");
    check(second.load(),"read revised rule");
    lockBusy=true;
    check(!second.save()&&lockBusy,"leave another writer's lock held");
    lockBusy=false;
    lockReparse=true;
    check(!second.save()&&!lockBusy,"reparse lock refused and released");
    lockReparse=false;
    readingFails=true;
    check(!second.save()&&!second.lastSaveConflicted()&&!lockBusy&&profile==newerProfile,
          "unreadable profile remains intact and lock is released");
    readingFails=false;
    flushFails=true;
    check(!second.save()&&!second.lastSaveConflicted()&&!lockBusy&&!staged&&profile==newerProfile,
          "ordinary flush failure preserves the profile and removes the staging file");
    flushFails=false;
    check(second.save(),"retry with the same valid baseline");

    profile.reset();
    Store creator,other;
    check(creator.load()&&other.load(),"both observe absence");
    check(creator.save(),"first window creates profile");
    check(!other.save()&&other.lastSaveConflicted(),"second window cannot replace first publication");
    profile.reset();
    Store competing;
    check(competing.load(),"new reader observes absence");
    duringFlush=DuringFlush::ExternalSave;
    check(!competing.save()&&competing.lastSaveConflicted()&&profile==externalProfile&&!staged,
          "competing first publication is preserved");

    Store unopened;
    check(!unopened.save(),"loaded baseline is required");
    for(const auto change:{DuringFlush::ExternalSave,DuringFlush::ExternalDelete,DuringFlush::ReadFailure}){
        profile=initialProfile;
        Store editing;
        if(!editing.load()||!editing.erase(0))return 2;
        duringFlush=change;
        const bool saved=editing.save();
        const bool preserved=change==DuringFlush::ExternalSave?profile==externalProfile:
            change==DuringFlush::ExternalDelete?!profile:profile==initialProfile;
        check(!saved&&preserved&&!staged&&!lockBusy&&editing.items().size()==1&&
              editing.items()[0].name==L"B"&&
              editing.lastSaveConflicted()==(change!=DuringFlush::ReadFailure),
              change==DuringFlush::ExternalSave?"external save during flush survives":
              change==DuringFlush::ExternalDelete?"external deletion during flush survives":
                  "unreadable profile during flush remains unchanged");
        readingFails=false;
    }
    profile=externalProfile;
    Store exported;
    check(exported.add(L"Export",L"*.txt")==MutationResult::Applied&&
          exported.saveTo(profilePath)&&profile=="schema=1\r\nExport\t*.txt\r\n",
          "explicit saveTo keeps its replacement behavior");
    return failures!=0;
}
