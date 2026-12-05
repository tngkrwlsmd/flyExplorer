#include "../../../src/base/shell_clipboard_core.h"
#include "../../../src/base/ui_session.h"
#include "../../../src/base/shell_transfer_core.h"
#include <windows.h>
#include <shellapi.h>
#include <shlobj.h>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <vector>
#include <cstdio>
using namespace fxfile;
namespace fs=std::filesystem;
int wmain(int argc,wchar_t**argv){
 setvbuf(stdout,nullptr,_IONBF,0);
 if(argc!=2)return 2;
 fs::path root(argv[1]),left=root/L"왼쪽",right=root/L"오른쪽";
 fs::create_directory(left);fs::create_directory(right);
 int pass=0,fail=0;
 auto check=[&](bool ok,char const*why){
  std::printf("M23_%s %s\n",ok?"PASS":"FAIL",why);
  if(ok)++pass;else ++fail;
 };
 auto first=left/L"한글 파일.txt",second=left/L"두 번째.txt";
 std::ofstream(first,std::ios::binary)<<"first";
 std::ofstream(second,std::ios::binary)<<"second";
 shellclipboard::Payload payload;
 payload.paths={first.native(),second.native()};
 check(shellclipboard::valid(payload),"bounded_korean_paths");
 std::vector<unsigned char> bytes;
 check(shellclipboard::encode(payload,bytes)&&
   bytes.size()>sizeof(DROPFILES)&&
   bytes.size()<=sizeof(DROPFILES)+
     (shelltransfer::kMaxSourcePathUnits+1)*sizeof(wchar_t),
   "real_cf_hdrop_wire_serialization");
 shellclipboard::Payload restored;
 check(shellclipboard::decode(bytes.data(),bytes.size(),restored)&&
   restored.paths==payload.paths&&!restored.move,
   "korean_os_clipboard_wire_roundtrip_in_memory_only");
 auto const* drop=reinterpret_cast<DROPFILES const*>(bytes.data());
 check(drop->fWide&&drop->pFiles==sizeof(DROPFILES),
   "windows_explorer_compatible_utf16_cf_hdrop_layout");
 auto invalid=bytes;
 reinterpret_cast<DROPFILES*>(invalid.data())->fWide=FALSE;
 check(!shellclipboard::decode(invalid.data(),invalid.size(),restored),
   "reject_legacy_ansi_payload");
 invalid=bytes;
 reinterpret_cast<DROPFILES*>(invalid.data())->pFiles=1;
 check(!shellclipboard::decode(invalid.data(),invalid.size(),restored),
   "reject_unaligned_untrusted_offset");
 invalid=bytes;
 invalid.pop_back();
 check(!shellclipboard::decode(invalid.data(),invalid.size(),restored),
   "reject_odd_byte_payload");
 invalid=bytes;
 invalid.resize(invalid.size()-sizeof(wchar_t));
 check(!shellclipboard::decode(invalid.data(),invalid.size(),restored),
   "reject_missing_second_terminal_unicode_null");
 check(!shellclipboard::decode(bytes.data(),sizeof(DROPFILES),restored),
   "reject_missing_terminal_double_null");
 payload.move=true;
 check(shellclipboard::encode(payload,bytes),"requested_cut_can_encode");
 payload.paths.push_back(first.native());
 check(!shellclipboard::encode(payload,bytes),"reject_duplicate_file_paths");
 payload.paths={L"..\\relative.txt"};
 check(!shellclipboard::valid(payload),"reject_relative_file_path");
 payload.paths.clear();
 for(std::size_t i=0;i<64;++i)
  payload.paths.push_back(
    (left/(L"clipboard-"+std::to_wstring(i)+L".txt")).native());
 check(shellclipboard::encode(payload,bytes)&&
       shellclipboard::decode(bytes.data(),bytes.size(),restored)&&
       restored.paths==payload.paths,
       "cf_hdrop_roundtrip_more_than_32_items");
 payload.paths.assign(shelltransfer::kMaxItems+1,first.native());
 check(!shellclipboard::encode(payload,bytes),"reject_over_shared_item_budget");
 payload.paths={first.native(),second.native()};
 check(shellclipboard::encode(payload,bytes),"restore_valid_two_files");
 shelltransfer::Request request;
 request.kind=shelltransfer::Kind::Copy;
 request.sourceParent=left.native();request.destination=right.native();
 request.sources=payload.paths;
 check(shelltransfer::validate(request).error==0,
   "clipboard_files_reuse_strict_native_shell_validation");
 shelltransfer::Progress prog;
 auto done=shelltransfer::execute(request,prog);
 check(done.error==0&&fs::exists(right/first.filename())&&
   fs::exists(right/second.filename()),"actual_owned_korean_two_file_shell_copy");
 prog.cancel=true;
 request.destination=(root/L"다른 폴더").native();
 fs::create_directory(root/L"다른 폴더");
 done=shelltransfer::execute(request,prog);
 check(done.aborted&&done.error==ERROR_CANCELLED&&
   !fs::exists(root/L"다른 폴더"/first.filename()),
   "cancel_before_transfer_preserves_destination");
 // Intentionally NEVER call shellclipboard::write/read in automated
 // tests: the system clipboard belongs to the user, not to the fixture.

 // Private opt-in session is validated against existing test-owned local
 // directories only. Never write/read real user's original profile.
 uisession::Session session{};
 session.split=true;
 session.paths[0]={left.native()};
 session.paths[1]={right.native()};
 session.width=1240;session.height=810;
 session.sort={{2,3}};
 session.selected={{0,0}};
 check(uisession::valid(session),
       "private_session_existing_owned_local_korean_paths");
 check(uisession::save(session),"atomic_private_session_save");
 uisession::Session restoredSession{};
 check(uisession::load(restoredSession)&&
       restoredSession.paths==session.paths&&
       restoredSession.sort==session.sort&&
       restoredSession.width==session.width&&
       restoredSession.height==session.height,
       "korean_session_roundtrip_size_sort_both_panes");
 uisession::Session multi{};
 multi.width=1280;multi.height=820;multi.activeWindow=1;
 uisession::WindowTab window1{};
 window1.split=true;window1.splitPermille=560;window1.activeSide=1;
 window1.panes[0].selected=0;window1.panes[0].sort=1;window1.panes[0].view=3;
 window1.panes[0].nameColumnWidth=176;
 window1.panes[0].showSelectionCheckboxes=true;
 window1.panes[0].compactRows=true;
 window1.panes[0].showFileExtensions=false;
 window1.panes[0].showHiddenItems=true;
 window1.panes[1].showFileExtensions=false;
 window1.panes[0].tabs.push_back({left.native(),{},{right.native()},1,3});
 window1.panes[0].tabs.push_back({right.native(),{left.native()},{},6,4});
 window1.panes[1].tabs.push_back({right.native(),{left.native()},{}});
 auto window2=window1;window2.split=false;window2.activeSide=0;window2.splitPermille=430;
 window2.panes[0].view=2;window2.panes[0].sort=7;
 window2.panes[0].showSelectionCheckboxes=false;
 window2.panes[0].compactRows=false;
 window2.panes[0].showFileExtensions=true;
 window2.panes[0].showHiddenItems=false;
 window2.panes[0].tabs[0].path=right.native();
 window2.panes[0].tabs[0].sort=7;
 window2.panes[0].tabs[0].view=2;
 window2.panes[1].tabs[0].path=left.native();
 multi.windowTabs={window1,window2};
 check(uisession::valid(multi),"v7_multi_window_session_valid");
 check(uisession::save(multi),"v7_multi_window_session_save_v5");
 uisession::Session restoredV5{};
 check(uisession::load(restoredV5)&&restoredV5.windowTabs.size()==2&&
       restoredV5.activeWindow==1&&restoredV5.windowTabs[0].activeSide==1&&
       restoredV5.windowTabs[0].panes[0].view==3&&
       restoredV5.windowTabs[1].split==false&&
       restoredV5.windowTabs[1].panes[0].sort==7&&
       restoredV5.windowTabs[0].panes[0].tabs[0].forward.size()==1,
       "v7_multi_window_session_roundtrip_history_view_sort_split");
 check(restoredV5.windowTabs.size()==2&&
       restoredV5.windowTabs[0].panes[0].showSelectionCheckboxes&&
       restoredV5.windowTabs[0].panes[0].compactRows&&
       !restoredV5.windowTabs[0].panes[0].showFileExtensions&&
       restoredV5.windowTabs[0].panes[0].showHiddenItems&&
       !restoredV5.windowTabs[0].panes[1].showFileExtensions&&
       !restoredV5.windowTabs[1].panes[0].showSelectionCheckboxes&&
       !restoredV5.windowTabs[1].panes[0].compactRows&&
       restoredV5.windowTabs[1].panes[0].showFileExtensions&&
       !restoredV5.windowTabs[1].panes[0].showHiddenItems,
       "f01_v5_flags_distinct_between_window_tabs_and_panes");
 check(restoredV5.windowTabs.size()==2&&
       restoredV5.windowTabs[0].panes[0].tabs.size()==2&&
       restoredV5.windowTabs[0].panes[0].tabs[0].sort==1&&
       restoredV5.windowTabs[0].panes[0].tabs[1].sort==6&&
       restoredV5.windowTabs[1].panes[0].tabs[0].sort==7&&
       restoredV5.windowTabs[1].panes[0].tabs[1].sort==6,
       "v5_preserves_distinct_folder_tab_sorts_across_windows");
 check(restoredV5.windowTabs.size()==2&&
       restoredV5.windowTabs[0].panes[0].tabs.size()==2&&
       restoredV5.windowTabs[0].panes[0].tabs[0].view==3&&
       restoredV5.windowTabs[0].panes[0].tabs[1].view==4&&
       restoredV5.windowTabs[1].panes[0].tabs[0].view==2&&
       restoredV5.windowTabs[1].panes[0].tabs[1].view==4,
       "v5_preserves_folder_tab_views_across_windows");
 auto conflict=multi;
 conflict.windowTabs[0].panes[0].tabs[0].view=6;
 check(!uisession::save(conflict),"reject_v5_selected_view_conflict_before_writing");
 // Reject unknown v5 flags even with a correct checksum.
 std::ifstream saved(uisession::privatePath(),std::ios::binary);
 std::vector<unsigned char> savedBytes{
     std::istreambuf_iterator<char>(saved),std::istreambuf_iterator<char>()};
 saved.close();
 check(savedBytes.size()>64&&savedBytes[8]==5u,
       "f01_private_session_v5_wire_written");
 if(savedBytes.size()>64){
  auto bad=savedBytes;
  // magic=8, v5 common header=20, window header=12, pane fields=16.
  bad[56]|=0x10u;
  std::uint32_t sum=2166136261u;
  for(std::size_t i=0;i<bad.size()-4;++i)sum=(sum^bad[i])*16777619u;
  for(int j=0;j<4;++j)
   bad[bad.size()-4+j]=static_cast<unsigned char>((sum>>(8*j))&255u);
  {
   std::ofstream out(uisession::privatePath(),std::ios::binary|std::ios::trunc);
   out.write(reinterpret_cast<char const*>(bad.data()),
             static_cast<std::streamsize>(bad.size()));
  }
  uisession::Session invalidFlags{};
  check(!uisession::load(invalidFlags),
        "reject_unknown_v5_display_flag_with_valid_checksum");
 }
 // Compose actual legacy wire versions, independent of the current writer.
 for(std::uint32_t version:{2u,3u,4u}){
  std::vector<unsigned char> older{'F','X','S','E','S','S','2','3'};
  auto put32=[&](std::uint32_t n){
   for(int j=0;j<4;++j)older.push_back(
       static_cast<unsigned char>((n>>(8*j))&255u));
  };
  auto putPath=[&](std::wstring const& path){
   put32(static_cast<std::uint32_t>(path.size()));
   auto const* bytes=reinterpret_cast<unsigned char const*>(path.data());
   older.insert(older.end(),bytes,bytes+path.size()*sizeof(wchar_t));
  };
  put32(version);put32(1280);put32(820);put32(0);put32(1);
  put32(1);put32(500);put32(0);
  for(unsigned side=0;side<2;++side){
   put32(side?0:1);put32(side?6:3);put32(side?3:4);put32(176);
   if(version>=3)put32(side?4:11);
   put32(side?1:2);
   for(unsigned tab=0;tab<(side?1u:2u);++tab){
    putPath(side||tab?right.native():left.native());
    if(version==4)put32(side?6:tab?7:3);
    put32(1);putPath(right.native());
    put32(1);putPath(left.native());
   }
  }
  std::uint32_t sum=2166136261u;
  for(unsigned char byte:older)sum=(sum^byte)*16777619u;
  put32(sum);
  {
   std::ofstream out(uisession::privatePath(),std::ios::binary|std::ios::trunc);
   out.write(reinterpret_cast<char const*>(older.data()),
             static_cast<std::streamsize>(older.size()));
  }
  uisession::Session legacy{};
  const bool loaded=uisession::load(legacy)&&legacy.windowTabs.size()==1;
  check(loaded&&legacy.windowTabs[0].panes[0].tabs.size()==2&&
        legacy.windowTabs[0].panes[0].selected==1&&
        legacy.windowTabs[0].panes[0].tabs[0].path==left.native()&&
        legacy.windowTabs[0].panes[1].tabs[0].path==right.native()&&
        legacy.windowTabs[0].panes[0].tabs[0].back==std::vector<std::wstring>{right.native()}&&
        legacy.windowTabs[0].panes[0].tabs[1].forward==std::vector<std::wstring>{left.native()},
        version==2?"legacy_v2_paths_selection_history_preserved":
                   version==3?"legacy_v3_paths_selection_history_preserved":
                              "legacy_v4_paths_selection_history_preserved");
  check(loaded&&legacy.windowTabs[0].panes[0].tabs.size()==2&&
        legacy.windowTabs[0].panes[0].tabs[0].sort==3&&
        legacy.windowTabs[0].panes[0].tabs[1].sort==(version==4?7u:3u)&&
        legacy.windowTabs[0].panes[1].tabs[0].sort==6,
        version==2?"legacy_v2_all_tabs_inherit_pane_sort":
                   version==3?"legacy_v3_all_tabs_inherit_pane_sort":
                              "legacy_v4_keeps_tab_sort");
  check(loaded&&
        legacy.windowTabs[0].panes[0].showSelectionCheckboxes==(version>=3)&&
        legacy.windowTabs[0].panes[0].compactRows==(version>=3)&&
        legacy.windowTabs[0].panes[0].showFileExtensions==(version==2)&&
        legacy.windowTabs[0].panes[0].showHiddenItems==(version>=3)&&
        legacy.windowTabs[0].panes[1].showFileExtensions,
        version==2?"legacy_v2_display_options_default_without_data_loss":
                   version==3?"legacy_v3_display_options_preserved":
                              "legacy_v4_display_options_preserved");
  check(loaded&&legacy.windowTabs[0].panes[0].tabs.size()==2&&
        legacy.windowTabs[0].panes[0].tabs[0].view==4&&
        legacy.windowTabs[0].panes[0].tabs[1].view==4&&
        legacy.windowTabs[0].panes[1].tabs[0].view==3,
        "legacy_v2_to_v4_tabs_inherit_pane_view");
 }
 check(uisession::save(multi),
       "restore_v5_owned_private_profile_after_legacy_tests");

 auto rejectedSession=session;
 rejectedSession.width=10;
 check(!uisession::save(rejectedSession),
       "reject_out_of_bounds_window_without_overwrite");
 rejectedSession=session;
 rejectedSession.paths[0]={L"C:\\outside-m23-do-not-enumerate"};
 check(!uisession::valid(rejectedSession),
       "reject_unowned_or_nonexistent_session_folder");
 rejectedSession=session;
 rejectedSession.paths[0].assign(9,left.native());
 check(!uisession::valid(rejectedSession),
       "reject_more_than_eight_tabs_per_pane");
 rejectedSession=session;
 rejectedSession.sort[0]=99;
 check(!uisession::valid(rejectedSession),
       "reject_unrecognized_saved_sort_mode");
 check(uisession::clear(),
       "delete_only_explicit_private_session_file");
 uisession::Session empty{};
 check(!uisession::load(empty),
       "cleared_session_is_not_implicitly_restored");
 std::printf("M23_NATIVE_SUMMARY %d passed, %d failed.\n",pass,fail);
 return fail?1:0;
}
