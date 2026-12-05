#include "filter_rule_store.h"
#include <iostream>
#include <algorithm>
using DWORD=unsigned long;
using HANDLE=int;
constexpr HANDLE INVALID_HANDLE_VALUE=-1;
constexpr DWORD GENERIC_READ=1,GENERIC_WRITE=2,OPEN_ALWAYS=4,FILE_FLAG_OPEN_REPARSE_POINT=8;
struct BY_HANDLE_FILE_INFORMATION { DWORD dwFileAttributes=0; };
bool lockBusy=false,lockReparse=false,profileExists=true;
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
namespace fxfile::filterrules {
std::wstring directory(){return L"dir";}
std::wstring Store::privatePath(){return L"dummy";}
std::vector<Rule> disk;
bool readFail=false, replaceFail=false, competingCreate=false;
bool Store::loadFrom(std::wstring const&) noexcept {if(readFail)return false; mItems=disk; return true;}
bool Store::saveTo(std::wstring const& p) const noexcept {
#ifdef FILTER_CONFLICT
 return writeTo(p,true);
#else
 (void)p; disk=mItems; profileExists=true; return true;
#endif
}
#ifdef FILTER_CONFLICT
bool Store::writeTo(std::wstring const&,bool replace) const noexcept {
 if(competingCreate){profileExists=true; disk={{L"External",L"owned*"}}; competingCreate=false;}
 if(replaceFail||(!replace&&profileExists))return false;
 disk=mItems; profileExists=true; return true;
}
#endif
bool Store::erase(std::size_t index) noexcept {if(index>=mItems.size())return false; mItems.erase(mItems.begin()+index);return true;}
#include "filter-store-load-save.inc"
}
int main(){
 using namespace fxfile::filterrules;
 int failures=0;
 auto check=[&](bool ok,const char* name){failures+=!ok;std::cout<<(ok?"PASS ":"FAIL ")<<name<<"\n";};
 disk={{L"A",L"*.txt"},{L"B",L"*.log"}};
 Store a,b;
 check(a.load()&&b.load(),"read same baseline");
 a.erase(1);
 check(a.save(),"first window deletes rule");
 b.erase(0);
 check(!b.save()&&disk.size()==1&&disk.front().name==L"A","older window cannot resurrect rule");
 check(b.load()&&b.save(),"reload with unchanged rules");
 disk.front().color=3;
 check(!b.save()&&disk.front().color==3,"newer styling on same name survives");
 check(b.load(),"read revised rule");
 lockBusy=true;
 check(!b.save()&&lockBusy,"save fails without taking another lock");
 lockBusy=false; lockReparse=true;
 check(!b.save()&&!lockBusy,"reparse lock refused and released");
 lockReparse=false; readFail=true;
 check(!b.save()&&!lockBusy,"unreadable profile remains intact and lock is released");
 readFail=false;
 replaceFail=true;
 check(!b.save()&&!lockBusy,"failed write releases lock");
 replaceFail=false;
 check(b.save(),"retry baseline unchanged");
 profileExists=false; disk.clear();
 Store c,d;
 check(c.load()&&d.load(),"both observe absence");
 check(c.save(),"first window creates profile");
 check(!d.save(),"second window cannot replace an originally absent profile");
 profileExists=false;
 Store e;
 check(e.load(),"new reader observes absence");
 competingCreate=true;
 check(!e.save()&&disk.front().name==L"External","competing first creation preserved");
 Store f;
 check(!f.save(),"loaded baseline is required");
 return failures!=0;
}
