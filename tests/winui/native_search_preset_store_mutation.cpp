// Real window mutation handlers, with simulated access recovery and no disk I/O.
#include <functional>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

using hstring=std::wstring;
auto box_value(hstring const& s){return s;}
struct ComboBoxItem{void Content(hstring const&){}};
using IInspectable=int;
using RoutedEventArgs=int;
namespace fxfile::searchpresets {
enum class MutationResult{Applied,Duplicate,Full,Invalid};
struct Preset{std::wstring name;};
}
namespace fxfile::preview {
enum class SearchQueryValidation{Valid,Invalid};
SearchQueryValidation validateSearchQuery(fxfile::searchpresets::Preset const& p){
    return p.name.empty()?SearchQueryValidation::Invalid:SearchQueryValidation::Valid;
}
}
auto queryFromPreset(fxfile::searchpresets::Preset const& p){return p;}

struct MainWindow {
    using Preset=fxfile::searchpresets::Preset;
    using Result=fxfile::searchpresets::MutationResult;
    struct Disk {bool readable=false;int writes=0;std::vector<Preset> items{{L"existing"}};} disk;
    struct Store {
        Disk* disk;
        std::vector<Preset> values;
        bool load(){if(!disk->readable)return false;values=disk->items;return true;}
        bool lastSaveConflicted() const { return false; }
        bool save(){if(!disk->readable)return false;++disk->writes;disk->items=values;return true;}
        auto const& items()const{return values;}
        Result add(Preset p){values.push_back(std::move(p));return Result::Applied;}
        Result update(std::size_t i,Preset p){
            if(i>=values.size())return Result::Invalid;
            values[i]=std::move(p);return Result::Applied;
        }
        bool erase(std::size_t i){
            if(i>=values.size())return false;
            values.erase(values.begin()+i);return true;
        }
    } mSearchPresets{&disk};
    struct Box{
        int index=-1;
        std::wstring text;
        void Text(hstring const& value){text=value;}
        void SelectedIndex(int i){index=i;}
        struct RowCollection {
            void Clear(){}
            void Append(ComboBoxItem){}
        };
        RowCollection Items(){return {};}
        int SelectedIndex()const{return index;}
        int SelectedItem()const{return index+1;}
    } box,status;
    struct RowRef {int id=0;
        RowRef& operator=(decltype(nullptr)){id=0;return *this;}
        RowRef& operator=(int next){id=next;return *this;}
        explicit operator bool()const{return id!=0;}
        friend bool operator!=(int live,RowRef const& stored){return live!=stored.id;}
    } mSearchPresetAppliedRow;
    bool mClosing=false,mPopulatingSearchPresets=false,mSearchPresetStoreLoaded=false;
    bool EnsureSearchPresetStoreWritable();
    void InitializeSearchPresets();
    void OnSaveSearchPreset(IInspectable const&,RoutedEventArgs const&);
    void OnDeleteSearchPreset(IInspectable const&,RoutedEventArgs const&);
    Box& SearchPresetBox(){return box;}
    Box& StatusText(){return status;}
    Box& SearchPresetNameBox(){return box;}
    Preset SearchPresetFromUi(){return {box.text};}
    void RefreshSearchPresetManager(int index,bool preserveNameDraft=false);
};

#include "search-preset-mutations.inc"

int main(){
    int failures=0;
    for(int i=0;i<11;++i){
        MainWindow w;
        if(i==3||i==4||i>=7)w.disk.readable=true;
        if(i==8||i>=9)w.disk.items.push_back({L"survivor"});
        w.InitializeSearchPresets();
        if(i!=2)w.disk.readable=true;
        if(i==5)w.mClosing=true;
        if(i==6)w.mPopulatingSearchPresets=true;
        if(i==3||i==4||i==8){
            w.box.index=0; // Explicit operator selection.
            w.mSearchPresetAppliedRow=w.box.SelectedItem();
        }
        if(i>=9){
            w.mSearchPresetAppliedRow=1; // The editor still contains the first row.
            w.box.index=i==9?1:-1;
            w.box.text=L"edited";
        }
        if(i<7)w.box.text=L"new";
        if(i==1||i==4||i==8)w.OnDeleteSearchPreset(0,0);else w.OnSaveSearchPreset(0,0);
        const auto& disk=w.disk;
        const auto unchanged=disk.writes==0&&disk.items.size()==1&&disk.items[0].name==L"existing";
        bool ok=false;
        if(i==0||i==1){
            ok=unchanged&&w.mSearchPresets.items().size()==1&&w.box.index==-1&&w.box.text==L"new";
            if(i==0){
                // Retry uses the draft retained by the recovered store refresh.
                w.OnSaveSearchPreset(0,0);
                ok=ok&&disk.writes==1&&disk.items.size()==2&&disk.items[0].name==L"existing"&&disk.items[1].name==L"new";
            }
        }else if(i==3)ok=disk.writes==1&&disk.items.size()==1&&disk.items[0].name==L"new";
        else if(i==4)ok=disk.writes==1&&disk.items.empty();
        else if(i==7)ok=unchanged&&w.box.index==-1&&w.box.text.empty();
        else if(i==8){
            ok=disk.writes==1&&disk.items.size()==1&&disk.items[0].name==L"survivor"&&
                w.box.index==-1&&w.box.text.empty();
            w.OnSaveSearchPreset(0,0);
            ok=ok&&disk.writes==1;
        }
        else if(i>=9)ok=disk.writes==0&&disk.items.size()==2&&
            disk.items[0].name==L"existing"&&disk.items[1].name==L"survivor"&&
            w.box.text==L"edited";
        else ok=unchanged&&w.mSearchPresets.items().empty();
        std::cout<<(ok?"PASS ":"FAIL ")<<i<<'\n';failures+=!ok;
    }
    return failures?1:0;
}
