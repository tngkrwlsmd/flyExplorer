#include "search_preset_store.h"
#include <algorithm>
#include <cwctype>
#include <iostream>
#include <sstream>
#include <utility>
auto CompareStringOrdinal(wchar_t const* a,int na,wchar_t const* b,int nb,bool){
 if(na!=nb)return 0;
 for(int i=0;i<na;++i)if(std::towlower(a[i])!=std::towlower(b[i]))return 0;
 return 2;
}
constexpr int CSTR_EQUAL=2;
constexpr bool TRUE=true;
std::string bytes;
bool available=true;
namespace fxfile::searchpresets {
namespace {
bool fromUtf8(std::string const& in,std::wstring& out) {
 out.assign(in.begin(),in.end());return true; // Fixtures deliberately use ASCII.
}
bool readBytes(std::wstring const&,std::vector<unsigned char>& out) {
 if(!available)return false;
 out.assign(bytes.begin(),bytes.end());return true;
}
#include "preset-helpers.inc"
}
#include "preset-operations.inc"
}
int main(){
 using namespace fxfile::searchpresets;
 int failures=0;
 auto run=[&](const char* name,std::string input,bool success,
              std::wstring finalName){
  Store store;Preset p;p.name=L"existing";
  const bool seeded=store.add(p)==MutationResult::Applied;
  bytes=std::move(input);
  const bool loaded=store.loadFrom(L"owned");
  const bool pass=seeded&&loaded==success&&
      (finalName.empty()?store.items().empty():
       (store.items().size()==1&&store.items()[0].name==finalName));
  std::cout<<(pass?"PASS ":"FAIL ")<<name<<'\n';failures+=!pass;
 };
 std::string row="preset\tterm\t\t0\ttxt\t0\t0\t0\t0\t\t\t\t2026-01-01";
 run("truncated valid-looking row","schema=4\n"+row.substr(0,row.size()-1),false,L"existing");
 run("complete LF","schema=4\n"+row+"\n",true,L"preset");
 run("complete CRLF","schema=4\r\n"+row+"\r\n",true,L"preset");
 run("complete legacy LF","schema=1\npreset\tterm\ttxt\t0\t0\t0\t\t\t\t\n",true,L"preset");
 run("unterminated header","schema=4",false,L"existing");
 run("legitimate empty list","schema=4\n",true,L"");
 available=false;
 run("read failure preserves list","schema=4\n"+row+"\n",false,L"existing");
 return failures?1:0;
}
