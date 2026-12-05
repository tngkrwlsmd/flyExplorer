"""Real, disposable WinUI 3 dual-pane shell acceptance (not product-parity certification)."""
from pathlib import Path
from paths import ROOT, APP, app_exe
from uia_polling import wait_until
import ctypes as c, os, re, shutil, subprocess, tempfile, time, hashlib, uuid
from ctypes import wintypes as W
from pywinauto import Desktop
from pywinauto.keyboard import send_keys
from PIL import ImageGrab
from profile_guard import (assert_legacy_profile_unchanged, present_count,
                           snapshot_legacy_profile)
from gui_failure_evidence import (capture_failure, _startup_status_category,
                                  read_g01_owned_shared_phases,
                                  assert_owned_uia_prefix_redaction)
from owned_process_dump import capture_owned_dump

GUI_CHAIN_STARTED=time.monotonic()
GUI_CHAIN_BUDGET_SECONDS=int(os.environ.get("FLY_OWNED_GUI_CHAIN_BUDGET_SECONDS","0"))
assert GUI_CHAIN_BUDGET_SECONDS>=0
GUI_CHAIN_DEADLINE=(GUI_CHAIN_STARTED+GUI_CHAIN_BUDGET_SECONDS
                    if GUI_CHAIN_BUDGET_SECONDS else None)
if GUI_CHAIN_DEADLINE is not None:
 print("OWNED_GUI_CHAIN_BUDGET_SECONDS",GUI_CHAIN_BUDGET_SECONDS,flush=True)

# Read-only original user profile sentinel: the preview has NO permission
# to use the legacy product's real profile or mutate its settings.
REAL_CONF,ORIGINAL_PROFILE=snapshot_legacy_profile()
ORIGINAL_PROFILE_PRESENT=present_count(ORIGINAL_PROFILE)

HERE=APP
# This diagnostic must use exactly the integrated fixture/feature setup,
# never change the user's desktop profile, or activate unrelated GUI suites.
G01_INTEGRATED_STARTUP_ONLY=os.environ.get(
    "FLY_G01_INTEGRATED_STARTUP_ONLY")=="YES"
if G01_INTEGRATED_STARTUP_ONLY:
 for flag in ("FLY_V7_WINDOW_TABS","FLY_V7_WINDOW_TABS_SESSION",
              "FLY_M19_OWNED_FEATURES","FLY_M20_OWNED_SHELL",
              "FLY_M21_OWNED_FEATURES","FLY_M22_OWNED_FEATURES",
              "FLY_M23_OWNED_FEATURES",
              "FLY_M20_OWNED_COLLAPSE_M19_PANELS"):
  assert os.environ.get(flag)=="YES",("missing G01 integrated profile",flag)
 for flag in ("FLY_M18_OWNED_COM_HANG","FLY_M18_EXHAUST_TIMEOUT",
              "FLY_M18_OWNED_SHELL_NOTIFY","FLY_M18_LOOPBACK_UNC",
              "FLY_F05_VISUAL_CAPTURE","FLY_F04_TREE_ONLY"):
  assert os.environ.get(flag)!="YES",("forbidden G01 side effect",flag)

def assert_normal_r07_release_isolated(exe):
    # These fixed markers belong only to the opt-in R07 runtime binary.
    # Scan the exact executable before starting it or creating a fixture.
    data = exe.read_bytes()
    for marker in ("WORKER_POST_PENDING", "FLYEXPLORER_R07_OWNED_",
                   "WAIT_NAV_REFRESH"):
        if marker.encode("ascii") in data or marker.encode("utf-16-le") in data:
            raise AssertionError("R07_NORMAL_RELEASE_TEST_MARKER_PRESENT")


CONFIG=os.environ.get("FLY_MIGRATION_CONFIGURATION","Debug")
assert CONFIG in ("Debug","Release")
EXE=app_exe(CONFIG)
assert EXE.exists(),EXE
if CONFIG == "Release":
 assert_normal_r07_release_isolated(EXE)
 print("R07_NORMAL_RELEASE_MARKERS_ABSENT=PASS", flush=True)
base=ROOT/"logs/phase6-winui"
base.mkdir(parents=True,exist_ok=True)
owned=Path(tempfile.mkdtemp(prefix="shell-owned-",dir=base))
left=owned/"Left";right=owned/"Right";inner=left/"Nested";rightinner=right/"Secondary"
for folder in (inner,rightinner):folder.mkdir(parents=True,exist_ok=True)
(left/"readme.txt").write_text("owned synthetic only",encoding="utf-8")
b23_detach_only=os.environ.get("FLY_B23_FOLDER_TAB_DETACH_ONLY")=="YES"
if b23_detach_only:
 (inner/"B23-Owned-Detached.txt").write_text(
     "owned detached marker only",encoding="utf-8")
file_open_no_association=os.environ.get("FLY_FILE_OPEN_NO_ASSOCIATION_ONLY")=="YES"
if file_open_no_association:
 no_handler_file=left/("owned-no-app.flytest"+uuid.uuid4().hex)
 no_handler_file.write_bytes(b"owned file association test")
if os.environ.get("FLY_PX12_VISUAL_COMPARE_ONLY")=="YES":
 assert os.environ.get("FLY_PX12_ADDRESS_CHROME_ONLY")!="YES"
 (inner/"PX12VisualOwned.txt").write_text("only PX12 matched visual",encoding="utf-8")
 (left/"PX12VisualRootOwned.txt").write_text("owned reference identity",encoding="utf-8")
if os.environ.get("FLY_PX12_ADDRESS_CHROME_ONLY")=="YES":
 # Both candidates belong to this temporary source fixture, not user paths.
 (left/"PX12Vanishing").mkdir()
 (left/"PX12Nearby").mkdir()
 (inner/"PX12CachedVanishing").mkdir()
 (inner/"PX12OwnedDestination.txt").write_text("owned PX12 success",encoding="utf-8")
 assert os.environ.get("FLY_F06_ADDRESS_SUGGEST_ONLY")!="YES"
if os.environ.get("FLY_F05_GROUP_ONLY")=="YES" or os.environ.get("FLY_F05_PANES_ONLY")=="YES":
 (left/"group-guide.md").write_text("owned markdown only",encoding="utf-8")
 (left/"group-events.log").write_text("owned log only",encoding="utf-8")
if os.environ.get("FLY_F05_PANES_ONLY")=="YES":
 (right/"group-right.txt").write_text("owned right txt",encoding="utf-8")
 (right/"group-right.md").write_text("owned right markdown",encoding="utf-8")
 (right/"group-right.log").write_text("owned right log",encoding="utf-8")
# Extra text formats are opt-in and strictly test-owned; leave all shared
# GUI fixtures and established TXT behavior unchanged.
# Full-screen pixels are never captured; only an owned F05 window crop.
# The diagnostic physical Type path cannot be combined with the app-side
# synthetic grouping timer because it must exercise real View-menu input.
if os.environ.get("FLY_F05_SCREEN_PHYSICAL_TYPE_ONLY")=="YES":
 assert os.environ.get("FLY_F05_SCREEN_WINDOW_CAPTURE")=="YES"
if os.environ.get("FLY_F05_SCREEN_WINDOW_CAPTURE")=="YES":
 assert os.environ.get("FLY_F05_VISUAL_CAPTURE")=="YES"
 assert os.environ.get("FLY_F05_MODES_ONLY")=="YES"
 if os.environ.get("FLY_F05_SCREEN_PHYSICAL_TYPE_ONLY")=="YES":
  assert not os.environ.get("FLY_F05_VISUAL_GROUP_MODE_ONLY")
  assert os.environ.get("FLY_F05_VISUAL_THEME")=="light"
 else:
  assert os.environ.get("FLY_F05_VISUAL_GROUP_MODE_ONLY") in (
   "name","size","month","type")

if os.environ.get("FLY_F05_KEYBOARD_DISCLOSURE_ONLY")=="YES":
 assert os.environ.get("FLY_F05_MODES_ONLY")=="YES"
 assert os.environ.get("FLY_F05_VISUAL_CAPTURE")!="YES"
if os.environ.get("FLY_F05_FULL_KEYBOARD_ONLY")=="YES":
 assert os.environ.get("FLY_F05_MODES_ONLY")=="YES"
 assert os.environ.get("FLY_F05_VISUAL_CAPTURE")!="YES"
 assert os.environ.get("FLY_F05_KEYBOARD_DISCLOSURE_ONLY")!="YES"
 assert os.environ.get("FLY_F05_SCREEN_PHYSICAL_TYPE_ONLY")!="YES"
if os.environ.get("FLY_F05_MODES_ONLY")=="YES" or os.environ.get("FLY_PX10_SELECTION_ONLY")=="YES":
 for name,length,month in (
     ("Alpha-small.txt",20,7),
     ("Mango-medium.md",12000,8),
     ("Zebra-large.log",1024*1024,9),
     ("가나다-note.txt",42,7)):
  item=left/name
  item.write_bytes(b"f"*length)
  # Midday UTC avoids crossing month boundaries in local Korean time.
  import datetime
  stamp=datetime.datetime(2026,month,15,12,
                          tzinfo=datetime.timezone.utc).timestamp()
  os.utime(item,(stamp,stamp))
if os.environ.get("FLY_PX10_SELECTION_ONLY")=="YES":
 assert os.environ.get("FLY_F05_MODES_ONLY")!="YES"
 assert os.environ.get("FLY_F05_VISUAL_CAPTURE")!="YES"
 (left/"Alpha-second.txt").write_text("only PX10 owned selection",encoding="utf-8")
if os.environ.get("FLY_F03_EXTRA_FORMATS")=="YES":
 assert os.environ.get("FLY_F03_TEXT_ONLY")=="YES"
 (left/"guide.md").write_text("# owned document\nowned markdown only",encoding="utf-8")
 (left/"events.log").write_text("2026-10-15 owned log only",encoding="utf-8")
 (left/"owned-data.CSV").write_text("name,value\nowned csv only,1",encoding="utf-8")
 (left/"owned-data.JSON").write_text('{"sample":"owned json only"}',encoding="utf-8")
 (left/"owned-data.XML").write_text(
     '<!DOCTYPE sample [<!ENTITY fixture "synthetic">]>\n<sample>&fixture;</sample>',
     encoding="utf-8")
 (left/"invalid.LOG").write_bytes(b"invalid UTF-8: \xff")
if os.environ.get("FLY_F01_HIDDEN_ONLY")=="YES":
 # Only under the disposable owned fixture. Never change user filesystem attrs.
 set_attr=c.windll.kernel32.SetFileAttributesW
 set_attr.argtypes=[W.LPCWSTR,W.DWORD]
 set_attr.restype=W.BOOL
 for parent in (left,right):
  hidden_file=parent/"hidden-note.txt"
  hidden_folder=parent/"HiddenOwnedFolder"
  hidden_file.write_text("owned hidden file only",encoding="utf-8")
  hidden_folder.mkdir()
  assert set_attr(str(hidden_file),0x2),"hidden file attr failed"
  assert set_attr(str(hidden_folder),0x12),"hidden folder attr failed"
if os.environ.get("FLY_M23_OWNED_FEATURES")=="YES":
 (left/"끌기.txt").write_text("owned M23 drag-copy",encoding="utf-8")
if os.environ.get("FLY_M22_OWNED_FEATURES")=="YES":
 for name,value in (
   ("복사본.txt","owned copied"),
   ("작은.txt","x"),
   ("큰.txt","z"*12000),
   ("이동.txt","owned moved"),
   ("자료.txt","owned source")):
  (left/name).write_text(value,encoding="utf-8")
 (right/"자료.txt").write_text("preexisting right",encoding="utf-8")
appdata=owned/"appdata";appdata.mkdir()
localdata=owned/"localdata";localdata.mkdir()
missing_session_only=os.environ.get("FLY_M23_MISSING_SESSION_ONLY")=="YES"
corrupt_session_only=os.environ.get("FLY_M23_CORRUPT_SESSION_ONLY")=="YES"
assert not (missing_session_only and corrupt_session_only)
session_file=localdata/"flyExplorer"/"winui-session-v1.bin"
session_fixture=None
if corrupt_session_only:
 session_file.parent.mkdir()
 # A v4 header cut off before the first record. Write only to the owned profile.
 session_fixture=b"FXSESS23\x04\x00\x00\x00"
 session_file.write_bytes(session_fixture)
if os.environ.get("FLY_PX12_VISUAL_COMPARE_ONLY")=="YES":
 # Use only a disposable flyExplorer profile to match READ-ONLY OS apps theme.
 import winreg
 with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
     r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
  apps_light=winreg.QueryValueEx(key,"AppsUseLightTheme")[0]
 theme="light" if apps_light else "dark"
 settings=localdata/"flyExplorer";settings.mkdir(exist_ok=True)
 (settings/"ui-preferences-v1.txt").write_bytes(
  ("schema=3\r\nlanguage=ko-KR\r\ntheme="+theme+
   "\r\nview=details\r\naddress-shortcut=0\r\nsearch-shortcut=2\r\n").encode("utf-8"))
if os.environ.get("FLY_F01_HIDDEN_ONLY")=="YES":
 theme=os.environ.get("FLY_F01_HIDDEN_THEME","light")
 assert theme in ("light","dark")
 settings=localdata/"flyExplorer";settings.mkdir()
 (settings/"ui-preferences-v1.txt").write_bytes(
  ("schema=3\r\nlanguage=ko-KR\r\ntheme="+theme+
   "\r\nview=details\r\naddress-shortcut=0\r\nsearch-shortcut=2\r\n").encode("utf-8"))
# Focused F05 Light/Dark visual evidence lives in this disposable
# app-only profile; no Windows/global user theme is ever changed.
if os.environ.get("FLY_F05_VISUAL_CAPTURE")=="YES":
 assert os.environ.get("FLY_F05_MODES_ONLY")=="YES"
 visual_theme=os.environ.get("FLY_F05_VISUAL_THEME")
 assert visual_theme in ("light","dark")
 settings=localdata/"flyExplorer";settings.mkdir(exist_ok=True)
 (settings/"ui-preferences-v1.txt").write_bytes(
  ("schema=3\r\nlanguage=ko-KR\r\ntheme="+visual_theme+
   "\r\nview=details\r\naddress-shortcut=0\r\nsearch-shortcut=2\r\n").encode("utf-8"))
if os.environ.get("FLY_F04_TREE_ONLY")=="YES":
 assert os.environ.get("FLY_F04_TREE_VISUAL_CAPTURE")=="YES"
 theme=os.environ.get("FLY_F04_TREE_THEME","light")
 assert theme in ("light","dark")
 settings=localdata/"flyExplorer";settings.mkdir(exist_ok=True)
 (settings/"ui-preferences-v1.txt").write_bytes(
  ("schema=3\r\nlanguage=ko-KR\r\ntheme="+theme+
   "\r\nview=details\r\naddress-shortcut=0\r\nsearch-shortcut=2\r\n").encode("utf-8"))
if os.environ.get("FLY_F05_VISUAL_CAPTURE")=="YES":
 # App-owned XAML RenderTargetBitmap renders only RootShell into an ignored,
 # synthetic-evidence folder, independent of interactive desktop foreground.
 visual_root=ROOT/"logs"/"f05-visual-modes"
 assert not visual_root.is_symlink() and not ROOT.is_symlink()
 visual_root.mkdir(parents=True,exist_ok=True)
 xaml_evidence=Path(tempfile.mkdtemp(prefix=visual_theme+"-",dir=visual_root))
 assert xaml_evidence.parent==visual_root
 os.environ["FLY_F05_OWNED_XAML_VISUAL_DIR"]=str(xaml_evidence)
 visual_group=os.environ.get("FLY_F05_VISUAL_GROUP_MODE_ONLY")
 if visual_group:
  assert visual_group in ("type","name","size","month")
  assert os.environ.get("FLY_F05_VISUAL_BASELINE_ONLY")!="YES"
  os.environ["FLY_F05_OWNED_XAML_VISUAL_GROUP_MODE"]=visual_group
temp=owned/"tmp";temp.mkdir()
u=c.windll.user32
CALL=c.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
u.EnumWindows.argtypes=[CALL,W.LPARAM]
u.GetWindowThreadProcessId.argtypes=[W.HWND,c.POINTER(W.DWORD)]
u.GetForegroundWindow.restype=W.HWND
u.GetWindowTextW.argtypes=[W.HWND,W.LPWSTR,c.c_int]
u.PostMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM]
def ownedwindows(pid):
 found=[]
 @CALL
 def cb(h,_):
  x=W.DWORD();u.GetWindowThreadProcessId(h,c.byref(x))
  if x.value==pid and u.IsWindowVisible(h):
   buf=c.create_unicode_buffer(700);u.GetWindowTextW(h,buf,len(buf))
   found.append((int(h),buf.value))
  return 1
 u.EnumWindows(cb,0)
 return found
GUI_TIMEOUT_SCALE=1.5 if os.environ.get("GITHUB_ACTIONS")=="true" else 1.0
def remaining_chain_seconds(label):
 if GUI_CHAIN_DEADLINE is None:
  return None
 remaining=GUI_CHAIN_DEADLINE-time.monotonic()
 if remaining<=0:
  raise AssertionError("owned integrated GUI chain deadline exhausted: "+label)
 return remaining
def eventually(fn,label,timeout=8):
 seconds=timeout*GUI_TIMEOUT_SCALE
 remaining=remaining_chain_seconds(label)
 if remaining is not None:
  seconds=min(seconds,remaining)
 result=wait_until(fn,label,seconds=seconds,interval=.13)
 remaining_chain_seconds(label)
 return result
def mark_gui_phase(name,state):
 print(f"OWNED_GUI_PHASE={name} STATE={state} ELAPSED_SECONDS={time.monotonic()-GUI_CHAIN_STARTED:.1f}",
       flush=True)
 remaining_chain_seconds(name)
def labels(win):
 return [e.window_text() for e in win.descendants() if e.window_text()]
def owned_virtual_drive_ready(element, owned_pid):
 # The friendly address can precede the asynchronous UIA row projection.
 # Require a real system-drive capacity peer in the owned right-pane row,
 # not old local-folder rows, headers or decorative descendants.
 def route_ready():
  return ("오른쪽" in element("ActivePaneText").window_text() and
          element("AddressBox").get_value()=="내 PC" and
          _startup_status_category(element("StatusText").window_text())
          in ("loaded","recovered"))
 if not route_ready():
  return False
 for row in element("RightFiles").descendants():
  if (row.element_info.control_type!="ListItem" or
      row.element_info.process_id!=owned_pid or not row.is_visible()):
   continue
  if any(peer.element_info.control_type=="ProgressBar" and
         peer.element_info.process_id==owned_pid
         for peer in row.descendants()):
   return route_ready()
 return False
p=None;hwnd=None
try:
 # Only this synthetic child opts into bounded, PID-owned startup phases.
 env={**os.environ,"APPDATA":str(appdata),"LOCALAPPDATA":str(localdata),
      "TEMP":str(temp),"TMP":str(temp),"FLY_G01_OWNED_TRACE":"YES"}
 owned_block=os.environ.get("FLY_M17_OWNED_HANG")=="YES"
 owned_com=os.environ.get("FLY_M18_OWNED_COM_HANG")=="YES"
 owned_notify=os.environ.get("FLY_M18_OWNED_SHELL_NOTIFY")=="YES"
 owned_exhaust=os.environ.get("FLY_M18_EXHAUST_TIMEOUT")=="YES"
 quoted_loopback_unc=os.environ.get("FLY_F06_QUOTED_LOOPBACK_UNC")=="YES"
 loopback_unc=os.environ.get("FLY_M18_LOOPBACK_UNC")=="YES" or quoted_loopback_unc
 assert not (owned_block and owned_com)
 if owned_block or owned_com:
  assert CONFIG=="Debug","owned fault injection is Debug-only"
 if owned_block:env["FLY_M16_OWNED_TEST_ONLY"]="YES"
 if owned_com or owned_exhaust:
  env["FLY_M18_OWNED_COM_TEST_ONLY"]="YES"
 if owned_notify:
  assert CONFIG=="Debug","owned namespace event test is Debug-only"
  env["FLY_M18_OWNED_SHELL_NOTIFY"]="YES"
 args=[str(EXE),str(left)]
 if owned_block:args.append("--m17-test-left-helper-hang")
 if owned_com:args.append("--m18-test-left-com-hang")
 if owned_exhaust:
  assert CONFIG=="Debug","exhausted COM probe is Debug-only"
  args.append("--m18-test-exhaust-com-on-virtual")
 if owned_notify:args.append("--m18-owned-shell-notification")
 p=subprocess.Popen(args,cwd=EXE.parent,env=env,
   stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 def main():
  return [(h,t) for h,t in ownedwindows(p.pid) if
   "flyExplorer" in t]
 eventually(lambda:len(main())==1 or p.poll() is not None,
            "WinUI 3 main window not discovered")
 assert p.poll() is None,("WinUI startup failed",p.returncode)
 hwnd=main()[0][0]
 win=Desktop(backend="uia").window(handle=hwnd)
 def element(name):return win.child_window(auto_id=name)
 def foreground_owned():
  fg=u.GetForegroundWindow()
  owner=W.DWORD()
  if fg:u.GetWindowThreadProcessId(fg,c.byref(owner))
  return owner.value==p.pid
 def ensure_owned_focus():
  for _ in range(4):
   win.set_focus()
   time.sleep(.12)
   if foreground_owned():return True
  raise AssertionError(
   "Refusing physical input: foreground belongs to a user window")
 def safe_click(target, coords=None):
  ensure_owned_focus()
  if coords is None:
   target.click_input()
  else:
   target.click_input(coords=coords)
 ids=("BackButton","ForwardButton","UpButton","AddressBox",
      "NewTabButton","CloseTabButton","SplitButton",
      "LeftTabs","RightTabs","LeftFiles","RightFiles","StatusText")
 for key in ids:assert element(key).exists(timeout=5),("Missing XAML control",key)
 print("REAL_WINUI_SHELL_CONTROLS",len(ids),"DUAL_PANES_AND_TABS=True",flush=True)
 if os.environ.get("FLY_F04_TREE_ONLY")=="YES":
  # Both physical panes independently load the owned startup path. The
  # focused F04 test chooses a pane with confirmed real fixture entries.
  # It does NOT certify the other pane or bypass the normal GUI startup gate.
  def f04_ready_pane():
   for name in ("LeftFiles","RightFiles"):
    if any(row.window_text()=="Nested"
        for row in element(name).descendants()):
     return name
   return None
  ready=eventually(f04_ready_pane,
                   "F04 neither pane published the owned folder",12)
  other="RightFiles" if ready=="LeftFiles" else "LeftFiles"
  other_ready=any(row.window_text()=="Nested"
                  for row in element(other).descendants())
  print("F04_FOCUSED_PANE=",ready,"OTHER_PANE_READY=",other_ready,
        flush=True)
  safe_click(element(ready))
  eventually(lambda:str(left).casefold() in
      element("AddressBox").get_value().casefold(),
      "F04 selected pane did not publish owned folder",9)
  print("F04_FOCUSED_READY_PANE=PASS",flush=True)
  from test_f04_tree_gui import run as f04_tree
  f04_tree(win=win,element=element,safe_click=safe_click,
           eventually=eventually,left=left,right=right)
  print("F04_OWNED_TREE_ONLY_GUI_PASS=True",flush=True)
  raise SystemExit(0)
 # G01: piggyback on the existing bounded startup poll. No extra retry,
 # disk writes, arbitrary path/status logging or native deadline changes.
 # Only categorical transitions enter failure-only evidence.
 startup_started=time.monotonic()
 startup_samples=[]
 def startup_ready():
  value=str(element("AddressBox").get_value() or "")
  matched=str(left).casefold() in value.casefold()
  try:
   status=_startup_status_category(element("StatusText").window_text())
  except Exception:
   status="unavailable"
  left_visible=False
  if G01_INTEGRATED_STARTUP_ONLY:
   left_visible=any("Nested" in row.window_text()
       for row in element("LeftFiles").descendants())
  sample={"elapsed_bucket":min(36,int((time.monotonic()-startup_started)//2)*2),
          "address":"owned-left" if matched else ("empty" if not value else "other"),
          "status":status,
          "left_fixture_visible":left_visible}
  if not startup_samples or sample["status"]!=startup_samples[-1]["status"] or \
      sample["address"]!=startup_samples[-1]["address"] or \
      sample["elapsed_bucket"]!=startup_samples[-1]["elapsed_bucket"] or \
      sample["left_fixture_visible"]!=startup_samples[-1]["left_fixture_visible"]:
   startup_samples.append(sample)
   if len(startup_samples)>16:
    startup_samples.pop(3)  # Retain the first three and most recent states.
  return matched and (not G01_INTEGRATED_STARTUP_ONLY or left_visible)
 # The isolated supervisor permits two bounded 4.5-second attempts. Leave
 # room for that recovery budget plus process/UIA publication without
 # changing the product's native deadline.
 eventually(startup_ready,
            "UI-independent native core/helper was not active at startup",18)
 assert "?? ?????" not in element("StatusText").window_text(),(
   "native helper committed the owned route but left an error status",
   element("StatusText").window_text())
 print("ACTUAL_CPP_NATIVE_CORE_NULL_CONTRACT_LINKED",True,flush=True)
 # Read the same fixed owned page once on successful startup, too.
 # A recovered first failure must not disappear when the fresh helper works.
 startup_events = read_g01_owned_shared_phases(p.pid)
 print("G01_OWNED_STARTUP_PHASES", " ".join(startup_events) or "UNAVAILABLE", flush=True)
 if G01_INTEGRATED_STARTUP_ONLY:
  print("G01_INTEGRATED_STARTUP_GUI_PASS=True",flush=True)
  # Unlike the window-manager WM_CLOSE probe, Ctrl+W goes through
  # MainWindow's own final-WindowTab close callback. Require real focus
  # on this process's address TextBox immediately before that shortcut.
  ensure_owned_focus()
  send_keys("^l")
  eventually(lambda:element("AddressBox").has_keyboard_focus(),
             "G01 Ctrl+L did not focus owned address editor",8)
  foreground=u.GetForegroundWindow()
  foreground_pid=W.DWORD()
  if foreground:
   u.GetWindowThreadProcessId(foreground,c.byref(foreground_pid))
  assert foreground_pid.value==p.pid, "G01 refusing input outside owned app"
  assert element("AddressBox").has_keyboard_focus()
  print("G01_FINAL_WINDOW_ADDRESS_FOCUS=PASS",flush=True)
  send_keys("^w")
  eventually(lambda:p.poll() is not None,
             "G01 Ctrl+W did not close owned final window",8)
  assert p.returncode==0, ("G01 Ctrl+W abnormal owned exit",p.returncode)
  print("G01_FINAL_WINDOW_CTRL_W_EXIT=0",flush=True)
  raise SystemExit(0)
 if owned_block or owned_com:
  eventually(lambda:any("Nested" in e.window_text()
      for e in element("RightFiles").descendants()),
      "right pane stalled when LEFT owned helper blocked",3)
  assert not any("Nested" in e.window_text()
      for e in element("LeftFiles").descendants()),(
      "left unexpectedly finished before test-owned block deadline")
  print("REAL_WINUI_RIGHT_PANE_PROGRESS_WHILE_LEFT_HELPER_BLOCKED",True,flush=True)
  eventually(lambda:"응답 지연 후 복구" in
      element("StatusText").window_text().lower(),
      "left helper timeout and restart never reached real WinUI",13)
  print("REAL_WINUI_LEFT_HELPER_TIMEOUT_AND_AUTOMATIC_RESTART",True,flush=True)
  if owned_com:
   print("REAL_WINUI_OWNED_COM_VTABLE_STALL_RECOVERED",True,flush=True)
 # Two TabView pane controls are genuinely visible; they are not MFC.
 assert element("LeftTabs").is_visible() and element("RightTabs").is_visible()
 eventually(lambda:any("Nested" in e.window_text()
     for e in element("LeftFiles").descendants()),
     "async native Shell directory items never displayed",12)
 print("REAL_FILE_LIST_IN_LEFT_PANE",True,flush=True)
 if file_open_no_association:
  from test_file_open_no_association_gui import run as no_handler
  no_handler(no_handler_file,env,p.pid,element,eventually,safe_click,
             foreground_owned,send_keys)
  raise SystemExit(0)
 if missing_session_only or corrupt_session_only:
  before=session_file.read_bytes() if session_file.exists() else None
  assert before==session_fixture,"owned session fixture changed before restore"
  address=element("AddressBox").get_value()
  assert str(left).casefold() in address.casefold()
  def invoke_owned(name):
   peer=element(name).wrapper_object()
   assert peer.element_info.process_id==p.pid
   assert peer.is_visible() and peer.is_enabled()
   peer.iface_invoke.Invoke()
  if not element("RestoreSessionButton").exists(timeout=.4):
   invoke_owned("WorkspacePanelButton")
  eventually(lambda:element("RestoreSessionButton").exists(timeout=.2),
             "owned Workspace restore control not found",8)
  notice="복원할 수 있는 개인 세션이 없습니다."
  assert notice not in element("StatusText").window_text()
  invoke_owned("RestoreSessionButton")
  eventually(lambda:notice in element("StatusText").window_text(),
             "manual restore did not report unusable owned session",12)
  assert element("AddressBox").get_value()==address
  assert any(row.window_text()=="Nested"
             for row in element("LeftFiles").descendants())
  after=session_file.read_bytes() if session_file.exists() else None
  assert after==session_fixture,"failed restore changed the owned session file"
  case="CORRUPT" if corrupt_session_only else "MISSING"
  print(f"REAL_M23_{case}_SESSION_RESTORE_NOTICE_AND_ROUTE=PASS",flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_R06_SHARE_MENU_ONLY")=="YES":
  from test_r06_share_menu_gui import run as r06_share_menu
  r06_share_menu(win=win,element=element,focus=ensure_owned_focus,
                 eventually=eventually,left=left,right=right,
                 owned=owned,owned_pid=p.pid)
  print("R06_GUI_FOCUSED_OWNED_MENU_PASS=True",flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_SA_SEARCH_USABILITY_ONLY")=="YES":
  from test_sa_search_usability_gui import run as sa_search_probe
  sa_search_probe(win=win,element=element,expected_pid=p.pid,
                  eventually=eventually,left=left,right=right,owned=owned)
  print("SA_SEARCH_USABILITY_FOCUSED_GUI_PASS=True",flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_PX10_SELECTION_ONLY")=="YES":
  from test_px10_selection_projection_gui import run as px10_projection
  px10_projection(win=win,element=element,safe_click=safe_click,
                  focus=ensure_owned_focus,eventually=eventually,
                  left=left,right=right)
  print("PX10_SELECTION_PROJECTION_GUI_PASS=True",flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F05_MODES_ONLY")=="YES":
  from test_f05_group_modes_gui import run as f05_modes_probe
  f05_modes_probe(win=win,element=element,safe_click=safe_click,
                  focus=ensure_owned_focus,
                  eventually=eventually,left=left,right=right)
  if os.environ.get("FLY_F05_SCREEN_PHYSICAL_TYPE_ONLY")=="YES":
   print("F05_PHYSICAL_TYPE_DIAGNOSTIC_GUI_PASS=True",flush=True)
  elif os.environ.get("FLY_F05_KEYBOARD_DISCLOSURE_ONLY")=="YES":
   print("F05_KEYBOARD_DISCLOSURE_GUI_PASS=True",flush=True)
  elif os.environ.get("FLY_F05_FULL_KEYBOARD_ONLY")=="YES":
   print("F05_FULL_KEYBOARD_GROUPING_GUI_PASS=True",flush=True)
  elif os.environ.get("FLY_F05_VISUAL_BASELINE_ONLY")=="YES":
   assert os.environ.get("FLY_F05_VISUAL_CAPTURE")=="YES"
   print("F05_VISUAL_BASELINE_GUI_PASS=True",flush=True)
  elif os.environ.get("FLY_F05_VISUAL_GROUP_MODE_ONLY"):
   assert os.environ.get("FLY_F05_VISUAL_CAPTURE")=="YES"
   print("F05_VISUAL_GROUP_FIXTURE_GUI_PASS=True",flush=True)
  else:
   print("F05_FOUR_MODES_AND_TAB_GUI_PASS=True",flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F05_PANES_ONLY")=="YES":
  from test_f05_group_panes_gui import run as f05_panes_probe
  f05_panes_probe(win=win,element=element,safe_click=safe_click,
                  eventually=eventually,left=left,right=right)
  print("F05_GROUP_TWO_PANES_GUI_PASS=True",flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F05_GROUP_ONLY")=="YES":
  from test_f05_group_gui import run as f05_group_probe
  f05_group_probe(win=win,element=element,safe_click=safe_click,
                  eventually=eventually,left=left,right=right)
  print("F05_GROUP_OWNED_GUI_PASS=True",flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F02_INFO_ONLY")=="YES":
  from test_f02_details_pane_gui import run as f02_probe
  f02_probe(win=win,element=element,safe_click=safe_click,
            eventually=eventually,left=left,right=right)
  print("F02_OWNED_DETAILS_GUI_PASS",True,flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F03_EXTENDED_ONLY")=="YES":
  from test_f03_extended_selection_gui import run as f03_extended_probe
  f03_extended_probe(win=win,element=element,safe_click=safe_click,
                     eventually=eventually,left=left,right=right)
  print("F03_EXTENDED_OWNED_GUI_PASS",True,flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F03_STARTUP_KEYS_ONLY")=="YES":
  from test_f03_startup_keyboard_gui import run as startup_keyboard_probe
  startup_keyboard_probe(win=win,element=element,eventually=eventually,
                         left=left,right=right)
  print("F03_STARTUP_KEYBOARD_ONLY_GUI_PASS=True",flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F03_REVEAL_ONLY")=="YES":
  from test_f03_preview_reveal_gui import run as f03_reveal_probe
  f03_reveal_probe(win=win,element=element,safe_click=safe_click,
                   eventually=eventually,left=left,right=right)
  print("F03_REVEAL_OWNED_GUI_PASS",True,flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F03_TEXT_ONLY")=="YES":
  from test_f03_text_preview_gui import run as f03_probe
  f03_probe(win=win,element=element,safe_click=safe_click,
            eventually=eventually,left=left,right=right)
  print("F03_OWNED_TEXT_GUI_PASS",True,flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_PX12_VISUAL_COMPARE_ONLY")=="YES":
  from test_px12_explorer_visual_compare_gui import run as px12_visual
  px12_visual(win=win,element=element,focus=ensure_owned_focus,
              eventually=eventually,left=left,right=right,owned=owned)
  print("PX12_VISUAL_CAPTURE_HARNESS_FINISHED=True",flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_PX12_ADDRESS_CHROME_ONLY")=="YES":
  from test_px12_address_chrome_gui import run as px12_probe
  px12_probe(win=win,element=element,focus=ensure_owned_focus,
             eventually=eventually,left=left,right=right,owned=owned)
  print("PX12_ADDRESS_CANDIDATE_CHROME_GUI_PASS=True",flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F06_ADDRESS_SUGGEST_ONLY")=="YES":
  from test_f06_address_suggest_gui import run as address_probe
  address_probe(win=win,element=element,focus=ensure_owned_focus,
                eventually=eventually,left=left,right=right,owned=owned)
  print("F06_ADDRESS_SUGGEST_GUI_PASS",True,flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F06_GESTURES_ONLY")=="YES":
  from test_f06_gestures_gui import run as f06_probe
  f06_probe(win=win,element=element,safe_click=safe_click,
            focus=ensure_owned_focus,eventually=eventually,
            owned=owned,left=left,right=right)
  print("F06_OWNED_GUI_PASS",True,flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F01_HIDDEN_ONLY")=="YES":
  from test_f01_hidden_items_gui import run as f01_hidden
  f01_hidden(win=win,element=element,safe_click=safe_click,
             focus=ensure_owned_focus,eventually=eventually,
             base=base,owned=owned,left=left,right=right)
  print("F01_HIDDEN_FOCUSED_GUI_PASS",True,flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_F01_INTERACTION_ONLY")=="YES":
  from test_f01_keyboard_pane_narrow_gui import run as f01_interaction
  f01_interaction(win=win,element=element,safe_click=safe_click,
                  focus=ensure_owned_focus,eventually=eventually,
                  base=base,owned=owned,left=left,right=right)
  print("F01_INTERACTION_FOCUSED_GUI_PASS",True,flush=True)
  raise SystemExit(0)
 b22_restart=os.environ.get("FLY_B22_FOLDER_TAB_RESTART_ONLY")=="YES"
 if b22_restart or os.environ.get("FLY_B22_FOLDER_TAB_VIEW_ONLY")=="YES":
  from test_b22_folder_tab_view_gui import run as b22_folder_tab_view
  b22_folder_tab_view(win=win,element=element,safe_click=safe_click,
                      eventually=eventually,left=left,owned_pid=p.pid,
                      restart=(p,args,localdata,env,EXE) if b22_restart else None)
  marker=("B22_FOLDER_TAB_RESTART_FOCUSED_GUI_PASS=True" if b22_restart
          else "B22_FOLDER_TAB_VIEW_FOCUSED_GUI_PASS=True")
  print(marker,flush=True)
  raise SystemExit(0)
 if b23_detach_only:
  from test_b23_folder_tab_detach_gui import run as b23_folder_tab_detach
  b23_folder_tab_detach(win=win,parent_hwnd=hwnd,owned_pid=p.pid,
                       ownedwindows=ownedwindows,eventually=eventually,
                       owned=owned,left=left,inner=inner,session_file=session_file)
  print("B23_FOLDER_TAB_DETACH_FOCUSED_GUI_PASS=True",flush=True)
  raise SystemExit(0)
 if os.environ.get("FLY_V7_WINDOW_TABS_ONLY")=="YES":
  from test_v7_window_tabs_gui import run as v7_tabs_run
  v7_tabs_run(win=win,element=element,safe_click=safe_click,
              focus=ensure_owned_focus,eventually=eventually,owned=owned,
              localdata=localdata,env=env,exe=EXE)
  print("REAL_V7_WINDOW_TABS_ONLY_COMPLETE",True,flush=True)
  raise SystemExit(0)
 if owned_exhaust:
  # Both COM attempts hang only inside test-owned helpers, AFTER a real
  # initial local folder has been committed. Check actual failure UX.
  safe_click(element("LeftFiles"))
  address=element("AddressBox")
  address.set_edit_text("shell:MyComputerFolder")
  ensure_owned_focus()
  address.type_keys("{ENTER}",set_foreground=True)
  eventually(lambda:"4.5초씩 두 번 응답하지" in
      element("StatusText").window_text().lower(),
      "exhausted COM child requests gave no meaningful error",14)
  assert any("Nested" in x.window_text()
      for x in element("LeftFiles").descendants())
  assert any("Nested" in x.window_text()
      for x in element("RightFiles").descendants())
  print("REAL_WINUI_BOTH_COM_TIMEOUTS_EXHAUSTED_PREVIOUS_FOLDERS_PRESERVED",
        True,flush=True)
  safe_click(element("LeftFiles"))
  eventually(lambda:str(left).lower() in element("AddressBox").get_value().lower(),
      "exhausted COM request discarded the old selected folder")
 if owned_notify:
  # Only an OWNED synthetic filesystem folder receives this Shell event.
  # Virtual This PC registration is enabled in the app but NOT faked globally.
  shell=c.WinDLL("shell32",use_last_error=True)
  shell.SHChangeNotify.argtypes=[c.c_long,c.c_uint,c.c_void_p,c.c_void_p]
  owned_path=c.c_wchar_p(str(left))
  time.sleep(.45)
  for attempt in range(4):
   shell.SHChangeNotify(0x1000,0x0005,
                        c.cast(owned_path,c.c_void_p),None)
   try:
    eventually(lambda:"폴더 변경 알림을 반영" in
        element("StatusText").window_text().lower(),
        "owned Shell notification did not reach WinUI",1.25)
    break
   except AssertionError:
    if attempt==3:raise
  print("REAL_WINUI_OWNED_SHELL_NAMESPACE_EVENT_REFRESH",True,flush=True)
 else:
  # No refresh button, timer or direct UI-thread enumeration is used:
  # Create a genuinely test-owned file AFTER the per-pane native
  # FindFirstChangeNotification registration has had time to start.
  time.sleep(.35)
  watcher_prefix="native-auto-change-marker.txt"
  redaction_probe=os.environ.get("FLY_OWNED_UIA_REDACTION_PROBE")=="YES"
  watcher=left/(watcher_prefix+" FLY038-synthetic-private-marker.txt"
                if redaction_probe else watcher_prefix)
  watcher.write_text("test-owned only",encoding="utf-8")
  eventually(lambda:any(watcher.name in e.window_text()
      for e in element("LeftFiles").descendants()),
      "native directory watcher did not refresh the real WinUI ListView",12)
  print("REAL_NATIVE_WATCHER_AUTO_REFRESH_WITHOUT_MANUAL_ACTION",True,flush=True)
  if redaction_probe:
   # The exact live UIA row contains a synthetic suffix. Exercise the same
   # redactor used by failure evidence with an intentionally reduced allowlist.
   eventually(lambda:assert_owned_uia_prefix_redaction(
       win,"LeftFiles",watcher.name,watcher_prefix,allow_pending=True),
       "UIA redaction probe fixture suffix not observed",8)
   print("OWNED_GUI_FAILURE_UIA_REDACTION=PASS",flush=True)
  # A second independent invalidation must remove a vanished item from
  # the real list. The watcher is rearmed/replaced after each snapshot.
  time.sleep(.55)
  watcher.unlink()
  eventually(lambda:not any(watcher.name in e.window_text()
      for e in element("LeftFiles").descendants()),
      "native watcher failed to remove deleted owned file",12)
  print("REAL_NATIVE_WATCHER_CREATE_AND_DELETE_AUTO_REFRESH",True,flush=True)
 # A real ListView double click must use the item's OWNED absolute Shell
 # PIDL, not a filesystem-only address shim.
 # A watcher refresh replaces native rows asynchronously. Re-resolve the
 # owned ListView until the stable Shell snapshot is visible instead of
 # treating the short UIA replacement window as a product navigation failure.
 def nested_rows():
  return [e for e in element("LeftFiles").descendants()
          if e.element_info.control_type=="ListItem" and "Nested" in e.window_text()]
 # Capture the truthy UIA row list within the same bounded poll. A separate
 # snapshot immediately after a count-only poll races WinUI ListView replacement.
 navitems=eventually(lambda:next((rows for rows in [nested_rows()]
                                  if len(rows)==1),None),
                     "native Shell fixture row did not settle after watcher refresh",8)
 print("NATIVE_ROW_PRE_INPUT",
       "STATUS",element("StatusText").window_text(),
       "PATH",element("AddressBox").get_value(),
       "ROW",navitems[0].window_text(),flush=True)
 ensure_owned_focus()
 # Focus acquisition can rebuild the WinUIA peer after watcher invalidation;
 # resolve the exact owned row again immediately before the physical gesture.
 def native_nested_selected():
  current=nested_rows()
  if len(current)!=1:return False
  ensure_owned_focus()
  current[0].select()
  live=nested_rows()
  return len(live)==1 and live[0].is_selected()
 eventually(native_nested_selected,
            "native Shell owned Nested selection did not settle",8)
 navitems=nested_rows()
 assert len(navitems)==1 and navitems[0].is_selected(), (
  "refusing owned double click without selected Nested row")
 # Keep the physical double-click, but reject an old or offscreen UIA peer.
 rowrect=navitems[0].rectangle()
 viewrect=element("LeftFiles").rectangle()
 x1,x2=max(rowrect.left,viewrect.left),min(rowrect.right,viewrect.right)
 y1,y2=max(rowrect.top,viewrect.top),min(rowrect.bottom,viewrect.bottom)
 assert x2-x1>=40 and y2-y1>=12, (
  "native Shell owned row has no safe visible pointer target")
 from pywinauto import mouse
 mouse.double_click(button="left",coords=(x1+min(36,(x2-x1)//3),
                                            y1+(y2-y1)//2))
 print("OWNED_NATIVE_POINTER_GUARD_PASSED",True,flush=True)
 try:
  eventually(lambda:"Nested" in element("AddressBox").get_value(),
             "absolute native PIDL row double click failed")
 except AssertionError:
  print("NATIVE_ROW_POST_FAILED_INPUT",
        "STATUS",element("StatusText").window_text(),
        "PATH",element("AddressBox").get_value(),
        "ROWS",[e.window_text() for e in element("LeftFiles").descendants()][:11],
        flush=True)
  q=win.rectangle()
  ImageGrab.grab(bbox=(q.left,q.top,q.right,q.bottom),
                 include_layered_windows=True).save(base/"m15-failed-row-input-diagnostic.png")
  raise
 safe_click(element("BackButton"))
 eventually(lambda:str(left).lower() in element("AddressBox").get_value().lower(),
           "native Shell PIDL child history failed")
 print("REAL_SHELL_NATIVE_ABSOLUTE_PIDL_ROW_OPEN_AND_BACK",True,flush=True)
 def tabnum(side):
  return sum(1 for x in element(side).descendants() if x.element_info.control_type=="TabItem")
 left_initial=tabnum("LeftTabs")
 print("INITIAL_LEFT_TAB_COUNT",left_initial,flush=True)
 safe_click(element("NewTabButton"))
 time.sleep(.4)
 print("AFTER_NEW_TAB_DESCENDANTS",
       [(e.element_info.control_type,e.window_text().encode("ascii","backslashreplace").decode(),
         e.element_info.automation_id)
        for e in element("LeftTabs").descendants()][:30],
       "COUNT",tabnum("LeftTabs"),
       "STATUS",element("StatusText").window_text(),
       "IS_RUNNING",p.poll() is None,flush=True)
 win.set_focus()
 rect=win.rectangle()
 ImageGrab.grab(bbox=(rect.left,rect.top,rect.right,rect.bottom),
                include_layered_windows=True).save(base/"migration-tab-diagnostic.png")
 eventually(lambda:tabnum("LeftTabs")==left_initial+1,"new tab not added")
 safe_click(element("CloseTabButton"))
 eventually(lambda:tabnum("LeftTabs")==left_initial,"close tab not restored")
 print("REAL_WINUI_TAB_ADD_CLOSE",left_initial,left_initial+1,left_initial,flush=True)
 # A fast close invalidates the tab route even when its background
 # native COM enumeration has not yet delivered its result.
 safe_click(element("NewTabButton"))
 eventually(lambda:tabnum("LeftTabs")==left_initial+1,
            "second async tab not added")
 safe_click(element("CloseTabButton"))
 eventually(lambda:tabnum("LeftTabs")==left_initial,
            "fast-closing an async tab did not remove it")
 def original_tab_visible():
  return tabnum("LeftTabs")==left_initial and any(
      "Nested" in e.window_text() for e in element("LeftFiles").descendants())
 eventually(original_tab_visible,
            "closing async tab did not restore the original tab UI",4)
 # Give the closed route's worker ample time to report, then require the
 # restored original UI to remain intact. This separates UIA render latency
 # from the actual stale-result rejection assertion.
 time.sleep(1.2)
 assert original_tab_visible(),(
     "stale closed-tab Shell worker result resurrected the old UI")
 print("REAL_ASYNC_TAB_CLOSE_ROUTE_CANCELLATION_NO_RESURRECTION",True,flush=True)
 safe_click(element("SplitButton"))
 time.sleep(.5)
 print("SPLIT_DIAGNOSTIC",element("SplitButton").window_text(),
       "RIGHT_PRESENT",element("RightFiles").exists(timeout=.25),
       "STATUS",element("StatusText").window_text(),flush=True)
 assert not element("RightFiles").exists(timeout=.3),(
   "right pane unexpectedly still exposed after collapse")
 rect=win.rectangle()
 ImageGrab.grab(bbox=(rect.left,rect.top,rect.right,rect.bottom),
                include_layered_windows=True).save(base/"migration-split-diagnostic.png")
 eventually(lambda:element("SplitButton").window_text()=="분할 창",
            "single pane action failed")
 safe_click(element("SplitButton"))
 eventually(lambda:element("SplitButton").window_text()=="단일 창",
           "split restore failed")
 print("REAL_WINUI_SPLIT_TOGGLE",True,flush=True)
 address=element("AddressBox")
 address.set_edit_text(str(inner))
 ensure_owned_focus()
 address.type_keys("{ENTER}",set_foreground=True)
 eventually(lambda:"Nested" in main()[0][1],"address Enter did not navigate")
 assert element("BackButton").is_enabled()
 safe_click(element("BackButton"))
 eventually(lambda:str(left).lower() in element("AddressBox").get_value().lower(),
           "active tab Back did not restore")
 print("REAL_WINUI_ADDRESS_ENTER_AND_HISTORY",True,flush=True)
 # Rapid invalid -> valid user navigation must reject stale worker
 # outcomes, retaining the LAST request's owning pane/tab.
 address.set_edit_text(str(left/"never-existing-async-target"))
 ensure_owned_focus()
 address.type_keys("{ENTER}",set_foreground=True)
 address.set_edit_text(str(inner))
 ensure_owned_focus()
 address.type_keys("{ENTER}",set_foreground=True)
 eventually(lambda:"Nested" in element("AddressBox").get_value(),
            "latest valid async navigation did not supersede old invalid request")
 time.sleep(.35)
 assert "Nested" in element("AddressBox").get_value(),(
    "obsolete Shell result overwritten the newer navigation")
 safe_click(element("BackButton"))
 eventually(lambda:str(left).lower() in element("AddressBox").get_value().lower(),
            "rapid navigation history rollback did not preserve left folder")
 print("REAL_ASYNC_LAST_REQUEST_WINS_AND_HISTORY",True,flush=True)
 assert element("RightFiles").is_visible()
 # Verify the SECOND panel has its own selected tab, list and history;
 # navigation there MUST NOT replace the left panel. The visual pane-title
 # button is intentionally retired; activate through an actual file row when
 # available so UIA does not land on ListView whitespace/scroll chrome.
 right_surface=element("RightFiles")
 right_item=next((x for x in right_surface.descendants()
                  if x.element_info.control_type=="ListItem"),None)
 safe_click(right_item or right_surface)
 eventually(lambda:"오른쪽" in element("ActivePaneText").window_text(),
            "explicit right pane activation")
 rightaddr=element("AddressBox")
 rightaddr.set_edit_text(str(right))
 ensure_owned_focus()
 rightaddr.type_keys("{ENTER}",set_foreground=True)
 eventually(lambda:str(right).lower() in element("AddressBox").get_value().lower(),
            "right pane address entry")
 # Typed address updates before out-of-process Shell response; require real
 # rows. Full M2.6 owned integration also has theme/search/session workers, so
 # allow the same bounded native helper more time without accepting address
 # text alone as success.
 def right_helper_ready():
  return any(e.element_info.control_type=="ListItem" and
             "Secondary" in e.window_text()
             for e in element("RightFiles").descendants())
 try:
  eventually(right_helper_ready,
      "right helper did not deliver real independent pane entries",20)
 except AssertionError:
  print("RIGHT_HELPER_DIAGNOSTIC",
        element("StatusText").window_text(),
        element("AddressBox").get_value(),
        [e.window_text() for e in element("RightFiles").descendants()[:12]],
        flush=True)
  raise
 right_items=[e.window_text() for e in element("RightFiles").descendants()]
 left_items=[e.window_text() for e in element("LeftFiles").descendants()]
 assert any("Nested" in x for x in left_items),left_items[:10]
 safe_click(element("LeftFiles"))
 eventually(lambda:str(left).lower() in element("AddressBox").get_value().lower(),
            "left pane preserved while right navigation changed")
 print("REAL_WINUI_TWO_PANES_INDEPENDENT_PATHS_AND_FILES",True,flush=True)
 # Exercise the ACTUAL native Windows Shell namespace: This PC is
 # a virtual PIDL, not a std::filesystem directory. The new core must
 # accept the shell: alias, list Shell objects and preserve LEFT pane.
 safe_click(element("RightFiles"))
 eventually(lambda:"오른쪽" in element("ActivePaneText").window_text(),
            "right activation for virtual Shell folder")
 virtual=element("AddressBox")
 virtual.set_edit_text("shell:MyComputerFolder")
 ensure_owned_focus()
 virtual.type_keys("{ENTER}",set_foreground=True)
 virtual_started=time.monotonic()
 eventually(lambda:owned_virtual_drive_ready(element,p.pid),
            "native virtual Shell location did not publish owned drive rows",16)
 print("OWNED_VIRTUAL_SHELL_READY_SECONDS",
       round(time.monotonic()-virtual_started,2),flush=True)
 safe_click(element("LeftFiles"))
 eventually(lambda:str(left).lower() in element("AddressBox").get_value().lower()
   and any(row.element_info.control_type=="ListItem" and
           "Nested" in row.window_text()
           for row in element("LeftFiles").descendants()),
   "virtual Shell location replaced independent left pane")
 print("REAL_NATIVE_VIRTUAL_SHELL_THIS_PC_PIDL_AND_ENUMERATION",True,flush=True)
 # M2.6 shows the friendly label while the native model keeps the PIDL.
 # Verify the virtual location participated in the SAME tab history.
 safe_click(element("RightFiles"))
 eventually(lambda:"오른쪽" in element("ActivePaneText").window_text()
            and element("AddressBox").get_value()=="내 PC"
            and element("BackButton").is_enabled(),
            "native virtual Shell Back command not ready",12)
 safe_click(element("BackButton"))
 eventually(lambda:"오른쪽" in element("ActivePaneText").window_text()
            and str(right).lower()==element("AddressBox").get_value().lower()
            and _startup_status_category(element("StatusText").window_text())
                in ("loaded","recovered")
            and right_helper_ready(),
            "native virtual Shell Back did not recover preceding folder rows",16)
 print("REAL_NATIVE_VIRTUAL_TO_LOCAL_SHELL_HISTORY",True,flush=True)
 if loopback_unc:
  # Reject a nonexistent loopback share, without configuring SMB or touching
  # any real network resources, credentials or existing user folder.
  safe_click(element("RightFiles"))
  ensure_owned_focus()
  bad=element("AddressBox")
  if quoted_loopback_unc:
   bad.set_edit_text('  "'+r"\\127.0.0.1\flyexplorer-f06-owned-no-share"+'"  ')
  else:
   bad.set_edit_text(r"\\127.0.0.1\flyexplorer-m18-owned-no-share")
  ensure_owned_focus()
  bad.type_keys("{ENTER}",set_foreground=True)
  eventually(lambda:any(x in element("StatusText").window_text().lower()
      for x in ("네트워크 폴더에 접근할 수 없거나","4.5초씩 두 번 응답하지")),
      "owned loopback UNC error did not explain the failure",15)
  assert any("Secondary" in row.window_text()
      for row in element("RightFiles").descendants()),(
      "failed loopback UNC changed previously accepted right folder")
  print("REAL_WINUI_LOOPBACK_UNC_REJECTED_WITH_PRIOR_FOLDER_PRESERVED",
        element("StatusText").window_text(),flush=True)
  if quoted_loopback_unc:
   assert element("AddressBox").get_value().rstrip("\\/").casefold()==str(right).rstrip("\\/").casefold(),(
       "quoted UNC failure replaced the previously committed pane address")
   print("F06_QUOTED_LOOPBACK_UNC_FAIL_CLOSED_WITH_PRIOR_PANE=PASS",flush=True)
 if os.environ.get("FLY_OWNED_COMPACT_MONITOR_CASE")=="YES":
  # Reproduce the 720px work-area / y=78 / 634px free-height case
  # with this exact owned HWND; no desktop/user window is repositioned.
  assert os.environ.get("FLY_M19_OWNED_FEATURES")=="YES"
  assert u.GetSystemMetrics(0)>=1100 and u.GetSystemMetrics(1)>=740
  u.SetWindowPos.argtypes=[W.HWND,W.HWND,c.c_int,c.c_int,
                            c.c_int,c.c_int,W.UINT]
  assert u.SetWindowPos(hwnd,None,78,78,960,519,0x0014)
  eventually(lambda:abs(win.rectangle().height()-519)<=3,
             "owned compact-window placement did not take effect",5)
  print("M20_OWNED_COMPACT_PRE_M19",str(win.rectangle()),flush=True)
 if os.environ.get("FLY_M19_OWNED_FEATURES")=="YES":
  mark_gui_phase("M19","START")
  from test_m19_winui_features import run as run_m19
  run_m19(p=p,win=win,element=element,safe_click=safe_click,
          focus=ensure_owned_focus,eventually=eventually,
          ownedwindows=ownedwindows,
          left=left,right=right,inner=inner,
          owned=owned,localdata=localdata,env=env,exe=EXE)
  mark_gui_phase("M19","DONE")
  if os.environ.get("FLY_M19_OWNED_FEATURES_ONLY")=="YES":
   rect=win.rectangle()
   assert rect.width()>400 and rect.height()>260
   img=base/"m19-focused-real-gui.png"
   ImageGrab.grab(bbox=(rect.left,rect.top,rect.right,rect.bottom),
                  include_layered_windows=True).save(img)
   print("M19_FOCUSED_GUI_SCREENSHOT",img.name,
         "SIZE",rect.width(),rect.height(),flush=True)
   print("M19_FOCUSED_GUI_PASS",True,flush=True)
   raise SystemExit(0)
 # Diagnostic only: distinguish a post-M19 expanded-panel layout from
 # the same M20 native command test on an otherwise independent window.
 if os.environ.get("FLY_M20_OWNED_COLLAPSE_M19_PANELS")=="YES":
  assert os.environ.get("FLY_M19_OWNED_FEATURES")=="YES"
  for button,child in (("SearchPanelButton","SearchScopeBox"),
                       ("WorkspacePanelButton","WorkspaceFileBox")):
   if element(child).exists(timeout=.3):
    safe_click(element(button))
    eventually(lambda:not element(child).exists(timeout=.2),
      "owned M19 panel did not collapse: "+child,6)
  print("M20_TEST_OWNED_M19_PANELS_COLLAPSED",True,flush=True)
 if os.environ.get("FLY_F01_DISPLAY_GUI")=="YES":
  from test_f01_display_options_gui import run as run_f01
  run_f01(win=win,element=element,safe_click=safe_click,
          focus=ensure_owned_focus,eventually=eventually,
          base=base,owned=owned,left=left,right=right)
  if os.environ.get("FLY_F01_DISPLAY_ONLY")=="YES":
   print("F01_DISPLAY_FOCUSED_GUI_PASS",True,flush=True)
   raise SystemExit(0)
 if os.environ.get("FLY_M20_OWNED_SHELL")=="YES":
  if os.environ.get("FLY_OWNED_LAYOUT_DIAG")=="YES":
   observed=[]
   for key in ("SearchPanelButton","SearchScopeBox","WorkspacePanelButton",
               "ThisPCButton","SidebarView","LeftFiles","StatusText"):
    try:
     control=element(key).wrapper_object()
     observed.append((key,str(control.rectangle()),control.is_visible()))
    except Exception as err:
     observed.append((key,type(err).__name__))
   print("M20_PANEL_LAYOUT_PRETEST",str(win.rectangle()),observed,flush=True)
  mark_gui_phase("M20","START")
  from test_m20_shell_gui import run as m20_run
  m20_run(win=win,element=element,safe_click=safe_click,
          focus=ensure_owned_focus,eventually=eventually,owned=owned)
  mark_gui_phase("M20","DONE")
 if os.environ.get("FLY_V7_WINDOW_TABS")=="YES":
  mark_gui_phase("V7","START")
  from test_v7_window_tabs_gui import run as v7_tabs_run
  v7_tabs_run(win=win,element=element,safe_click=safe_click,
              focus=ensure_owned_focus,eventually=eventually,owned=owned,
              localdata=localdata,env=env,exe=EXE)
  mark_gui_phase("V7","DONE")
 if os.environ.get("FLY_M21_OWNED_FEATURES")=="YES":
  mark_gui_phase("M21","START")
  from test_m21_gui import run as m21_run
  m21_run(p=p,win=win,element=element,safe_click=safe_click,
          focus=ensure_owned_focus,eventually=eventually,
          left=left,right=right,localdata=localdata,env=env,exe=EXE)
  mark_gui_phase("M21","DONE")
 if os.environ.get("FLY_M22_OWNED_FEATURES")=="YES":
  mark_gui_phase("M22","START")
  from test_m22_gui import run as m22_run
  m22_run(win=win,element=element,safe_click=safe_click,
          focus=ensure_owned_focus,eventually=eventually,left=left,right=right)
  mark_gui_phase("M22","DONE")
 if os.environ.get("FLY_EP05_EXPLORER_HANDOFF")=="YES":
  assert os.environ.get("FLY_M22_OWNED_FEATURES")=="YES"
  mark_gui_phase("EP05","START")
  from test_ep05_explorer_handoff_gui import run as ep05_run
  ep05_run(win=win,element=element,focus=ensure_owned_focus,
           eventually=eventually,left=left,right=right,owned_pid=p.pid)
  mark_gui_phase("EP05","DONE")
 if os.environ.get("FLY_M23_OWNED_FEATURES")=="YES":
  mark_gui_phase("M23","START")
  from test_m23_gui import run as m23_run
  m23_run(win=win,element=element,safe_click=safe_click,
          focus=ensure_owned_focus,eventually=eventually,
          left=left,right=right,localdata=localdata,env=env,exe=EXE)
  mark_gui_phase("M23","DONE")
 safe_click(element("LeftFiles"))
 rect=win.rectangle()
 assert rect.width()>400 and rect.height()>260
 img=base/"migration-first-shell-real-gui.png"
 ImageGrab.grab(bbox=(rect.left,rect.top,rect.right,rect.bottom),
                include_layered_windows=True).save(img)
 print("ACTUAL_GUI_SCREENSHOT",img.name,"SIZE",rect.width(),rect.height(),flush=True)
 print("REAL_GUI_DPI",u.GetDpiForWindow(hwnd),flush=True)
except Exception as failure:
 # Capture the running test-owned application BEFORE cleanup closes it.
 # Evidence errors do not hide the original failure.
 try:
  startup_events = []
  # On a watcher failure, read the same path-free phases from ONLY the
  # spawned test-owned child; do not retry or inspect unrelated windows.
  watcher_failure = str(failure) in (
      "native directory watcher did not refresh the real WinUI ListView",
      "native watcher failed to remove deleted owned file",
  )
  if p is not None and (
      G01_INTEGRATED_STARTUP_ONLY or
      str(failure)=="UI-independent native core/helper was not active at startup" or
      watcher_failure
  ):
   # Failure-only, exact spawned PID; no user paths, attach, or new file I/O.
   startup_events = read_g01_owned_shared_phases(p.pid)
  evidence_dir = capture_failure(base=base, owned=owned, left=left, right=right,
                                 win=locals().get("win"), hwnd=hwnd,
                                 pid=p.pid if p else None, error=failure,
                                 startup_samples=locals().get("startup_samples"),
                                 startup_events=startup_events)
  print("GUI_FAILURE_EVIDENCE_DIR", evidence_dir, flush=True)
 except Exception as capture_error:
  print("GUI_FAILURE_EVIDENCE_ERROR", type(capture_error).__name__, flush=True)
 raise
finally:
 if p and p.poll() is None:
  if hwnd:u.PostMessageW(hwnd,0x10,0,0)
  try:p.wait(timeout=13)
  except subprocess.TimeoutExpired:
   # G01: preserve a bounded stack/context from this exact owned process
   # before terminating it; capture errors must not mask the shutdown hang.
   evidence=capture_owned_dump(p, EXE, owned / "shutdown-evidence")
   print("OWNED_SHELL_SHUTDOWN_DUMP",evidence,flush=True)
   p.terminate();p.wait(timeout=5)
   raise RuntimeError("owned WinUI3 shell did not close normally")
 print("OWNED_WINUI_SHELL_EXIT",p.returncode if p else None,flush=True)
 if os.environ.get("FLY_PX12_VISUAL_COMPARE_ONLY")=="YES":
  # A failed WinUI shutdown must remain a GUI failure, but must not skip
  # the independent legacy-user-profile check or leave synthetic files.
  # This recovery path is strictly limited to the PX12 visual fixture.
  try:
   assert_legacy_profile_unchanged(REAL_CONF,ORIGINAL_PROFILE)
   print("LEGACY_USER_PROFILE_SENTINEL_UNCHANGED",True,
         "PRESENT",ORIGINAL_PROFILE_PRESENT,flush=True)
   if ORIGINAL_PROFILE_PRESENT==6:
    print("ORIGINAL_SIX_USER_CONFIG_SHA256_IDENTICAL",True,flush=True)
   else:
    print("ORIGINAL_SIX_USER_CONFIG_SHA256_IDENTICAL","NOT_APPLICABLE",
          "PRESENT",ORIGINAL_PROFILE_PRESENT,flush=True)
  finally:
   assert owned.parent==base and owned.name.startswith("shell-owned-")
   assert not owned.is_symlink() and not base.is_symlink()
   # Refuse any nested symlink or junction: only owned disposable files
   # may be retired; unrelated directories are never accepted.
   for current,folders,files in os.walk(owned,followlinks=False):
    for name in folders+files:
     assert not (Path(current)/name).is_symlink()
   shutil.rmtree(owned)
   print("OWNED_SYNTHETIC_FIXTURE_REMOVED",True,flush=True)
  assert p and p.returncode==0, "owned PX12 visual app exited abnormally"
 else:
  assert p and p.returncode==0
  assert_legacy_profile_unchanged(REAL_CONF,ORIGINAL_PROFILE)
  print("LEGACY_USER_PROFILE_SENTINEL_UNCHANGED",True,
        "PRESENT",ORIGINAL_PROFILE_PRESENT,flush=True)
  if ORIGINAL_PROFILE_PRESENT==6:
   print("ORIGINAL_SIX_USER_CONFIG_SHA256_IDENTICAL",True,flush=True)
  else:
   print("ORIGINAL_SIX_USER_CONFIG_SHA256_IDENTICAL","NOT_APPLICABLE",
         "PRESENT",ORIGINAL_PROFILE_PRESENT,flush=True)
  assert owned.parent==base and owned.name.startswith("shell-owned-")
  shutil.rmtree(owned)
  print("OWNED_SYNTHETIC_FIXTURE_REMOVED",True,flush=True)
