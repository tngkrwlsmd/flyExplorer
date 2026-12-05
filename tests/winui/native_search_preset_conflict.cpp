#include "search_preset_store.h"
#include <iostream>
#include <algorithm>
#include <sstream>
#include <utility>
using DWORD=unsigned long;
using HANDLE=int;
constexpr HANDLE INVALID_HANDLE_VALUE=-1;
constexpr DWORD GENERIC_READ=1,GENERIC_WRITE=2,OPEN_ALWAYS=4,FILE_FLAG_OPEN_REPARSE_POINT=8;
struct BY_HANDLE_FILE_INFORMATION { DWORD dwFileAttributes=0; };
bool lockBusy=false,lockReparse=false,profileExists=true,arriveDuringFlush=false;
bool tempOwned=false,flushFails=false,readDenied=false;
int existingDuringFlush=0;
std::string temp;
DWORD lastError=2;
constexpr DWORD CREATE_NEW=32,FILE_ATTRIBUTE_NORMAL=128,FALSE=0;
constexpr DWORD MOVEFILE_REPLACE_EXISTING=1,MOVEFILE_WRITE_THROUGH=8,ERROR_FILE_EXISTS=80;
bool DeleteFileW(const wchar_t*){tempOwned=false;lastError=2;return true;}
unsigned GetCurrentProcessId(){return 123;}
unsigned GetTickCount64(){return 456;}
bool WriteFile(HANDLE h,const char* p,DWORD n,DWORD* out,void*){
 if(h!=2||!tempOwned)return false;
 temp.assign(p,n);*out=n;return true;
}
bool FlushFileBuffers(HANDLE);
bool MoveFileExW(const wchar_t*,const wchar_t*,DWORD);
HANDLE CreateFileW(const wchar_t*,DWORD access,DWORD share,void*,DWORD disposition,DWORD flags,void*){
 if(disposition==CREATE_NEW){if(tempOwned)return INVALID_HANDLE_VALUE;tempOwned=true;return 2;}
 if(lockBusy||share||access!=(GENERIC_READ|GENERIC_WRITE)||disposition!=OPEN_ALWAYS||
    flags!=FILE_FLAG_OPEN_REPARSE_POINT)return INVALID_HANDLE_VALUE;
 lockBusy=true; return 1;
}
bool CloseHandle(HANDLE h){if(h==1)lockBusy=false;return true;}
bool GetFileInformationByHandle(HANDLE,BY_HANDLE_FILE_INFORMATION* info){
 info->dwFileAttributes=lockReparse?1024:0;return true;
}
constexpr DWORD FILE_ATTRIBUTE_DIRECTORY=16,FILE_ATTRIBUTE_REPARSE_POINT=1024;
constexpr DWORD INVALID_FILE_ATTRIBUTES=~0UL;
constexpr DWORD ERROR_FILE_NOT_FOUND=2,ERROR_PATH_NOT_FOUND=3,ERROR_ALREADY_EXISTS=183;
bool CreateDirectoryW(const wchar_t*,void*){return true;}
DWORD GetLastError(){return lastError;}
DWORD GetFileAttributesW(const wchar_t* p){return std::wstring(p)==L"dir"?FILE_ATTRIBUTE_DIRECTORY:!profileExists?(lastError=ERROR_FILE_NOT_FOUND,INVALID_FILE_ATTRIBUTES):0;}
namespace fxfile::searchpresets {
std::wstring directory(){return L"dir";}
std::wstring Store::privatePath(){return L"dummy";}
std::vector<Preset> disk;
bool Store::loadFrom(std::wstring const&) noexcept {if(readDenied)return false;mItems=disk; mPersistedItems.reset(); return true;}
bool toUtf8(std::wstring const& text,std::string& utf8){utf8.assign(text.begin(),text.end());return true;}
MutationResult Store::add(Preset p) noexcept{mItems.push_back(std::move(p));return MutationResult::Applied;}
#include "search-preset-atomic.inc"
bool Store::erase(std::size_t index) noexcept {if(index>=mItems.size())return false; mItems.erase(mItems.begin()+index);return true;}
#include "search-preset-conflict.inc"
}
bool FlushFileBuffers(HANDLE){
 using fxfile::searchpresets::disk;
 if(arriveDuringFlush){
  arriveDuringFlush=false;profileExists=true;
  fxfile::searchpresets::disk={{L"external",L"first-writer"}};
 }
 if(existingDuringFlush==1)disk={{L"outside",L"concurrent"}};
 if(existingDuringFlush==2){profileExists=false;disk.clear();}
 if(existingDuringFlush==3)readDenied=true;
 existingDuringFlush=0;
 return !flushFails;
}
bool MoveFileExW(const wchar_t*,const wchar_t*,DWORD flags){
 if(!tempOwned||!(flags&MOVEFILE_WRITE_THROUGH))return false;
 if(profileExists&&!(flags&MOVEFILE_REPLACE_EXISTING)){lastError=ERROR_ALREADY_EXISTS;return false;}
 std::vector<fxfile::searchpresets::Preset> output;
 std::istringstream input(temp);
 std::string row;
 std::getline(input,row);
 while(std::getline(input,row)){
  std::istringstream fields(row);
  std::string name,term;std::getline(fields,name,'\t');std::getline(fields,term,'\t');
  output.push_back({std::wstring(name.begin(),name.end()),std::wstring(term.begin(),term.end())});
 }
 fxfile::searchpresets::disk=std::move(output);
 profileExists=true;tempOwned=false;return true;
}
int main(){
using namespace fxfile::searchpresets;
int n=0;
auto check=[&](bool ok,const char* name){n+=!ok;std::cout<<(ok?"PASS ":"FAIL ")<<name<<"\n";};
for(int i=0;i<2;++i){
 disk={{L"A",L"C:\\A"},{L"B",L"C:\\B"},{L"C",L"C:\\C"}};
 Store stale,other;check(stale.load()&&other.load(),"both loaded same baseline");
 if(i==0){other.erase(1);other.save();}else{disk[0].term=L"newer same-name edit";}
 stale.erase(0);check(!stale.save()&&stale.lastSaveConflicted(),"stale write rejected as conflict");
 bool correct=i==0?std::none_of(disk.begin(),disk.end(),[](const Preset& v){return v.name==L"B";}):
   std::any_of(disk.begin(),disk.end(),[](const Preset& v){return v.name==L"A"&&v.term==L"newer same-name edit";});
 check(correct,i==0?"stale delete must not resurrect a removed item":"stale delete must not erase a newer same-name edit");
}
profileExists=false;disk.clear();
 Store first,second;
 check(first.load()&&second.load(),"both start before the first save");
 check(first.save()&&profileExists,"first write creates profile");
 check(!second.save()&&second.lastSaveConflicted(),"first write is not overwritten by a stale new-profile window");
 check(second.load()&&second.save(),"reloading allows a normal retry");
 lockBusy=true;
 check(!second.save()&&!second.lastSaveConflicted(),"another writer holding the lock causes nonblocking refusal");
 lockBusy=false; lockReparse=true;
 check(!second.save()&&!lockBusy,"reparse lock cannot be used");
 lockReparse=false;
 check(second.save()&&second.save()&&!lockBusy,"success refreshes the baseline and releases the lock");
 profileExists=false;disk.clear();
 Store racing;
 check(racing.load()&&racing.add({L"draft",L"typed"})==MutationResult::Applied,"new profile draft");
 arriveDuringFlush=true;
 check(!racing.save()&&racing.lastSaveConflicted(),"first publish reports file arriving during flush");
 check(disk.size()==1&&disk[0].term==L"first-writer"&&!tempOwned&&!lockBusy,
       "competing file survives and only owned temporary file cleaned");
 check(racing.items().size()==1&&racing.items()[0].term==L"typed",
       "conflict retains in-memory draft");
 check(racing.load()&&racing.save()&&!racing.lastSaveConflicted(),"explicit reload and save recover");
 profileExists=false;disk.clear();
 Store refused;flushFails=true;
 check(refused.load()&&!refused.save()&&!refused.lastSaveConflicted()&&!tempOwned&&!profileExists,
       "ordinary flush failure is not mislabeled as a conflict");
 flushFails=false;
 check(refused.save()&&profileExists,"later successful first save is possible");
 for(int mode=1;mode<=3;++mode){
  profileExists=true;disk={{L"profile",L"original"}};
  Store editing;
  if(!editing.load()||editing.add({L"draft",L"typed"})!=MutationResult::Applied)return 2;
  existingDuringFlush=mode;
  const bool saved=editing.save();
  const bool untouched=mode==1?disk.size()==1&&disk[0].term==L"concurrent":
     mode==2?!profileExists&&disk.empty():
     disk.size()==1&&disk[0].term==L"original";
  check(!saved&&untouched&&!tempOwned&&!lockBusy&&editing.items().size()==2&&
        editing.lastSaveConflicted()==(mode!=3),
        mode==1?"external replacement during flush preserved":
        mode==2?"external deletion during flush preserved":"unreadable profile during flush preserved");
  readDenied=false;
 }
 Store exportFile;
 check(exportFile.add({L"export",L"replacement"})==MutationResult::Applied&&
       exportFile.saveTo(L"export-path")&&disk.size()==1&&disk[0].term==L"replacement",
       "explicit export still replaces its destination");
 return n!=0;
}
