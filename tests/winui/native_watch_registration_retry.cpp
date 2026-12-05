// Execute the production watcher loop without real folders, handles or timers.
#include <algorithm>
#include <cstdint>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

using DWORD=unsigned long;
using ULONGLONG=unsigned long long;
using HANDLE=void*;
constexpr DWORD WAIT_OBJECT_0=0,WAIT_TIMEOUT=258,WAIT_FAILED=0xffffffff,
                INFINITE=0xffffffff;
constexpr bool FALSE=false;
static int handles[3];
static const HANDLE INVALID_HANDLE_VALUE=&handles[0];
constexpr auto kFilesAndFolders=0;
constexpr std::size_t kMaxWatches=2;
struct Desired {std::uint64_t token=0;std::wstring path;};
struct Active {std::uint64_t route,token;std::wstring path;HANDLE handle;};
struct DirectoryWatcher {
 using Callback=std::function<void(std::uint64_t,std::uint64_t)>;
 struct State {
  std::mutex mutex;
  std::map<std::uint64_t,Desired> desired;
  Callback change;
  HANDLE wake=&handles[0];
  bool stopping=false;
 };
 static void run(std::shared_ptr<State>) noexcept;
};
struct Test {
 int scenario=0,tries=0,good=0,waits=0,closes=0,extraWaits=0;
 bool failure=false;
 ULONGLONG now=0;
 std::vector<DWORD> delays;
 std::vector<std::pair<std::uint64_t,std::uint64_t>> changes;
 std::shared_ptr<DirectoryWatcher::State> state;
};
static Test* test=nullptr;
ULONGLONG GetTickCount64(){return test->now;}
HANDLE open(wchar_t const* path,bool,int){
 if(std::wstring(path)==L"bad"){
  ++test->tries;
  if((test->scenario!=0&&test->scenario!=6)||test->tries==1)
   return INVALID_HANDLE_VALUE;
  if(test->scenario==6)test->state->desired[1]={33,L"good"};
  return &handles[1];
 }
 ++test->good;
 return &handles[2];
}
void close(HANDLE){++test->closes;}
bool rearm(HANDLE){return true;}
DWORD WaitForSingleObject(HANDLE,DWORD){++test->extraWaits;return WAIT_TIMEOUT;}
DWORD WaitForMultipleObjects(DWORD count,HANDLE const* list,bool,DWORD delay){
 auto& x=*test;
 x.delays.push_back(delay);
 ++x.waits;
 auto stop=[&](){x.state->stopping=true;return WAIT_OBJECT_0;};
 if(x.waits>7){x.failure=true;return stop();}
 if(x.scenario==0||x.scenario==6){
  if(x.waits==1){
   if(count!=1||delay==INFINITE||!delay){x.failure=true;return stop();}
   x.now+=delay;
   return WAIT_TIMEOUT;
  }
  if(x.waits==2){
   if(count!=2||list[1]!=&handles[1]||delay!=INFINITE){x.failure=true;return stop();}
   return x.scenario==6?WAIT_OBJECT_0:stop();
  }
  if(x.scenario==6&&x.waits==3){
   if(count!=2||list[1]!=&handles[2]||delay!=INFINITE){x.failure=true;return stop();}
   return WAIT_OBJECT_0+1;
  }
  return stop();
 }
 if(x.scenario==1){
  if(count!=2||list[1]!=&handles[2])x.failure=true;
  if(x.waits<=2){x.now+=100;return WAIT_OBJECT_0+1;}
  if(x.waits<=4){
   if(!delay||delay==INFINITE){x.failure=true;return stop();}
   x.now+=delay;
   return WAIT_TIMEOUT;
  }
  return stop();
 }
 if(x.scenario==2&&x.waits==1){
  if(delay==INFINITE)x.failure=true;
  x.state->desired[1]={22,L"good"};
  return WAIT_OBJECT_0;
 }
 if(x.scenario==2&&x.waits==2){
  if(count!=2||list[1]!=&handles[2]||delay!=INFINITE)x.failure=true;
  return WAIT_OBJECT_0+1;
 }
 if(x.scenario==3&&x.waits==1){
  x.state->desired.clear();
  return WAIT_OBJECT_0;
 }
 if(x.scenario==3&&(count!=1||delay!=INFINITE))x.failure=true;
 if(x.scenario==4&&(count!=2||delay!=INFINITE))x.failure=true;
 if(x.scenario==5){
  if(x.waits==1){
   if(!delay||delay==INFINITE){x.failure=true;return stop();}
   x.state->desired[1]={11,L"good"};
   return WAIT_OBJECT_0;
  }
  if(count!=3||delay!=INFINITE)x.failure=true;
 }
 return stop();
}
#include "watch-registration.inc"
int main(){
 int failures=0;
 for(int i=0;i<7;++i){
  Test x;
  x.scenario=i;
  x.state=std::make_shared<DirectoryWatcher::State>();
  x.state->desired[1]={11,i==4?L"good":L"bad"};
  if(i==1)x.state->desired[2]={22,L"good"};
  if(i==5){
   x.state->desired={{2,{22,L"bad"}},{3,{33,L"good"}}};
  }
  x.state->change=[&](auto route,auto token){x.changes.emplace_back(route,token);};
  test=&x;
  DirectoryWatcher::run(x.state);
  using Pair=std::pair<std::uint64_t,std::uint64_t>;
  const auto missed=x.changes.empty();
  bool ok=!x.failure&&!x.extraWaits;
  switch(i){
   case 0:ok=ok&&x.tries==2&&x.closes==1&&x.changes==std::vector<Pair>{{1,11}};break;
   case 1:ok=ok&&x.tries==3&&x.good==1&&x.closes==1&&
       x.changes==std::vector<Pair>{{2,22},{2,22}}&&
       x.delays.size()==5&&x.delays[0]>x.delays[1]&&
       x.delays[1]>x.delays[2]&&x.delays[3]>x.delays[0]&&x.delays[4]>x.delays[3];break;
   case 2:ok=ok&&x.tries==1&&x.good==1&&x.changes==std::vector<Pair>{{1,22}};break;
   case 3:ok=ok&&x.tries==1&&x.closes==0&&missed;break;
   case 4:ok=ok&&x.tries==0&&x.good==1&&x.closes==1&&missed;break;
   case 5:ok=ok&&x.tries==1&&x.good==2&&x.closes==2&&missed;break;
   case 6:ok=ok&&x.tries==2&&x.good==1&&x.closes==2&&
       x.changes==std::vector<Pair>{{1,33}};break;
  }
  failures+=!ok;
  std::cout<<(ok?"PASS ":"FAIL ")<<i<<'\n';
 }
 return failures?1:0;
}
