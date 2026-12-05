#include <iostream>
#include <string>
#include <vector>

using hstring=std::wstring;
struct ComboBoxItem {
    hstring name;
    void Content(hstring value){name=value;}
};
hstring box_value(hstring value){return value;}
struct TextBox {
    hstring value;
    void Text(hstring text){value=text;}
};
struct ComboBox {
    struct Rows {
        std::vector<hstring>& values;
        void Clear(){values.clear();}
        void Append(ComboBoxItem const& item){values.push_back(item.name);}
    };
    int selected=0;
    std::vector<hstring> rows{L"old row"};
    Rows Items(){return {rows};}
    void SelectedIndex(int index){selected=index;}
    int SelectedItem()const{return selected+1;}
};
struct MainWindow {
    bool mClosing=false,mPopulatingSearchPresets=false,mSearchPresetStoreLoaded=false;
    struct Store {
        struct Preset {hstring name;};
        bool readable=false;
        int reads=0;
        std::vector<Preset> records{{L"old row"}};
        bool load(){
            ++reads;
            if(!readable)return false;
            records={{L"recovered row"}};
            return true;
        }
        auto const& items()const{return records;}
    } mSearchPresets;
    struct RowRef { int id=0; RowRef& operator=(decltype(nullptr)){id=0;return *this;} RowRef& operator=(int value){id=value;return *this;} } mSearchPresetAppliedRow;
    TextBox name{L"my draft"},status;
    ComboBox box;
    TextBox& SearchPresetNameBox(){return name;}
    TextBox& StatusText(){return status;}
    ComboBox& SearchPresetBox(){return box;}
    bool EnsureSearchPresetStoreWritable();
#include "draft-decl.inc"
};

#include "draft-recovery.inc"

int main(){
    int count=0;
    auto check=[&](bool pass,char const* name){
        std::cout<<(pass?"PASS ":"FAIL ")<<name<<'\n';count+=!pass;
    };
    MainWindow w;
    check(!w.EnsureSearchPresetStoreWritable()&&w.name.value==L"my draft"&&
          w.box.rows==std::vector<hstring>{L"old row"}&&
          !w.mSearchPresetStoreLoaded,"failed reread leaves draft and rows untouched");
    w.mSearchPresets.readable=true;
    const bool canWrite=w.EnsureSearchPresetStoreWritable();
    check(!canWrite&&w.mSearchPresetStoreLoaded&&w.name.value==L"my draft",
          "first recovered attempt preserves draft but never writes");
    check(w.box.selected==-1&&w.box.rows==std::vector<hstring>{L"recovered row"}&&
          !w.mPopulatingSearchPresets,"reload replaces rows without carrying stale selection");
    check(w.EnsureSearchPresetStoreWritable()&&w.mSearchPresets.reads==2&&
          w.name.value==L"my draft","explicit retry uses the draft on the refreshed store");
    w.RefreshSearchPresetManager(0);
    check(w.box.selected==0&&w.name.value==L"recovered row"&&w.mSearchPresetAppliedRow.id==1,"normal selected refresh replaces name and records current row");
    w.RefreshSearchPresetManager(-1);
    check(w.box.selected==-1&&w.name.value.empty()&&w.mSearchPresetAppliedRow.id==0,"ordinary reset clears name and recorded row");
    return count?1:0;
}
