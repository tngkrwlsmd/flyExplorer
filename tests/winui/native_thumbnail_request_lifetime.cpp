// Run production request validation, cancellation and delivery against controlled queues.
#include "file_detail_controller.h"
#include <functional>
#include <iostream>
#include <stdexcept>
#include <utility>
using fxfile::previewdetail::FileDetailController;

static std::function<void()> worker,posted;
static bool rejectThread=false;

struct TestThread {
 template<class Task> explicit TestThread(Task task){
  if(rejectThread)throw std::runtime_error("synthetic thread refusal");
  worker=std::move(task);
 }
 void detach() const{}
};

static void run(std::function<void()>& queue){
 auto task=std::exchange(queue,{});
 if(task)task();
}
#include "detail-request.inc"

int main(){
 int failures=0;
 for(int k=0;k<8;++k){
  FileDetailController ctl;
  FileDetailController::Request req;
  req.side=0;req.route=11;req.ticket=7;req.tab=2;
  req.paths.resize(1);req.folderHints.resize(1);req.shellParsingNames.resize(1);
  int delivered=0;
  rejectThread=k==7;
  const bool started=ctl.start(std::move(req),
   [&](auto ui){if(k==1)return false;posted=std::move(ui);return true;},
   [&](auto){++delivered;});
  auto owns=[&]{return ctl.inFlight(0,7,11,2,1);};
  bool ok=started==(k!=7)&&owns()==started&&
    !ctl.inFlight(0,8,11,2,1)&&!ctl.inFlight(0,7,12,2,1)&&
    !ctl.inFlight(0,7,11,3,1)&&!ctl.inFlight(0,7,11,2,9)&&
    !ctl.inFlight(1,7,11,2,1)&&!ctl.inFlight(2,7,11,2,1);
  if(k==3)ctl.cancel(0);
  run(worker);
  if(k==2)posted={};
  if(k==4)ctl.cancel(0);
  if(k==5)ctl.prepareForClose();
  if(k==6)ctl.cancel(1);
  const bool deliver=k==0||k==6;
  ok=ok&&owns()==deliver;
  run(posted);
  ok=ok&&!owns()&&delivered==(deliver?1:0);
  failures+=!ok;
  std::cout<<(ok?"PASS ":"FAIL ")<<k<<'\n';
 }
 return failures?1:0;
}
