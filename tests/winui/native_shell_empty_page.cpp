// Builds the production enumeratePage function against synthetic Shell APIs.
#include <atomic>
#include <cstdlib>
#include <iostream>
#include <new>
#include <string>
#include <utility>
#include <vector>
using HRESULT=int;
using DWORD=unsigned;
using ULONG=unsigned;
using SFGAOF=unsigned;
using PCIDLIST_ABSOLUTE=int*;
using PIDLIST_ABSOLUTE=int*;
using PIDLIST_RELATIVE=int*;
using PCUITEMID_CHILD=int*;
constexpr int S_OK=0,S_FALSE=1,E_INVALIDARG=-1,E_FAIL=-2,E_OUTOFMEMORY=-3,ERROR_CANCELLED=4;
constexpr unsigned SFGAO_FOLDER=1,SFGAO_FILESYSTEM=2,SFGAO_HIDDEN=4;
constexpr int SIGDN_DESKTOPABSOLUTEPARSING=0,SIGDN_NORMALDISPLAY=1;
constexpr int HRESULT_FROM_WIN32(int x){return -x;}
bool FAILED(int hr){return hr<0;}
void CoTaskMemFree(int*){}
int* ILCombine(int*,int* path){return path;}
struct Location{
 int* p=nullptr;
 explicit Location(int* value=nullptr):p(value){}
 bool valid()const{return p!=nullptr;}
 void reset(int* value){p=value;}
 int* get()const{return p;}
};
struct Item{Location id;unsigned attributes{};std::wstring label,parsingName;};
struct Snapshot{
 Location folder;
 std::wstring parsingName,displayName;
 std::vector<Item> children;
 bool truncated{};
 std::size_t baseOffset{},nextOffset{};
};
std::wstring nameOf(int* id,int){return std::to_wstring(*id);}
struct Folder{HRESULT GetAttributesOf(unsigned,int**,unsigned*){return S_OK;}};
struct FolderRef{Folder* p=nullptr;};
Folder root;
HRESULT bindFolder(int*,Folder** out){*out=&root;return S_OK;}
struct Iterator {
 int pos=0;std::vector<int> ids{1,2,3};
 HRESULT Next(unsigned,int** raw,unsigned* fetched){
  if(pos==static_cast<int>(ids.size())){*fetched=0;return S_FALSE;}
  *raw=&ids[pos++];*fetched=1;return S_OK;
 }
} fake;
struct EnumRef{Iterator* p=nullptr;};
bool emptyFolder=false;int openError=S_OK;
HRESULT openEnumeration(Folder*,void*,DWORD,Iterator** out){
 fake.pos=0;*out=emptyFolder?nullptr:&fake;return openError;
}
#include "enumerate-page.inc"
int main(){
 int rootId=100,fail=0;
 auto check=[&](bool ok,char const* label){
  fail+=!ok;std::cout<<(ok?"PASS ":"FAIL ")<<label<<'\n';
 };
 Snapshot page;
 emptyFolder=true;
 check(enumeratePage(&rootId,page,0,0,3,nullptr)==S_OK&&page.children.empty()&&!page.truncated&&page.nextOffset==0,
       "empty folder at zero");
 check(enumeratePage(&rootId,page,0,2,3,nullptr)==S_OK&&page.children.empty()&&!page.truncated&&page.baseOffset==2&&page.nextOffset==2,
       "empty folder after requesting a nonzero offset");
 emptyFolder=false;
 check(enumeratePage(&rootId,page,0,1,4,nullptr)==S_OK&&page.children.size()==2&&page.children[0].label==L"2"&&page.nextOffset==3,
       "normal page still skips previous rows");
 check(enumeratePage(&rootId,page,0,5,4,nullptr)==S_OK&&page.children.empty()&&page.nextOffset==5,
       "folder that became shorter returns an empty page");
 std::atomic_bool cancel{true};
 check(enumeratePage(&rootId,page,0,2,3,&cancel)==HRESULT_FROM_WIN32(ERROR_CANCELLED)&&page.nextOffset==5,
       "pre-cancel leaves previous output untouched");
 openError=E_FAIL;
 check(enumeratePage(&rootId,page,0,2,3,nullptr)==E_FAIL&&page.nextOffset==5,
       "open failure leaves previous output untouched");
 return fail?1:0;
}
