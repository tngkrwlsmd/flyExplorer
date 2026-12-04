// Test the actual UI handlers with an in-memory queue and no profile writes.
#include <functional>
#include <iostream>
#include <string>
#include <utility>

using IInspectable=int;
using RoutedEventArgs=int;
namespace fxfile::previewprefs {
struct PreferencesCoordinator {
    using UiTask=std::function<void()>;
    bool canStart=true,profileWritable=true;
    bool canPersist()const{return profileWritable;}
    int saves=0;
    UiTask reportFailure;
    bool setFocusShortcuts(int a,int b){return a!=b;}
    template<typename Post>
    bool persist(Post post,UiTask failure){
        ++saves;
        if(!canStart)return false;
        reportFailure=[post,failure=std::move(failure)]{post(failure);};
        return true;
    }
};
}

struct MainWindow {
    bool mClosing=false;
    fxfile::previewprefs::PreferencesCoordinator mPreferencesCoordinator;
    std::function<void()> queued;
    struct Weak {
        MainWindow* value;
        MainWindow* get()const{return value;}
    };
    Weak get_weak(){return {this};}
    struct Queue {
        std::function<void()>* slot;
        bool TryEnqueue(std::function<void()> task)const{*slot=std::move(task);return true;}
    };
    Queue DispatcherQueue(){return {&queued};}
    struct Control {
        int index=0;
        std::wstring text=L"previous";
        int SelectedIndex()const{return index;}
        void SelectedIndex(int i){index=i;}
        void Text(wchar_t const* value){text=value;}
    };
    Control status,address,search;
    Control& AddressShortcutBox(){return address;}
    Control& SearchShortcutBox(){return search;}
    Control& StatusText(){return status;}
    void OnApplyShortcuts(IInspectable const&,RoutedEventArgs const&);
    void OnResetShortcuts(IInspectable const&,RoutedEventArgs const&);
    void PersistPreferences();
};

#include "shortcut-persistence-notice.inc"

int main(){
    int failures=0;
    for(int i=0;i<9;++i){
        MainWindow w;
        w.address.index=1;
        w.search.index=i==3?1:2;
        if(i==1||i==2)w.mPreferencesCoordinator.canStart=false;
        if(i==5||i==7)w.mClosing=true;
        if(i==8)w.mPreferencesCoordinator.profileWritable=false;
        if(i==2||i==7)w.OnResetShortcuts(0,0);else w.OnApplyShortcuts(0,0);
        if(i==4||i==6){
            w.mPreferencesCoordinator.reportFailure();
            w.mClosing=(i==6);
            w.queued();
        }
        const auto& text=w.status.text;
        bool ok=false;
        switch(i){
        case 0:ok=w.mPreferencesCoordinator.saves==1&&text.find(L"저장했습니다")==text.npos&&text.find(L"적용")!=text.npos;break;
        case 1:case 2:ok=w.mPreferencesCoordinator.saves==1&&text.find(L"시작할 수 없")!=text.npos;break;
        case 3:ok=w.mPreferencesCoordinator.saves==0&&text.find(L"서로 다른")!=text.npos;break;
        case 4:ok=text.find(L"저장하지 못")!=text.npos;break;
        case 5:case 7:ok=w.mPreferencesCoordinator.saves==0&&text==L"previous";break;
        case 8:ok=w.mPreferencesCoordinator.saves==0&&text.find(L"다시 시작")!=text.npos;break;
        case 6:ok=text.find(L"저장하지 못")==text.npos;break;
        }
        std::cout<<(ok?"PASS ":"FAIL ")<<i<<'\n';
        failures+=!ok;
    }
    return failures?1:0;
}
