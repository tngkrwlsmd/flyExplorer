#include "bookmark_store.h"
#include <iostream>
#include <algorithm>
using DWORD=unsigned long;
using HANDLE=int;
constexpr HANDLE INVALID_HANDLE_VALUE=-1;
constexpr DWORD GENERIC_READ=1,GENERIC_WRITE=2,OPEN_ALWAYS=4,FILE_FLAG_OPEN_REPARSE_POINT=8;
struct BY_HANDLE_FILE_INFORMATION { DWORD dwFileAttributes=0; };
bool lockBusy=false,lockReparse=false,profileExists=true,createBeforePublish=false;
HANDLE CreateFileW(const wchar_t*,DWORD access,DWORD share,void*,DWORD disposition,DWORD flags,void*){
 if(lockBusy||share||access!=(GENERIC_READ|GENERIC_WRITE)||disposition!=OPEN_ALWAYS||
    flags!=FILE_FLAG_OPEN_REPARSE_POINT)return INVALID_HANDLE_VALUE;
 lockBusy=true; return 1;
}
bool CloseHandle(HANDLE){lockBusy=false;return true;}
bool GetFileInformationByHandle(HANDLE,BY_HANDLE_FILE_INFORMATION* info){
 info->dwFileAttributes=lockReparse?1024:0;return true;
}
constexpr DWORD FILE_ATTRIBUTE_DIRECTORY=16,FILE_ATTRIBUTE_REPARSE_POINT=1024;
constexpr DWORD INVALID_FILE_ATTRIBUTES=~0UL;
constexpr DWORD ERROR_FILE_NOT_FOUND=2,ERROR_PATH_NOT_FOUND=3,ERROR_ALREADY_EXISTS=183;
bool CreateDirectoryW(const wchar_t*,void*){return true;}
DWORD GetLastError(){return ERROR_FILE_NOT_FOUND;}
DWORD GetFileAttributesW(const wchar_t* p){return std::wstring(p)==L"dir"?FILE_ATTRIBUTE_DIRECTORY:!profileExists?INVALID_FILE_ATTRIBUTES:0;}
namespace fxfile::bookmarks {
std::wstring directory(){return L"dir";}
std::wstring Store::privatePath(){return L"dummy";}
std::vector<Item> disk;
bool Store::loadFrom(std::wstring const&) noexcept {mItems=disk; mPersistedItems.reset(); return true;}
static void createExternalProfile(){
 if(createBeforePublish){createBeforePublish=false;profileExists=true;disk={{L"external",L"C:/external"}};}
}
bool Store::saveToImpl(std::wstring const&,bool replaceExisting) const noexcept {
 createExternalProfile();
 if(profileExists&&!replaceExisting)return false;
 disk=mItems; profileExists=true; return true;
}
bool Store::erase(std::size_t index) noexcept {if(index>=mItems.size())return false; mItems.erase(mItems.begin()+index);return true;}
#include "bookmark-store-conflict.inc"
}
int main(){
using namespace fxfile::bookmarks;
int n=0;
auto check=[&](bool ok,const char* name){n+=!ok;std::cout<<(ok?"PASS ":"FAIL ")<<name<<"\n";};
for(int i=0;i<2;++i){
 disk={{L"A",L"C:\\A"},{L"B",L"C:\\B"},{L"C",L"C:\\C"}};
 Store stale,other;check(stale.load()&&other.load(),"both loaded same baseline");
 if(i==0){other.erase(1);other.save();}else{disk.push_back({L"D",L"C:\\D"});}
 stale.erase(0);check(!stale.save()&&stale.lastSaveConflicted(),"stale write rejected as conflict");
 bool correct=i==0?std::none_of(disk.begin(),disk.end(),[](const Item& v){return v.name==L"B";}):
   std::any_of(disk.begin(),disk.end(),[](const Item& v){return v.name==L"D";});
 check(correct,i==0?"stale delete must not resurrect a removed item":"stale delete must not erase a newer item");
}
profileExists=false;disk.clear();
 Store first,second;
 check(first.load()&&second.load(),"both start before the first save");
 check(first.save()&&profileExists,"first write creates profile");
 check(!second.save()&&second.lastSaveConflicted(),"first write is not overwritten by a stale new-profile window");
 check(second.load()&&second.save(),"reloading allows a normal retry");
 profileExists=false;disk.clear(); Store racing;
 if(!racing.load())return 2;
 createBeforePublish=true;
 check(!racing.save()&&racing.lastSaveConflicted()&&disk.size()==1&&disk[0].name==L"external",
       "an external profile appearing at first publish is preserved");
 profileExists=true;disk.clear();
 lockBusy=true;
 check(!second.save()&&!second.lastSaveConflicted(),"another writer holding the lock causes nonblocking refusal");
 lockBusy=false; lockReparse=true;
 check(!second.save()&&!lockBusy,"reparse lock cannot be used");
 lockReparse=false;
 check(second.save()&&second.save()&&!lockBusy,"success refreshes the baseline and releases the lock");
 return n!=0;
}
