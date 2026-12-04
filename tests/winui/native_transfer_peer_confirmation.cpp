// In-memory checks of the real collision confirmation boundary.
#include <cstdint>
#include <iostream>
#include <mutex>
#include <optional>
#include <string>
#include <utility>

namespace fxfile::shelltransfer {
enum class Kind{Copy,Recycle};
enum class Collision{Reject,KeepBoth};
struct Request{Kind kind=Kind::Copy;Collision collision=Collision::Reject;};
}
struct FileOperationController {
#include "transfer-context.inc"
    enum class StartStatus{Busy,StaleConfirmation,Cancelled,Started};
    struct PendingTransfer {
        fxfile::shelltransfer::Request request;
        Context context;
        std::size_t skippedCollisions=0;
        std::uint64_t token=5;
    };
    struct State {
        std::mutex mutex;
        bool closing=false,busy=false;
        std::optional<PendingTransfer> pending;
    } store,*state_=&store;
    using Post=int;
    using TransferCallback=int;
    static bool sameContext(Context const&,Context const&)noexcept;
    static bool sameTransferConfirmationContext(Context const&,Context const&)noexcept;
    StartStatus confirmCollision(bool,std::uint64_t,Context,Post,TransferCallback);
    int launched=0;
    StartStatus launchTransfer(fxfile::shelltransfer::Request request,Context,Post,TransferCallback,std::size_t) {
        if(request.collision!=fxfile::shelltransfer::Collision::KeepBoth)return StartStatus::StaleConfirmation;
        ++launched;return StartStatus::Started;
    }
};
template<class C>void setPeer(C& c,bool bound) {
    if constexpr(requires{c.requirePeerForConfirmation;c.peer;}){
        c.requirePeerForConfirmation=bound;
        c.peer.emplace();
        c.peer->route=9;c.peer->tab=1;c.peer->folder=L"destination";
    }
}
template<class C>void alterPeer(C& c,int key){
    if constexpr(requires{c.peer;}){
        if(key==1||key==5)c.peer->folder=L"new folder";
        if(key==2)++c.peer->route;
        if(key==3)++c.peer->tab;
        if(key==4)c.peer.reset();
    }
}
#include "transfer-confirmation.inc"
int main(){
  using C=FileOperationController;
  using S=C::StartStatus;
  int fails=0;
  for(int i=0;i<8;++i){
    C c;
    C::Context origin;
    origin.windowTabIdentity=1;origin.side=0;origin.tab=2;origin.route=3;origin.visibleFolder=L"source";
    // Synthesized UI context for existing code versus the patched context.
    setPeer(origin,i!=5);
    c.store.pending=C::PendingTransfer{{},origin};
    auto live=origin;
    alterPeer(live,i);
    if(i==6)live.route=4;
    auto status=c.confirmCollision(i!=7,5,live,0,0);
    auto expected=(i==0||i==5)?S::Started:i==7?S::Cancelled:S::StaleConfirmation;
    const bool ok=status==expected&&c.launched==(expected==S::Started?1:0)&&!c.store.pending;
    std::cout<<(ok?"PASS ":"FAIL ")<<i<<'\n';fails+=!ok;
  }
  return fails?1:0;
}
