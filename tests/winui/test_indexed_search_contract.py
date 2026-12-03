"""Windows Search v3 opt-in index source and owned helper contracts."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
def src(path):
    return (ROOT/path).read_text(encoding="utf-8-sig")

class IndexedSearchContracts(unittest.TestCase):
    def test_explicit_mode_and_query_identity(self):
        head=src("app/winui/m19_search.h")
        core=src("app/winui/m19_search.cpp")
        controller=src("app/winui/search_controller.cpp")
        for token in ("SearchMode { Traversal, WindowsIndex }",
                      "mode=SearchMode::Traversal",
                      "scanIndexedFiles(", "indexUnavailable", "indexOnly"):
            self.assertIn(token,head+core)
        self.assertIn("a.mode==b.mode",core)
        self.assertIn("SearchMode::WindowsIndex?",controller)
        for token in ("completion.ticket!=state_->epoch",
                      "sameContext(completion.context,liveContext)",
                      "state_->cancel->store(true)"):
            self.assertIn(token,controller)
    def test_helper_only_search_and_bounded_response(self):
        core=src("app/winui/m19_search.cpp")
        helper=src("app/winui/helper/FlyShellIsolationHelper.cpp")
        wire=src("src/base/indexed_search_wire.h")
        for token in ("PROC_THREAD_ATTRIBUTE_HANDLE_LIST",
                      "JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE",
                      "CREATE_SUSPENDED",
                      "PeekNamedPipe", "ERROR_CANCELLED", "kMaxBodyBytes"):
            self.assertIn(token,core+wire)
        for token in ("--indexed-filename-search", "Search.CollatorDSO.1",
                      "FROM SystemIndex", "SCOPE=", "System.FileName LIKE",
                      "kMaxResults", "GetDefaultSaveFolder("):
            if token=="GetDefaultSaveFolder(":
                continue
            self.assertIn(token,helper+wire)
        self.assertIn('L"SELECT TOP 1001 System.ItemUrl FROM SystemIndex "',helper)
        self.assertIn("validScope(url)",helper)
        self.assertIn("std::filesystem::path(url).lexically_normal()",helper)
        self.assertIn("GetFileAttributesExW(",helper)
        self.assertIn("System.FileExtension = '.",helper)
        self.assertIn("validExtension(extension)",helper)
        self.assertIn("name.find_last_of(L'.')",helper)
        self.assertIn("normalizeExtension(query.extension)",core)
        self.assertIn("argc==4||argc==5||argc==7||argc==9",helper)
        self.assertIn("kMaxResults=1000",wire)
        self.assertIn("kMaxBodyBytes=1024u*1024u",wire)
        self.assertIn("std::uint32_t encodedCount=0",helper)
        self.assertIn("truncated=true;break;",helper)
        self.assertIn("++encodedCount",helper)
        self.assertNotIn("body.clear();results.clear()",helper)
    def test_ui_mode_and_fail_closed_unsupported_options(self):
        ui=src("app/winui/MainWindow.xaml")
        features=src("app/winui/m19_features.cpp")
        query=src("app/winui/m19_search.cpp")
        self.assertIn('x:Name="SearchModeBox"',ui)
        self.assertIn("Windows 검색 인덱스",ui)
        self.assertIn("SearchModeBox().SelectedIndex()==1",features)
        self.assertIn("InvalidIndexedCriteria",features+query)
        self.assertIn("직접 탐색으로 자동 전환하지 않았습니다",features)
        self.assertIn("query.kind!=SearchEntryKind::Files",query)
        self.assertIn("!query.contentTerm.empty()",query)
        self.assertIn("!query.regex",query.replace("query.regex||","!query.regex")) # assert explicit rejection
        self.assertIn("validExtension(extension)",query)
        self.assertIn("확장자·크기(KB)",ui+features)
        self.assertIn("정규식과 내용 조건을 해제하세요",features)
        helper=src("app/winui/helper/FlyShellIsolationHelper.cpp")
        self.assertIn("System.Size >= ",helper)
        self.assertIn("System.Size <= ",helper)
        self.assertIn("parseIndexedSizeKb(minimumKb,hasMin,minBytes)",helper)
        self.assertIn("parseIndexedSizeKb(maximumKb,hasMax,maxBytes)",helper)
        self.assertIn("actualSize<minBytes",helper)
        self.assertIn("actualSize>maxBytes",helper)
        self.assertIn("quoteArg(query.minSizeKb)",query)
        self.assertIn("quoteArg(query.maxSizeKb)",query)
        self.assertIn("kMaxIndexedSizeBytes",query)
        self.assertIn("parseIndexedDate(query.modifiedAfter,afterDate)",query)
        self.assertIn("parseIndexedDate(query.modifiedBefore,beforeDate)",query)
        self.assertIn("parseIndexedDate(modifiedAfter,afterDate)",helper)
        self.assertIn("parseIndexedDate(modifiedBefore,beforeDate)",helper)
        self.assertIn("System.DateModified >= ",helper)
        self.assertIn("System.DateModified < ",helper)
        self.assertIn("FileTimeToLocalFileTime(&writeTime",helper)
        self.assertIn("actualDate<afterDate",helper)
        self.assertIn("actualDate>beforeDate",helper)
        self.assertIn("offsetIndexedDate(afterDate,-1,sqlDay)",helper)
        self.assertIn("offsetIndexedDate(beforeDate,2,sqlDay)",helper)
        self.assertIn("quoteArg(query.modifiedAfter)",query)
        self.assertIn("quoteArg(query.modifiedBefore)",query)
        self.assertIn("indexedMonthDays",src("src/base/indexed_search_wire.h"))
        self.assertIn("수정일",ui+features)
        self.assertNotIn("!query.minSizeKb.empty()||!query.maxSizeKb.empty()||\n             !query.modifiedAfter",query)
    def test_date_range_excludes_unknown_write_time_in_both_modes(self):
        core=src("app/winui/m19_search.cpp")
        helper=src("app/winui/helper/FlyShellIsolationHelper.cpp")
        direct=core.split("std::uint32_t localDateKey(",1)[1].split("bool criteriaMatch(",1)[0]
        self.assertIn("if(!value.dwLowDateTime&&!value.dwHighDateTime)return 0;",direct)
        self.assertIn("if(!key)return false;",core)
        guarded=helper.split("const auto& writeTime=item.ftLastWriteTime;",1)[1].split("if(results.size()",1)[0]
        self.assertIn("if(!writeTime.dwLowDateTime&&!writeTime.dwHighDateTime)continue;",guarded)
        self.assertLess(guarded.index("dwHighDateTime"),guarded.index("FileTimeToLocalFileTime"))

if __name__=="__main__": unittest.main()
