# -*- coding: utf-8 -*-
"""Windows에서 실제 화면(tkinter)을 띄워 주요 기능을 자동으로 점검합니다.
GitHub Actions(ci.yml)에서 실행:  python tests/smoke_test.py
"""
import os
import sys
import time
import faulthandler
faulthandler.enable()
import queue
import tempfile
import tkinter as tk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.argv = [sys.argv[0]]

try:
    import pymupdf as fitz  # noqa: E402
except ImportError:
    import fitz  # noqa: E402
import smartpdfeditor as S  # noqa: E402

TMP = tempfile.mkdtemp(prefix="spe_")
S.CONF_DIR = os.path.join(TMP, "conf")
S.CONF_FILE = os.path.join(S.CONF_DIR, "settings.json")
S.AD_CACHE = os.path.join(S.CONF_DIR, "ad_cache")
S.RECOVER_DIR = os.path.join(S.CONF_DIR, "recovery")
S.AD_URL = "https://127.0.0.1:9/none.json"   # 광고 서버는 점검에서 제외 (실패해도 조용히 넘어가야 함)
base_threads = 0
S.UPDATE_API = ""   # 새 버전 확인은 점검에서 실제로 하지 않음
stats_sent = []   # 사용 통계는 실제로 보내지 않고 기록만 (점검이 설치 수에 섞이지 않게)
S.stats_call = lambda url, method, body: stats_sent.append((url, method, body))

errors = []
step_name = ["시작"]


def step(name):
    step_name[0] = name
    print(f"· {name}", flush=True)


# 대화상자는 막지 않도록 자동 응답
def _fail(kind):
    return lambda *a, **k: errors.append(f"[{step_name[0]}] {kind}: {a}")


S.messagebox.showerror = _fail("showerror")
S.messagebox.showwarning = _fail("showwarning")
S.messagebox.showinfo = lambda *a, **k: print("   (info)", a[1] if len(a) > 1 else a)
S.messagebox.askyesno = lambda *a, **k: True
S.messagebox.askyesnocancel = lambda *a, **k: False
S.ask_text = lambda parent, title, prompt, initial="": initial   # 이름 입력창은 기본값 그대로


def make_pdf(path, rotate_second=True):
    d = fitz.open()
    p1 = d.new_page()
    p1.insert_text((72, 100), "Hello World", fontsize=14)
    p1.insert_text((72, 140), "Second line here", fontsize=12)
    p2 = d.new_page()
    p2.insert_text((72, 100), "Rotated page text", fontsize=14)
    if rotate_second:
        p2.set_rotation(90)
    p3 = d.new_page(width=842, height=595)
    p3.insert_text((72, 100), "Landscape page", fontsize=14)
    d.save(path)
    d.close()


def pump(sec=0.3):
    end = time.time() + sec
    while time.time() < end:
        root.update()
        time.sleep(0.01)


SHOTS = os.path.join(ROOT, "screenshots")


def shot(name):
    """화면 모습 확인용 스크린샷 (Actions의 Artifacts에서 볼 수 있음)"""
    try:
        from PIL import ImageGrab
        pump(0.4)
        root.lift()
        x, y = root.winfo_rootx(), root.winfo_rooty()
        os.makedirs(SHOTS, exist_ok=True)
        ImageGrab.grab(bbox=(x, y, x + root.winfo_width(), y + root.winfo_height()), all_screens=True).save(
            os.path.join(SHOTS, name + ".png"))
    except Exception as ex:
        print("   (스크린샷 생략:", ex, ")")


def check(cond, msg):
    if not cond:
        errors.append(f"[{step_name[0]}] 실패: {msg}")
        print("   ✗", msg, flush=True)


pdf1 = os.path.join(TMP, "sample1.pdf")
pdf2 = os.path.join(TMP, "sample2.pdf")
make_pdf(pdf1)
make_pdf(pdf2, rotate_second=False)

root = tk.Tk()
root.report_callback_exception = lambda et, ev, tb: errors.append(
    f"[{step_name[0]}] 콜백 오류: {et.__name__}: {ev}")

step("프로그램 시작 + 파일 열기")
base_threads = S.threading.active_count()
app = S.App(root, [pdf1], listen=False)
root.geometry("1000x690+0+0")
root.deiconify()
root.lift()
pump(1.0)
check(len(app.tabs) == 1, "탭 1개")
check(app.doc is not None and len(app.doc) == 3, "3쪽 문서")
check(len(app.imgs) > 0, "화면에 쪽이 그려짐")
check(len(getattr(app, "_app_icons", [])) == 4, "프로그램 아이콘(제목줄·작업표시줄)")

step("메뉴와 도구가 한 줄 · 쪽 이동/확대는 아래 상태줄")
labels = [l_.cget("text") for l_, _ in app.menubar.items]
check(labels == ["파일", "편집", "보기", "도구", "페이지", "즐겨찾기", "설정", "도움말"], f"메뉴 {labels}")
check(app.menubar.master is app.bar, "메뉴가 도구줄과 같은 줄")
check(str(app._page_entry.winfo_toplevel()) == "." and app._page_entry.master.master is app.sbar, "쪽 번호 칸은 아래 상태줄")
check(int(app._page_entry.master.grid_info()["column"]) == 1, "상태줄 가운데부터 오른쪽")

step("보기 방식 / 맞춤")
for _, label, _ in S.VIEWS:
    app.view_var.set(label)
    app.on_view()
    pump(0.2)
    check(len(app.slots) > 0, f"{label} 배치")
for fit in ("width", "height", "custom"):
    app.fit.set(fit)
    app.on_fit()
    pump(0.2)
app.view_var.set(S.VIEW_LABEL["cont"])
app.on_view()
app.fit.set("width")
app.on_fit()
pump(0.3)

step("휠 스크롤 (마우스 위치 기준)")
class Ev:  # noqa: E302
    pass
ev = Ev()
ev.x_root = app.cv.winfo_rootx() + app.cv.winfo_width() // 2
ev.y_root = app.cv.winfo_rooty() + app.cv.winfo_height() // 2
ev.delta, ev.state = -120, 0
top0 = app.cv.yview()[0]
if root.winfo_containing(ev.x_root, ev.y_root) is not app.cv:
    print("   (이 환경은 창 위치 확인이 안 되어 휠 신호를 직접 전달)")
    for _ in range(5):
        app.on_wheel(ev)
else:
    for _ in range(5):
        app.route_wheel(ev)
pump(0.2)
check(app.cv.yview()[0] > top0, "휠로 아래로 이동")
app.wheel_page.set(True)
pg0 = app.page_no
app._wheel_t = 0
app.wheel_step(1)
pump(0.2)
check(app.page_no != pg0 or pg0 == len(app.doc) - 1, "휠 한 칸 = 한 쪽")
app.wheel_page.set(False)
app.goto(0)
pump(0.2)

shot("1_viewer_mode")
step("아래 상태줄 보기 아이콘")
check(len(app.view_icons) == 5, "보기 방식 아이콘 5개")

step("뷰어 모드 글자 선택 → 북마크 이름")
app.app_mode.set("view")
app.set_app_mode()
w = app.words_for(0)
check(len(w) > 3, "단어 목록")
app.select_text(0, fitz.Point(70, 95), fitz.Point(200, 95))
check(app.sel and app.sel["text"].startswith("Hello"), f"선택 글자: {app.sel and app.sel['text']!r}")
check(len(app.cv.find_withtag("tsel")) > 0, "선택 표시")
shot("2_text_selected")
app.copy_selection()
check(root.clipboard_get().startswith("Hello"), "Ctrl+C 복사")
_ask = S.ask_text
S.ask_text = lambda *a, **k: errors.append("선택한 글자로 북마크할 때 이름 창이 뜸") or "x"
bm = app.new_bookmark()
S.ask_text = _ask
check(bm and bm["name"].startswith("Hello") and bm["page"] == 0 and "pos" in bm, f"북마크: {bm}")
app.select_text(0, fitz.Point(70, 95), fitz.Point(200, 140))
check("\n" in app.sel["text"], "여러 줄 선택")
n_hl = len(list(app.doc[0].annots()))
app.mark_selection()
check(len(list(app.doc[0].annots())) == n_hl + 1, "선택 글자 색칠")
app.do_undo()
app.clear_selection()
app.dirty = False
app.goto(0, 0.5)
pump(0.2)

step("좁은 창에서도 도구줄 한 줄 고정")
app.fit_toolbar()
pump(0.2)
in2 = str(app.toolarea.pack_info().get("in")) == str(app.bar2)
check(not in2, "1000px 창에서도 도구 버튼이 둘째 줄로 내려가지 않음")
root.geometry("1900x690+0+0")
pump(0.3)
app.fit_toolbar()
pump(0.2)
if root.winfo_width() >= 1500:
    check(str(app.toolarea.pack_info().get("in")) == str(app.bar), "넓은 창에서는 한 줄")
else:
    print("   (이 화면은 넓은 창을 만들 수 없어 한 줄 확인은 생략)")
root.geometry("1000x690+0+0")
pump(0.3)
app.fit_toolbar()
pump(0.2)

step("뷰어 / 편집 모드")
app.app_mode.set("view")
app.set_app_mode()
check(app.toolbtns.winfo_manager() != "", "뷰어 모드에서도 도구 버튼 표시")
check(app.mode.get() == "", "뷰어 모드에서는 눌린 도구 없음")
check(app.optbox.winfo_manager() == "", "뷰어 모드에서 도구 옵션 숨김")
app.pick_tool("mark")
check(app.app_mode.get() == "edit" and app.mode.get() == "mark", "뷰어 모드에서 도구 누르면 편집 모드로")
app.app_mode.set("view")
app.set_app_mode()
app.app_mode.set("edit")
app.set_app_mode()
pump(0.2)
check(app.toolbtns.winfo_manager() != "", "편집 모드에서 도구 표시")
for k, _ in S.TOOLS:
    app.pick_tool(k)
    pump(0.05)
app.pick_tool("shape")
shot("3_edit_mode_shape_tool")
app.pick_tool("edit")

step("글자 수정 (한글)")
items = app.items_for(0)
it = next((i for i in items if "Hello" in i["text"]), None)
check(it is not None, "편집칸 찾기")
if it:
    app.page_no = 0
    app.push_undo()
    app.apply_edits(app.doc[0], [(it["rect"], it["origin"], it["size"], it["color"], False, "안녕 World 테스트")])
    app.dirty = True
    app.render()
    pump(0.2)
    txt = app.doc[0].get_text()
    check("안녕" in txt and "Hello" not in txt, f"수정 결과: {txt[:40]!r}")
    check("●" in app.tabbar.tab(app.tab.frame, "text"), "수정 표시(●)")

step("되돌리기")
app.do_undo()
pump(0.2)
check("Hello" in app.doc[0].get_text(), "되돌린 뒤 원래 글자")

step("긴 글자로 고쳐도 크기 유지 (오른쪽 빈 자리 사용)")
if it:
    app.push_undo()
    long_ = "Hello World 길게 늘려서 쓰는 글자"
    app.apply_edits(app.doc[0], [(it["rect"], it["origin"], it["size"], it["color"], False, long_)])
    sz_ = [sp["size"] for b_ in app.doc[0].get_text("dict")["blocks"] if b_.get("lines")
           for l_ in b_["lines"] for sp in l_["spans"] if "길게" in sp["text"] or "Hello" in sp["text"]]
    check(bool(sz_) and min(sz_) >= it["size"] * 0.95, f"글자 크기 유지: 원래 {it['size']:.1f} → {sz_}")
    app.do_undo()
    pump(0.2)

step("찾아 바꾸기 핵심 (회전된 쪽 포함)")
page = app.doc[1]
with S.unrotated(page):
    hits = page.search_for("Rotated")
check(len(hits) == 1, "회전된 쪽에서 찾기")

step("색칠 / 감추기 / 도형 / 지우개")
app.page_no = 0
r = app.items_for(0)[0]["rect"]
n0 = len(list(app.doc[0].annots()))
print("   - 색칠", flush=True)
app.do_area("mark", r)
check(len(list(app.doc[0].annots())) == n0 + 1, "색칠 주석 추가")
for kind in S.SHAPES:
    print("   - 도형", kind, flush=True)
    app.shape_kind.set(kind)
    app.do_shape(fitz.Point(100, 300), fitz.Point(200, 380))
check(len(list(app.doc[0].annots())) == n0 + 1 + len(S.SHAPES), f"도형 {len(S.SHAPES)}종 추가")
pg0 = app.doc[0]
kinds = [a.type[1] for a in pg0.annots()]
del pg0
check("Polygon" in kinds, f"삼각형 = 다각형 주석 {kinds}")
check(kinds.count("Circle") == 2, "원 + 타원")

step("편집해도 화면 전체를 지우지 않음 (번쩍임 없음)")
app.goto(0)
pump(0.3)
before_ids = app.cv.find_withtag("img0")
bg_ids = app.cv.find_withtag("bg")
app.page_no = 0
app.do_shape(fitz.Point(100, 450), fitz.Point(160, 500))
after_ids = app.cv.find_withtag("img0")
check(before_ids and before_ids == after_ids, f"쪽 그림은 그 자리에서 교체 {before_ids} → {after_ids}")
check(app.cv.find_withtag("bg") == bg_ids, "쪽 배경을 다시 만들지 않음")
app.do_undo()
app.page_no = 1
print("   - 회전된 쪽 색칠", flush=True)
app.do_area("mark", fitz.Rect(60, 80, 300, 110))   # 회전된 쪽
app.page_no = 0
second = next(i for i in app.items_for(0) if "Second" in i["text"])
print("   - 감추기", flush=True)
app.do_area("hide", second["rect"])
check("Second" not in app.doc[0].get_text(), "감추기 = 실제 삭제")
pg0 = app.doc[0]                      # 주석을 읽는 동안 쪽 객체를 붙잡아 둠 (PyMuPDF 규칙)
c = fitz.Rect(next(pg0.annots()).rect)
del pg0
app.page_no = 0
print("   - 지우개", flush=True)
app.erase_at(fitz.Point((c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2))
check(len(list(app.doc[0].annots())) == n0 + len(S.SHAPES), "지우개로 하나 삭제")

step("메모를 오른쪽에 펼쳐 보기")
app.view_var.set(S.VIEW_LABEL["cont"])
app.on_view()
pg0 = app.doc[0]
pg0.add_text_annot((300, 300), "오른쪽에 보이는 메모입니다.\n두 번째 줄")
pg0.add_text_annot((420, 320), "두 번째 메모")
del pg0
app.render(goto=0)
pump(0.4)
check(app._memo_pages == {0}, f"메모 있는 쪽 {app._memo_pages}")
check(len(app.cv.find_withtag("memo0")) >= 2, "쪽 오른쪽에 메모 쪽지")
x, y, w, h = app.slots[0]
check(x + w + S.MEMO_W <= float(app.cv.cget("scrollregion").split()[2]) + 1, "메모 칸 자리 확보")
shot("5_memo_side")
app.memo_side.set(False)
app.render()
check(len(app.cv.find_withtag("memo")) == 0, "메모 펼쳐 보기 끄기")
app.memo_side.set(True)
app.render()

step("전체 쪽 회전")
before = [app.doc[i].rotation for i in range(len(app.doc))]
app.rotate_all(90)
after = [app.doc[i].rotation for i in range(len(app.doc))]
check(all((b + 90) % 360 == a for b, a in zip(before, after)), f"전체 회전 {before} → {after}")
app.do_undo()
check([app.doc[i].rotation for i in range(len(app.doc))] == before, "전체 회전 되돌리기")

step("이 파일에서 찾기 (Ctrl+F)")
app.focus_search("file")
sp = app.search_panel
check(sp.scope.get() == "file" and sp.folder_box.winfo_manager() == "", "기본은 이 파일에서")
sp.query.set("page")
sp.toggle()
end = time.time() + 15
while sp.running and time.time() < end:
    pump(0.05)
check(len(sp.hits) >= 2, f"찾은 곳 {len(sp.hits)}")
check(app.sel and app.sel["text"] == "page", "찾은 곳 표시")
i0 = sp.hit_idx
sp.step(1)
check(sp.hit_idx == (i0 + 1) % len(sp.hits), "다음 찾기")
sp.toggle()          # 같은 검색어로 다시 Enter → 다음
check(sp.hit_idx == (i0 + 2) % len(sp.hits), "Enter = 다음")
shot("7_find_in_file")
app.clear_selection()

step("본문 메모 (글상자) 붙이기·옮기기·고치기")
check(app.limit("recent_max") == 200, "최근 파일 기본 200개")
app.memo_style.set("box")
app.view_var.set(S.VIEW_LABEL["cont"])
app.on_view()
app.goto(0)
pump(0.3)
app.page_no = 0
_md = app.memo_dialog
app.memo_dialog = lambda initial="", existing=False: ("save", "본문에 보이는 메모\n두 번째 줄")
sx0, sy0, sw0, sh0 = app.slots[0]
app.memo_at(app.canvas_to_page(0, sx0 + 60, sy0 + 300), (sx0 + 60, sy0 + 300))
pg0 = app.doc[0]
ft = [(a.xref, fitz.Rect(a.rect), a.info.get("content")) for a in pg0.annots(types=[fitz.PDF_ANNOT_FREE_TEXT])]
txt0 = pg0.get_text()
del pg0
check(len(ft) == 1 and "본문에 보이는 메모" in ft[0][2], f"글상자 메모 {ft}")
check("본문에 보이는 메모" in txt0, "본문 글자로 들어감 (검색 가능)")
pg0 = app.doc[0]
subj = [a.info.get("subject", "") for a in pg0.annots(types=[fitz.PDF_ANNOT_FREE_TEXT])]
del pg0
anc = S.parse_anchor(subj[0]) if subj else None
want = app.canvas_to_page(0, sx0 + 60, sy0 + 300)
check(anc is not None and abs(anc.x - want.x) < 1 and abs(anc.y - want.y) < 1, f"원래 위치 기록 {subj}")
check(len(app.cv.find_withtag("memolink0")) >= 2, "원래 위치 점 + 연결선")
shot("9_memo_box")
if ft:
    xref, r0, _ = ft[0]
    app.move_memo(0, xref, r0, 80, 40)
    pg0 = app.doc[0]
    r1 = fitz.Rect(pg0.load_annot(xref).rect)
    del pg0
    check(abs((r1.x0 - r0.x0) - 80 / app.zoom) < 2 and abs((r1.y0 - r0.y0) - 40 / app.zoom) < 2, f"메모 옮기기 {r0} → {r1}")
    app.memo_dialog = lambda initial="", existing=False: ("save", "고친 메모 내용")
    app.memo_at(fitz.Point((r1.x0 + r1.x1) / 2, (r1.y0 + r1.y1) / 2))
    pg0 = app.doc[0]
    contents = [a.info.get("content") for a in pg0.annots(types=[fitz.PDF_ANNOT_FREE_TEXT])]
    del pg0
    check(contents == ["고친 메모 내용"], f"메모 고치기 {contents}")
    pg0 = app.doc[0]
    subj2 = [a.info.get("subject", "") for a in pg0.annots(types=[fitz.PDF_ANNOT_FREE_TEXT])]
    del pg0
    check(subj2 == subj, "옮기고 고쳐도 원래 위치 연결 유지")
    check(len(app.cv.find_withtag("memolink0")) >= 2, "옮긴 뒤에도 연결선")
    shot("9_memo_box_moved")
app.page_no = 1          # 회전된 쪽
sx1, sy1, _, _ = app.slots[1]
app.memo_dialog = lambda initial="", existing=False: ("save", "회전된 쪽 메모")
app.memo_at(app.canvas_to_page(1, sx1 + 40, sy1 + 40), (sx1 + 40, sy1 + 40))
pg1 = app.doc[1]
n1 = len(list(pg1.annots(types=[fitz.PDF_ANNOT_FREE_TEXT])))
del pg1
check(n1 == 1, "회전된 쪽에도 메모")
app.memo_dialog = _md
app.do_undo(); app.do_undo(); app.do_undo(); app.do_undo()

step("회전 / 쪽 범위")
rot = app.doc[2].rotation
app.rotate_pages([2], 90)
check(app.doc[2].rotation == (rot + 90) % 360, "회전")
check(S.parse_pages("3, 1-2", 3) == [2, 0, 1], "쪽 번호 해석")

step("캡쳐")
app.cap_preview.set(True)
app.capture(0, fitz.Rect(50, 50, 300, 200))
app.capture(1, None)
pump(0.3)

step("저장")
out = os.path.join(TMP, "edited.pdf")
app.doc.save(out)
check(os.path.getsize(out) > 0, "저장 파일")
app.dirty = False

step("탭 / 새 파일 / 최근 파일")
app.open_file(pdf2)
pump(0.3)
app.view_var.set(S.VIEW_LABEL["cont2"])
app.on_view()
shot("4_two_tabs_2pages")
check(len(app.tabs) == 2, "탭 2개")
app.open_file(pdf1)
check(len(app.tabs) == 2 and app.path == os.path.abspath(pdf1), "이미 열린 파일은 그 탭으로")
app.next_tab(1)
pump(0.2)
check(app.path == os.path.abspath(pdf2), "탭 이동")
check(os.path.abspath(pdf2) in app.conf["recent"], "최근 파일 기록")
check(len(app.recent_panel.tv.get_children()) >= 2, "최근 패널 목록")
step("탭 × 버튼으로 닫기")
st_ = S.ttk.Style(root)
check(any("tabclose" in n for n in st_.element_names()), "× 그림 요소")
pump(0.3)
spot = None
for yy in range(2, 30, 3):
    for xx in range(0, 600, 2):
        if "tabclose" in app.tabbar.identify(xx, yy):
            spot = (xx, yy)
            break
    if spot:
        break
check(spot is not None, "탭에서 × 위치 찾기")
if spot:
    ev = Ev()
    ev.x, ev.y = spot
    idx = app.tabbar.index(f"@{spot[0]},{spot[1]}")
    app.tabs[idx]._dirty = False
    app.on_tab_press(ev)
    app.on_tab_release(ev)
    pump(0.2)
    check(len(app.tabs) == 1, "× 눌러서 탭 닫기")
else:
    app.close_tab(app.tab)

step("즐겨찾기 / 북마크 / 개수 제한")
app.conf["favorites"].append({"type": "file", "name": "a", "path": pdf1, "added": 1})
app.conf["prefs"]["fav_max"] = 1
check(app.ensure_room("favorites") is True and S.count_items(app.conf["favorites"]) == 0, "가장 오래된 항목 정리")
app.conf["prefs"]["fav_max"] = 100
node = app.new_favorite()
check(node and node["path"] == app.path, "즐겨찾기 항목")

step("즐겨찾기·북마크 × 버튼 / 오른쪽 클릭 메뉴")
fp = app.fav_panel
fp.data.extend([{"type": "file", "name": "지울 파일", "path": pdf1},
                {"type": "folder", "name": "빈 폴더", "children": []},
                {"type": "file", "name": "이름 바꿀 파일", "path": pdf2}])
fp.refresh()
app.side.select(fp)
pump(0.3)
n0 = len(fp.data)
iid = next(k for k, v in fp.map.items() if v[0]["name"] == "지울 파일")
fp.tv.see(iid)
pump(0.1)
bb = fp.tv.bbox(iid, "x")
check(bool(bb) and fp.tv.set(iid, "x") == "✕", "줄 끝 × 표시")
if bb:
    ev = Ev()
    ev.x, ev.y = bb[0] + bb[2] // 2, bb[1] + bb[3] // 2
    fp._press(ev)
    fp._release(ev)
    check(len(fp.data) == n0 - 1 and all(n.get("name") != "지울 파일" for n in fp.data), "× 눌러 바로 삭제")
iid = next(k for k, v in fp.map.items() if v[0]["name"] == "빈 폴더")
fp.delete(iid, ask=False)
check(all(n.get("name") != "빈 폴더" for n in fp.data), "빈 폴더 × 삭제")
iid = next(k for k, v in fp.map.items() if v[0]["name"] == "이름 바꿀 파일")
fp.tv.selection_set(iid)
_ask = S.ask_text
S.ask_text = lambda *a, **k: "바뀐 이름"
fp.rename()
S.ask_text = _ask
check(any(n.get("name") == "바뀐 이름" for n in fp.data), "이름 바꾸기")
check(hasattr(fp, "_context"), "오른쪽 클릭 메뉴")

step("여러 개 선택해서 한꺼번에 삭제")
fp.data[:] = [{"type": "file", "name": f"파일{i}", "path": pdf1} for i in range(4)] + \
    [{"type": "folder", "name": "묶음", "children": [{"type": "file", "name": "안쪽", "path": pdf2}]}]
fp.refresh()
by = {v[0]["name"]: k for k, v in fp.map.items()}
fp.tv.selection_set([by["파일0"], by["파일2"], by["묶음"], by["안쪽"]])
check(len(fp.selected_all()) == 3, "폴더 안 항목은 폴더와 함께 (중복 제외)")
fp.delete()
names = [n["name"] for n in fp.data]
check(names == ["파일1", "파일3"], f"여러 개 삭제 결과 {names}")
fp.select_all()
check(len(fp.tv.selection()) == 2, "Ctrl+A 전체 선택")
fp.delete()
check(fp.data == [], "전체 삭제")

step("즐겨찾기·북마크·최근 목록 검색")
fp.data[:] = [{"type": "file", "name": "예산 보고서", "path": "C:/문서/2026/예산.pdf"},
              {"type": "file", "name": "회의록", "path": "C:/문서/회의/1월.pdf"},
              {"type": "folder", "name": "계약", "children": [
                  {"type": "file", "name": "근로계약서", "path": "C:/계약/근로.pdf"},
                  {"type": "file", "name": "임대차", "path": "C:/계약/임대.pdf"}]}]
fp.refresh()
fp.filter.var.set("계약서")
pump(0.1)
names = [fp.map[i][0]["name"] for i in fp.map]
check(names == ["계약", "근로계약서"], f"폴더 안 항목 찾기 {names}")
fp.filter.var.set("문서 2026")
pump(0.1)
names = [fp.map[i][0]["name"] for i in fp.map]
check(names == ["예산 보고서"], f"경로로·여러 낱말 찾기 {names}")
check(fp.filter.count.cget("text") == "1개/4", f"찾은 개수 표시 {fp.filter.count.cget('text')}")
fp.filter.clear()
pump(0.1)
check(len(fp.map) == 5, "검색 지우면 전체")
bp = app.bm_panel
bp.scope_all.set(True)          # 이 점검은 모든 파일 북마크에서 찾기
bp.data[:] = [{"type": "mark", "name": "중요 표", "path": pdf1, "page": 11},
              {"type": "mark", "name": "결론", "path": pdf1, "page": 2}]
bp.refresh()
bp.filter.var.set("12쪽")
pump(0.1)
check([bp.map[i][0]["name"] for i in bp.map] == ["중요 표"], "북마크 쪽 번호로 찾기")

bp.filter.clear()
bp.scope_all.set(False)
rp = app.recent_panel
rp.refresh()
total = len(rp.tv.get_children())
rp.filter.var.set("sample2")
pump(0.1)
check(len(rp.tv.get_children()) == 1 and total >= 2, f"최근 파일 찾기 {total}→{len(rp.tv.get_children())}")
rp.filter.clear()
fp.data[:] = []
bp.data[:] = []
fp.refresh()
bp.refresh()
shot("8_favorites_x")

step("찾기는 이 파일에서만")
sp = app.search_panel
app.focus_search("folder")
check(sp.scope.get() == "file" and sp.folder_box.winfo_manager() == "", "폴더에서 찾기 없음 (항상 이 파일에서)")

step("설정 / 사용방법 / 정보 창")
root.event_generate("<Motion>", warp=True, x=300, y=200)
pump(0.1)
app.settings_dialog()
app.show_help()
app.show_about()
pump(0.4)
check(len(S.HELP_SECTIONS) >= 10, "사용방법 목차")
app._help_goto(4)
pump(0.3)
try:
    from PIL import ImageGrab
    hw = app._help
    hw.lift(); pump(0.4)
    x, y = hw.winfo_rootx(), hw.winfo_rooty()
    os.makedirs(SHOTS, exist_ok=True)
    ImageGrab.grab(bbox=(x, y, x + hw.winfo_width(), y + hw.winfo_height()), all_screens=True).save(
        os.path.join(SHOTS, "10_help.png"))
except Exception as ex:
    print("   (도움말 스크린샷 생략:", ex, ")")
pops = [w for w in root.winfo_children() if isinstance(w, S.Popup)]
check(len(pops) >= 3 and all(w.winfo_viewable() for w in pops), "팝업창 표시")
px, py = root.winfo_pointerx(), root.winfo_pointery()
near = [w for w in pops if abs(w.winfo_rootx() - px) < 400 and abs(w.winfo_rooty() - py) < 400]
check(len(near) >= 1, f"팝업이 마우스 근처에 ({px},{py})")
for w in root.winfo_children():
    if isinstance(w, tk.Toplevel):
        w.destroy()

step("색상표")
app.pick_tool("mark")
pump(0.2)
pop = app.palette_popup(app.swatch, app.set_color)
pump(0.2)
cells = [w for fr in pop.winfo_children() for w in fr.winfo_children() if w.cget("text") == ""]
check(len(cells) == 24, f"색상표 {len(cells)}색")
shot("6_palette")
pop.destroy()
app.set_color("#ce93d8")
check(app.swatch.cget("bg") == "#ce93d8", "색칠 색 바뀜")

step("아이콘")
check(len(app.icon_users) >= 25, f"아이콘 {len(app.icon_users)}개")
check(app.tool_rbs["mark"].cget("image") != "", "도구 아이콘")

step("화면 꾸미기 (테마 · 글꼴 · 배경 그림)")
app.view_var.set(S.VIEW_LABEL["cont"])
app.on_view()
app.app_mode.set("edit")
app.set_app_mode()
st = S.ttk.Style(root)
for key in S.THEMES:
    app.set_preset(key)
    pump(0.2)
    check(app.cv.cget("bg").lower() == S.THEMES[key]["canvas"], f"{key} 문서 배경 색")
    if key in ("clip", "light"):
        check(str(st.lookup("Top.TFrame", "background")).lower() == S.THEMES[key]["bg"], f"{key}: 도구줄에 테마 색")
        check(str(st.lookup("TFrame", "background")).lower() == S.NEUTRAL["bg"], f"{key}: 아래쪽은 기본 색")
    if key == "dark":
        check(str(st.lookup("TFrame", "background")).lower() == S.THEMES["dark"]["bg"], "어둡게: 전체 적용")
    shot(f"theme_{key}")
wall = os.path.join(TMP, "wall.png")
with open(wall, "wb") as f:
    f.write(__import__("base64").b64decode("".join(S.LOGO_PNG)))
app.settings_dialog()
dlg, tv, preset_name, ok, cancel = app._settings_dlg
preset_name.set(S.THEMES["clip"]["name"])
tv["font_family"].set("굴림")
tv["font_size"].set("11")
tv["canvas"].set("#336699")
tv["wall"].set(wall)
ok()
pump(0.4)
check(S.tkfont.nametofont("TkDefaultFont").cget("size") == 11, "글자 크기 적용")
check(app.cv.cget("bg").lower() == "#336699", "직접 고른 배경 색")
check(len(app.cv.find_withtag("wall")) == 1, "배경 그림 표시")
check(app.conf["prefs"]["theme"]["wall"] == wall, "테마 설정 저장")
shot("theme_custom_wall")
app.settings_dialog()
shot("settings_quick")
wp = S.wall_preset_path("하늘")
check(os.path.exists(wp) and os.path.getsize(wp) > 10000, "기본 배경 그림 꺼내기")
app._settings_dlg[1]["wall"].set(wp)
app._settings_dlg[3]()      # 저장
pump(0.4)
check(len(app.cv.find_withtag("wall")) == 1, "기본 배경 그림 표시")
shot("theme_builtin_wall")
check(len(S.PHOTO_WALLS) >= 6, "기본 배경 사진 들어 있음")
pp = S.photo_wall_path(S.PHOTO_WALLS[0][0])
check(os.path.exists(pp) and os.path.getsize(pp) > 50000, "기본 배경 사진 꺼내기")
app.settings_dialog()
app._settings_dlg[1]["wall"].set(pp)
app._settings_dlg[3]()
pump(0.4)
check(len(app.cv.find_withtag("wall")) == 1, "기본 배경 사진 표시")
shot("theme_photo_wall")
app.settings_dialog()
app._settings_dlg[4]()      # 취소
app.theme.update(font_size=9, wall="", canvas="")
app.set_preset("clip")
pump(0.2)

step("프로그램 하나만 실행 (파일 넘기기)")
q = queue.Queue()
srv = S.start_ipc_server(q)
check(srv is not None, "대기 시작")
check(S.send_to_running([pdf1]), "파일 보내기")
check(q.get(timeout=3) == [pdf1], "파일 받기")
srv.close()

step("광고 처리")
logo = __import__("base64").b64decode("".join(S.LOGO_PNG))
app.apply_ads({"interval": 5, "ads": [{"data": logo, "link": "https://smartgong.kr", "until": ""},
                                      {"data": b"broken", "link": "", "until": ""},
                                      {"data": logo, "link": "", "until": "2000-01-01"}]})
check(len(app.ad_list) == 1, "깨진 그림·지난 광고 제외")
app.apply_ads({"interval": 5, "ads": []})
check(int(app.ad_frame.cget("height")) <= 1, "광고 없으면 최소화")

step("탭이 많을 때 ◀ ▶")
_many = []
for _i in range(12):
    _f = os.path.join(TMP, "긴_이름의_시험_문서_%02d.pdf" % _i)
    _d = fitz.open(); _d.new_page().insert_text((72, 72), "t%d" % _i); _d.save(_f); _many.append(_f)
    app.open_file(_f)
pump(0.6)
check(app.tab_right.winfo_ismapped(), "탭이 넘치면 화살표 표시")
check(app.tab_off > 0, "고른 탭이 보이게 밀림")
app.switch_tab(app.tabs[0]); pump(0.3)
check(app.tab_off == 0, "첫 탭으로 가면 맨 앞")
for _t in [t for t in app.tabs if t.path in _many]:
    _t._dirty = False
    app.close_tab(_t)
pump(0.4)
check(not app.tab_right.winfo_ismapped(), "탭이 줄면 화살표 숨김")

step("저장 · 다른 이름으로 저장")
_sp = os.path.join(TMP, "저장시험.pdf")
_d = fitz.open(); _d.new_page().insert_text((72, 72), "orig"); _d.save(_sp)
app.open_file(_sp); pump(0.3)
app.doc[0].insert_text((72, 120), "SAVED-NOW"); app.dirty = True
check(app.save() and "SAVED-NOW" in fitz.open(_sp)[0].get_text() and app.path == _sp, "Ctrl+S 바로 덮어쓰기")
_sp2 = os.path.join(TMP, "저장시험_새이름.pdf")
_ask = S.filedialog.asksaveasfilename
S.filedialog.asksaveasfilename = lambda **kw: _sp2
app.doc[0].insert_text((72, 160), "SAVE-AS"); app.dirty = True
check(app.save_as() and app.path == _sp2 and "SAVE-AS" in fitz.open(_sp2)[0].get_text()
      and "SAVE-AS" not in fitz.open(_sp)[0].get_text(), "다른 이름으로 저장 → 탭이 새 파일, 원본 그대로")
S.filedialog.asksaveasfilename = _ask
app.tab._dirty = False
app.close_tab(app.tab)
pump(0.2)

step("한글 입력 창 글꼴 맞추기")
probe = S.ttk.Entry(root, font=("맑은 고딕", 11))
probe.pack()
probe.focus_force()
pump(0.4)
res = S.ime_match_font(probe)
print("     IME 조합 창:", res if res else "IME 없음(영문 Windows) — 오류 없이 넘어감", flush=True)
check(res is None or res[1] > 8, "조합 창 글꼴 크기")
probe.destroy()

step("북마크는 파일마다 따로")
_fa = os.path.join(TMP, "북마크A.pdf"); _fb = os.path.join(TMP, "북마크B.pdf")
for _f in (_fa, _fb):
    _d = fitz.open(); _d.new_page(); _d.new_page(); _d.save(_f)
app.conf["bookmarks"].append({"type": "mark", "name": "A의 북마크", "path": _fa, "page": 1})
app.conf["bookmarks"].append({"type": "mark", "name": "B의 북마크", "path": _fb, "page": 0})
app.open_file(_fa); pump(0.3)
_names = [app.bm_panel.tv.item(i, "text") for i in app.bm_panel.tv.get_children()]
check(any("A의" in n for n in _names) and not any("B의" in n for n in _names), "A 파일엔 A 북마크만")
app.open_file(_fb); pump(0.3)
_names = [app.bm_panel.tv.item(i, "text") for i in app.bm_panel.tv.get_children()]
check(any("B의" in n for n in _names) and not any("A의" in n for n in _names), "B 탭으로 바꾸면 B 북마크만")
app.bm_panel.scope_all.set(True); app.bm_panel.refresh()
_names = [app.bm_panel.tv.item(i, "text") for i in app.bm_panel.tv.get_children()]
check(any("A의" in n for n in _names) and any("B의" in n for n in _names), "'모든 파일' 체크하면 전체")
app.bm_panel.scope_all.set(False); app.bm_panel.refresh()
for _t in [t for t in app.tabs if t.path in (_fa, _fb)]:
    _t._dirty = False
    app.close_tab(_t)
app.conf["bookmarks"][:] = [n for n in app.conf["bookmarks"] if n.get("path") not in (_fa, _fb)]
app.bm_panel.refresh(); pump(0.2)

step("인쇄 (Microsoft Print to PDF)")
_api = S._print_lib()
_hdc = _api["gdi"].CreateDCW("WINSPOOL", "Microsoft Print to PDF", None, None)
if _hdc:
    _out = os.path.join(TMP, "인쇄결과.pdf")
    S.print_pages(_hdc, app.doc, list(range(len(app.doc))), title="점검", output=_out)
    _api["gdi"].DeleteDC(_hdc)
    for _ in range(40):
        if os.path.exists(_out) and os.path.getsize(_out) > 1000:
            break
        time.sleep(0.25)
    check(os.path.exists(_out) and len(fitz.open(_out)) == len(app.doc), "모든 쪽 인쇄됨")
else:
    print("     (이 PC에는 Microsoft Print to PDF 가 없어 건너뜀)", flush=True)

step("바로가기 만들기")
_scd = os.path.join(TMP, "바로가기시험")
os.makedirs(_scd, exist_ok=True)
S.make_shortcut(_scd)
check(os.path.exists(os.path.join(_scd, S.SHORTCUT_NAME)), "바로가기(.lnk) 만들어짐")
app.refresh_shortcut_btn(); pump(0.3)
check(app.sc_btn.winfo_ismapped() == (not (S.has_desktop_shortcut() and S.is_pinned_to_taskbar())), "바로가기 버튼 표시/숨김")

step("업데이트 필요 버튼")
app.update_info = {"version": "99.0.0", "date": "2099-01-01", "notes": "### 99.0.0 에서 바뀐 점\n- 시험"}
app.show_update_btn(); pump(0.3)
check(app.upd_btn.winfo_ismapped() and "99.0.0" in app.upd_btn.cget("text"), "새 버전이면 버튼 보임")
app.show_update(); pump(0.3)
_ups = [w for w in root.winfo_children() if isinstance(w, S.tk.Toplevel) and w.title() == "새 버전"]
check(bool(_ups), "버튼 누르면 새 버전 창")
for _w in _ups:
    _w.destroy()
app.update_info = None
app.show_update_btn(); pump(0.2)
check(not app.upd_btn.winfo_ismapped(), "최신이면 버튼 숨김")
check(S.ver_tuple("1.0.10") > S.ver_tuple("1.0.9") and S.ver_tuple("v1.1") > S.ver_tuple("1.0.9"), "버전 비교")

step("사용 통계")
def wait_for(cond, sec=5):
    end = time.time() + sec
    while time.time() < end and not cond():
        pump(0.05)
    return cond()
wait_for(lambda: S.threading.active_count() <= base_threads, 3)
app.conf["prefs"].pop("last_ping", None)
app.conf["prefs"]["no_stats"] = False
stats_sent.clear()
app.send_stats()
today = __import__("datetime").date.today().isoformat()
wait_for(lambda: app.conf["prefs"].get("last_ping") == today)
iid = app.conf["prefs"].get("install_id", "")
check(len(iid) == 32, "무작위 번호 만들기")
print("     보낸 것:", [(u.split("/apps/")[-1], m, b) for u, m, b in stats_sent], flush=True)
check(len(stats_sent) == 2 and "/apps/smartpdfeditor/installs/" + iid in stats_sent[0][0], "설치 기록 보내기")
check(bool(stats_sent) and set(stats_sent[0][2]) <= {"v", "last", "first"}
      and stats_sent[0][2]["v"] == S.APP_VER, "번호·버전만 보냄")
check(app.conf["prefs"].get("last_ping") == today, "오늘 보냄 기록")
n = len(stats_sent)
app.send_stats()
pump(0.5)
check(len(stats_sent) == n, "하루 한 번만")
app.conf["prefs"].pop("last_ping", None)
app.conf["prefs"]["no_stats"] = True
stats_sent.clear()
app.send_stats()
pump(0.5)
check(not stats_sent, "보내지 않기 설정")

step("PDF 용량 줄이기 · 워드/엑셀/한글 변환")
import zipfile
import pdfconv
_pc = os.path.join(TMP, "변환용.pdf")
_d = fitz.open(); _p = _d.new_page()
_p.insert_text((60, 70), "Report title", fontsize=18)
_p.insert_text((60, 100), "Body text line for conversion", fontsize=11)
for _r in range(3):
    for _c in range(3):
        _rc = fitz.Rect(60 + _c * 100, 140 + _r * 24, 160 + _c * 100, 164 + _r * 24)
        _p.draw_rect(_rc, width=0.8)
        _p.insert_text((_rc.x0 + 4, _rc.y1 - 7), str(_r * 3 + _c + 1000), fontsize=10)
_d.save(_pc); _d.close()
_src = open(_pc, "rb").read()
_b, _a = pdfconv.shrink_pdf(_src, os.path.join(TMP, "줄임.pdf"), list(pdfconv.SHRINK_LEVELS)[1])
check(_b > 0 and os.path.exists(os.path.join(TMP, "줄임.pdf")), "용량 줄이기 저장")
for _fmt in ("docx", "xlsx", "hwpx"):
    _o = os.path.join(TMP, "변환." + _fmt)
    _n, _nt, _ = pdfconv.convert(_src, _o, _fmt, use_ocr=False)
    check(_n == 1 and zipfile.is_zipfile(_o), f"{_fmt} 변환")
    if _fmt == "hwpx":
        _z = zipfile.ZipFile(_o)
        check(_z.read("mimetype") == b"application/hwp+zip", "hwpx mimetype")
        check("Report title" in _z.read("Contents/section0.xml").decode("utf-8"), "hwpx 본문 글자")
    check(_nt == 1, f"{_fmt} 표 1개 인식")

step("PDF 병합 (같은 파일 중복 · 쪽 순서 자유 · 쪽별 회전)")
_m = os.path.join(TMP, "병합결과.pdf")
_n = pdfconv.merge_pdfs([
    {"path": pdf1, "pages": [(2, 90), (0, 0)]},          # 3쪽(90° 회전) → 1쪽
    {"path": pdf2, "pages": [(1, 0), (0, 0)]},           # 2쪽 → 1쪽
    {"path": pdf1, "pages": [(0, 0), (1, 180), (2, 0)]},  # 같은 파일 한 번 더 (2쪽은 180° 더 회전)
], _m)
_md = fitz.open(_m)
check(_n == 7 and len(_md) == 7, f"병합 쪽 수 {len(_md)}")
check(_md[0].rotation == 90 and "Landscape" in _md[0].get_text(), "첫 쪽: 3쪽이 90° 회전")
check("Hello" in _md[1].get_text(), "둘째 쪽: 1쪽")
check("Rotated" in _md[2].get_text() and _md[2].rotation == 0, "셋째 쪽: 다른 파일의 2쪽")
check("Rotated" in _md[5].get_text() and _md[5].rotation == 270, f"원래 90° + 180° = 270° ({_md[5].rotation})")
_md.close()
check(S.parse_pages("3, 1-2, 3", 5, allow_dup=True) == [2, 0, 1, 2], "쪽 지정: 순서·중복 허용")
check(S.parse_pages("3, 1-2, 3", 5) == [2, 0, 1], "쪽 지정: 기본은 중복 제거")
_seq = [2, 0, 1, 2, 5, 4, 3]
check(S.fmt_pages(_seq) == "3, 1-3, 6-4", f"쪽 표시 {S.fmt_pages(_seq)}")
check(S.parse_pages(S.fmt_pages(_seq), 6, allow_dup=True) == _seq, "쪽 표시 ↔ 입력 되돌리기")

step("쪽 회전 버튼 · 암호 PDF")
app.view_var.set(S.VIEW_LABEL["cont"])      # 앞 점검에서 바뀐 보기 상태와 상관없이 같은 조건으로
app.on_view()
app.fit.set("width")
app.on_fit()
app.goto(0)
pump(0.5)
check(len(app.cv.find_withtag("rotbtn")) >= 4, "쪽 오른쪽 위 회전 버튼이 그려짐")
_hit = None
for _i in app.cv.find_withtag("rotbtn"):
    if app.cv.type(_i) == "rectangle" and "rcw" in app.cv.gettags(_i):
        _x0, _y0, _x1, _y1 = app.cv.coords(_i)
        class _E: pass
        _e = _E(); _e.x = int((_x0 + _x1) / 2 - app.cv.canvasx(0)); _e.y = int((_y0 + _y1) / 2 - app.cv.canvasy(0)); _e.state = 0
        _hit = app.rot_button_at(_e)
        break
check(_hit is not None and _hit[1] == 90, f"회전 버튼 위치 인식 {_hit}")
_enc = os.path.join(TMP, "암호.pdf")
_ed = fitz.open(); _ed.new_page().insert_text((72, 100), "secret page", fontsize=14)
_ed.save(_enc, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="pw 1234", owner_pw="own"); _ed.close()
_asked = []
_old_ask = S.ask_password
S.ask_password = lambda parent, name: (_asked.append(name), "pw 1234")[1]
check(app.open_file(_enc), "암호 PDF 열기")
check(len(_asked) == 1 and app.tab.password == "pw 1234" and "secret" in app.doc[0].get_text(), "암호 입력 후 내용 보임")
app.rotate_pages([0], 90)
check(app.save(), "암호 PDF 저장")
_cd = fitz.open(_enc)
check(_cd.needs_pass and _cd.authenticate("pw 1234") and _cd[0].rotation == 90, "저장해도 암호 유지 + 회전 저장")
_cd.close()
S.ask_password = _old_ask
app.dirty = False
app.close_tab(app.tab)

step("쪽 번호 · 중간글 · 넣은 글 찾기·지우기")
d_hf = fitz.open()
for _i in range(2):
    d_hf.new_page(width=595, height=842)
oc_hf = S.hf_oc(d_hf)
check(oc_hf and S.hf_oc(d_hf) == oc_hf, "표시 레이어는 한 번만 만들어짐")
for _i, _p in enumerate(d_hf):
    app._pt_text(_p, str(_i + 1), (595 - 34, 421 + 3.5), 1, 10, (0, 0, 0), oc=oc_hf)        # 오른쪽 중간
    app._pt_text(_p, f"- {_i + 1} -", (297, 808), 0.5, 10, (0, 0, 0), oc=oc_hf)             # 아래 가운데
_f0 = S.hf_find(d_hf[0], guess=False)
check(sorted((i["text"], i["slot"]) for i in _f0) == [("- 1 -", ("bottom", "c")), ("1", ("mid", "r"))], f"넣은 글 찾기·자리 구분 {_f0}")
S.hf_delete(d_hf[0], [i for i in _f0 if i["slot"] == ("mid", "r")])
check([i["text"] for i in S.hf_find(d_hf[0], guess=False)] == ["- 1 -"] and "- 1 -" in d_hf[0].get_text().replace("\n", " "),
      "오른쪽 중간 글만 지워지고 아래 글은 남음")
step("스캔(그림) 쪽 글자 줄 찾기·덮고 고치기 / 기존 내용 삭제 후 입력 옵션")
_d0 = fitz.open()
_p0 = _d0.new_page(width=595, height=842)
_p0.insert_text((100, 150), "Scanned line one: Hong Gildong 2026", fontsize=16)
_pm0 = _p0.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
_ds = fitz.open()
_ps = _ds.new_page(width=595, height=842)
_ps.insert_image(_ps.rect, pixmap=_pm0)
check(len(_ps.get_text("words")) == 0, "그림 쪽에는 글자가 없음")
_bx = S.scan_find_line(_ps, fitz.Point(150, 146))
check(_bx is not None and abs(_bx.x0 - 99) < 6 and 250 < _bx.x1 < 420 and 10 < _bx.height < 30, f"스캔 글자 줄 찾기 {_bx}")
check(S.scan_find_line(_ps, fitz.Point(150, 400)) is None, "빈 곳은 줄을 찾지 않음")
_bg, _ink = S.scan_line_style(_ps, _bx)
app._scan_replace(_ps, _bx, "", _bg, _ink)
_pp = _ps.get_pixmap(matrix=fitz.Matrix(2, 2), clip=_bx, alpha=False)
check(min(_pp.samples) > 240, "덮은 자리는 배경색(지워짐)")
app._scan_replace(_ps, _bx, "Edited 2027", _bg, _ink)
_pp = _ps.get_pixmap(matrix=fitz.Matrix(2, 2), clip=_bx, alpha=False)
check(min(_pp.samples) < 120, "새 글자가 덮은 자리에 써짐")
check(app.edit_clear_first.get() is False, "'기존 내용 삭제 후 입력' 옵션 기본 꺼짐")
step("북마크 PDF 목차 호환 (폰·웹과 공유)")
_bd = fitz.open(); _bd.new_page(); _bd.new_page()
_bd.set_toc([[1, "원래 목차", 1]])
check(S.write_pdf_bm(_bd, [(1, "둘째 쪽"), (0, "첫 쪽")]), "북마크를 PDF 목차에 넣음")
check(S.read_pdf_bm(_bd) == [(0, "첫 쪽"), (1, "둘째 쪽")], f"북마크 읽기 {S.read_pdf_bm(_bd)}")
check(_bd.get_toc()[0][1] == "원래 목차", "원래 목차는 그대로")
S.write_pdf_bm(_bd, [])
check(S.read_pdf_bm(_bd) == [] and len(_bd.get_toc()) == 1, "북마크를 다 지우면 묶음도 사라짐")
step("아주 큰 쪽 확대 상한 (메모리 부족·멈춤 방지)")
check(S.safe_zoom(595, 842, 1.3) == 1.3, "보통 쪽 보통 배율은 그대로")
check(S.safe_zoom(2384, 3370, 8.0) < 2.0, f"A0 쪽 800% 는 상한 안으로 {S.safe_zoom(2384, 3370, 8.0):.2f}")
_big = fitz.open(); _bp = _big.new_page(width=2384, height=3370)
_bi = S.page_photo(_bp, 8.0)
check(_bi.width() * _bi.height() <= S.MAX_PAGE_PIXELS * 1.05, f"A0 쪽 800% 그림 크기 {_bi.width()}x{_bi.height()}")
step("오류 기록 파일")
S.ERROR_LOG = os.path.join(S.CONF_DIR, "error.log")
try:
    raise ValueError("점검용 오류")
except ValueError:
    S.log_error("점검")
check("점검용 오류" in open(S.ERROR_LOG, encoding="utf-8").read(), "error.log 에 기록됨")
step("날짜·주민번호·전화번호 자동 서식")
check(S.fmt_phone("01012345678") == "010-1234-5678", "휴대폰 11자리")
check(S.fmt_phone("0212345678") == "02-1234-5678" and S.fmt_phone("021234567") == "02-123-4567", "서울 번호")
check(S.fmt_phone("0311234567") == "031-123-4567" and S.fmt_phone("15881234") == "1588-1234", "지역·대표번호")
check(S.fmt_phone("010-12") == "010-12" and S.fmt_phone("0101") == "010-1", "입력 도중 모양")
check(S.fmt_rrn("7503121234567") == "750312-1234567" and S.fmt_rrn("75031") == "75031", "주민등록번호")
check(S.fmt_birth("19750312") == "1975.03.12" and S.fmt_birth("1975031", ".") == "1975.03.1", "생년월일 8자리")
check(S.fmt_birth("750312", ".", True) == "1975.03.12" and S.fmt_birth("010203", ".", True) == "2001.02.03", "생년월일 6자리 마무리")
check(S.fmt_birth("75", ".") == "75", "생년월일 연도 앞부분은 그대로")
check(S.guess_input_kind("생년월일") == "birth" and S.guess_input_kind("① 성명") is None, "칸 종류: 생년월일/일반")
check(S.guess_input_kind("연락처") == "phone" and S.guess_input_kind("주민등록번호") == "rrn" and S.guess_input_kind("작성일") == "date", "칸 종류: 연락처/주민/날짜")
check(S.guess_input_kind("", "010-1234-5678") == "phone" and S.guess_input_kind("", "750312-1234567") == "rrn", "칸 안 글로 종류 판단")
ent_ = tk.Entry(app.cv)
si_ = app.attach_smart_input(ent_, (10, 10), "휴대폰", "")
check(si_.kind == "phone", "휴대폰 칸 감지")
_w = app.cv.create_window(5, 5, window=ent_)
pump(0.2)
ent_.focus_force()
pump(0.2)
ent_.insert(0, "01012345678")
ent_.event_generate("<KeyRelease>", keysym="5")
pump(0.1)
check(ent_.get() == "010-1234-5678", f"입력하면 하이픈 자동: {ent_.get()}")
ent_.destroy()
ent_ = tk.Entry(app.cv)
si_ = app.attach_smart_input(ent_, (10, 10), "생년월일", "")
ent_.insert(0, "750312")
check(si_.final() == "1975. 3. 12.", "6자리 생년월일 마무리 변환")
ent_.destroy()
check(S.fmt_money("1234567") == "1,234,567" and S.fmt_money("12a34") == "1,234" and S.fmt_money("") == "" and S.fmt_money("0123") == "123", "금액 3자리 쉼표")
check(S.guess_input_kind("지급액") == "money" and S.guess_input_kind("", "1,200,000원") == "money" and S.guess_input_kind("성명") is None, "금액 칸 판단")
check(S.fmt_birth_dot("19750312", True) == "1975. 3. 12." and S.fmt_birth_dot("750312", True) == "1975. 3. 12." and S.fmt_birth_dot("010203", True) == "2001. 2. 3."
      and S.fmt_birth_dot("1975.03.12", True) == "1975. 3. 12." and S.fmt_birth_dot("1975-3-2", True) == "1975. 3. 2.", "생년월일 2016. 12. 19. 모양 하나")
_ent = tk.Entry(app.cv); app.cv.create_window(5, 5, window=_ent); pump(0.2); _ent.focus_force(); pump(0.2)
_si = app.attach_smart_input(_ent, (10, 10), "생년월일", "")
for _ch in "19750312":
    _ent.insert("end", _ch); _ent.event_generate("<KeyRelease>", keysym=_ch); pump(0.05)
check(_ent.get() == "1975. 3. 12" and _si.final() == "1975. 3. 12.", f"생년월일 한 글자씩 입력: {_ent.get()!r} → {_si.final()!r}")
_ent.delete(len(_ent.get()) - 1, "end"); _ent.event_generate("<KeyRelease>", keysym="BackSpace"); pump(0.05)
check(_ent.get() == "1975. 3. 1", f"지우기가 막히지 않음: {_ent.get()!r}")
_ent.destroy()
_ent = tk.Entry(app.cv)
_si = app.attach_smart_input(_ent, (10, 10), "작성일", "", on_sign=lambda: None)
_ent.insert(0, "20261219")
check(_si.final() == "2026. 12. 19.", f"날짜 8자리 → 2026. 12. 19.: {_si.final()!r}")
check(_si.bar_buttons() >= 11, f"입력 항목 줄에 서명 단추 포함: {_si.bar_buttons()}")
_ent.destroy()
_pg = app.doc[0]
_pg.insert_text((300, 600), "x", fontsize=1)
_r = S.fitz.Rect(300, 620, 360, 650)
_long = "가나다라마바사아자차카타파하 긴 글자"
def _spans(page, r):
    out = []
    for b_ in page.get_text("dict", clip=r)["blocks"]:
        for l_ in b_.get("lines", []):
            out.append((len(l_["spans"]), [round(sp["size"], 1) for sp in l_["spans"]]))
    return out
for _m in ("fit", "wrap"):
    app.push_undo()
    app.put_text_in_cell(0, _r, dict(text=_long, size=10.0, color=(0, 0, 0), color_name="검정", align=0, align_name="왼쪽", valign="가운데", fit=True, mode=_m, erase=False))
    _sp = _spans(app.doc[0], S.fitz.Rect(290, 615, 400, 660))
    print("MODE", _m, _sp)
    if _m == "fit":
        check(len(_sp) == 1 and _sp[0][1][0] < 10.0, f"칸에 맞추기: 한 줄, 글자 줄어듦 {_sp}")
    else:
        check(len(_sp) >= 2, f"줄바꿈: 여러 줄 {_sp}")
    app.do_undo()
    pump(0.2)
ent_ = tk.Entry(app.cv)
si_ = app.attach_smart_input(ent_, (10, 10), "작성일", "")
check(si_.kind == "date" and si_.bar_buttons() >= 10, "날짜 칸: 항목 선택 + 오늘·어제·내일·달력 버튼")
ent_.destroy()

step("입력 항목 [서명] → 서명판 연결")
_called = []
_orig_sign = app.sign_open
app.sign_open = lambda pp, rr, lab="": _called.append((pp, tuple(round(v) for v in rr)))
app.mode.set("edit")
app._ffm_open_entry(0, {"label": "서명란", "rect": S.fitz.Rect(300, 700, 420, 740), "size": 11.0})
pump(0.3)
_bar = app._ffm["entry"]["ent"]
_btns = [w for w in app.cv.winfo_children() if w.winfo_class() == "Frame" for r_ in w.winfo_children() for w in r_.winfo_children() if w.winfo_class() == "Button"] if False else []
for fr_ in app.cv.winfo_children():
    for r_ in fr_.winfo_children() if fr_.winfo_class() == "Frame" else []:
        for b_ in r_.winfo_children():
            if b_.winfo_class() == "Button" and b_.cget("text") == "서명":
                _btns.append(b_)
check(len(_btns) == 1, f"입력 항목 줄에 서명 단추: {len(_btns)}")
if _btns:
    _btns[0].invoke()
    pump(0.5)
check(_called == [(0, (300, 700, 420, 740))], f"서명 단추 → 이 칸으로 서명판: {_called}")
app.sign_open = _orig_sign
check(app._ffm.get("entry") is None, "입력창은 닫힘")

step("입력 항목 [체크리스트]")
app.mode.set("edit")
_rc = S.fitz.Rect(300, 760, 340, 780)
def _checks_here():
    return len(app.doc[0].get_drawings())
def _find_btn(txt):
    for fr_ in app.cv.winfo_children():
        for r_ in fr_.winfo_children() if fr_.winfo_class() == "Frame" else []:
            for b_ in r_.winfo_children():
                if b_.winfo_class() == "Button" and b_.cget("text") == txt:
                    return b_
for _round in (1, 2):
    _n0 = _checks_here()
    app._ffm_open_entry(0, {"label": "비고", "rect": _rc, "size": 11.0})
    pump(0.3)
    _b = _find_btn("체크리스트")
    check(_b is not None, "입력 항목 줄에 체크리스트 단추")
    if _b:
        _b.invoke()
        pump(0.5)
    _n1 = _checks_here()
    check((_n1 > _n0) if _round == 1 else (_n1 < _n0), f"체크 {_round}회째({'표시' if _round == 1 else '해제'}): 그림 {_n0} → {_n1}")
check(app._ffm.get("entry") is None, "입력창은 닫힘")
check(not hasattr(app, "detect_scale_cells"), "평가 척도 자동 체크칸 기능 삭제")

step("영역 지정 팝업에도 입력 항목 선택")
def _walk(w):
    for c in w.winfo_children():
        yield c
        yield from _walk(c)
def _dlg_btn(txt):
    for tl in app.root.winfo_children():
        if tl.winfo_class() == "Toplevel" and tl.winfo_viewable():
            for w in _walk(tl):
                if w.winfo_class() in ("Button", "TButton") and str(w.cget("text")) == txt:
                    return w
def _drive(steps):
    def run():
        for fn in steps:
            fn()
            pump(0.2)
    return run
_rect = S.fitz.Rect(300, 820, 420, 850)
# (1) 금액: 입력 항목 [금액] 고르고 숫자 → 1,234,567 로 넣기
def _s_money():
    b = _dlg_btn("금액"); check(b is not None, "팝업에 금액 단추"); b.invoke()
    for tl in app.root.winfo_children():
        if tl.winfo_class() == "Toplevel" and tl.winfo_viewable():
            es = [w for w in _walk(tl) if w.winfo_class() == "TEntry"]
            if es:
                es[0].delete(0, "end"); es[0].insert(0, "1234567"); es[0].focus_force(); pump(0.2)
                es[0].event_generate("<KeyRelease>", keysym="7"); pump(0.2)
                check(es[0].get() == "1,234,567", f"팝업 금액 쉼표: {es[0].get()!r}")
                break
    _dlg_btn("넣기").invoke()
app.root.after(600, _drive([_s_money]))
app.cell_input(0, rect=_rect)
check("1,234,567" in app.doc[0].get_text(), "금액이 칸에 들어감")
# (2) 서명
_sg = []
_o = app.sign_open
app.sign_open = lambda pp, rr, lab="": _sg.append(pp)
def _s_sign():
    b = _dlg_btn("서명"); check(b is not None, "팝업에 서명 단추"); b.invoke()
app.root.after(600, _drive([_s_sign]))
app.cell_input(0, rect=_rect)
check(_sg == [0], f"팝업 서명 → 서명판: {_sg}")
app.sign_open = _o
# (3) 체크리스트
_n0 = len(app.doc[0].get_drawings())
def _s_chk():
    b = _dlg_btn("체크리스트"); check(b is not None, "팝업에 체크리스트 단추"); b.invoke()
app.root.after(600, _drive([_s_chk]))
app.cell_input(0, rect=S.fitz.Rect(300, 880, 340, 900))
check(len(app.doc[0].get_drawings()) > _n0, "팝업 체크리스트 → √ 그려짐")

step("자동 복구")
import json as _json
_t0 = app.tab
app.push_undo()
app.doc[0].insert_text((100, 700), "RECOVERME", fontsize=12)
app.dirty = True
app.rec_save_tab(_t0)
_pdf, _meta = app.rec_paths(_t0._rid)
check(os.path.exists(_pdf) and os.path.exists(_meta), "수정한 문서의 복구 사본이 만들어짐")
_n_tabs = len(app.tabs)
# 갑자기 꺼진 것처럼: 주인 프로그램 번호를 없는 번호로
_m = _json.load(open(_meta, encoding="utf-8")); _m["pid"] = 999999; _json.dump(_m, open(_meta, "w", encoding="utf-8"))
_asked = []
_oa = S.messagebox.askyesno
S.messagebox.askyesno = lambda *a_, **k_: (_asked.append(a_[1] if len(a_) > 1 else ""), True)[1]
app.rec_offer()
pump(0.5)
S.messagebox.askyesno = _oa
check(len(_asked) == 1 and "복구" in _asked[0], "다시 켜면 복구할지 물음")
check(len(app.tabs) == _n_tabs + 1 and "RECOVERME" in app.doc[0].get_text() and app.tab._dirty, f"복구본이 새 탭으로 열림 (탭 {len(app.tabs)}개, 수정됨 표시)")
_rt = app.tab
app.switch_tab(_t0)
app.tabs.remove(_rt); app.tabbar.forget(_rt.frame); app.rec_forget(_rt)
check(not os.path.exists(_pdf), "복구 후 사본 정리")
# 저장해서 깨끗해진 문서는 사본 지움
app.dirty = True; app.push_undo(); app.rec_save_tab(app.tab)
_p2, _m2 = app.rec_paths(app.tab._rid)
check(os.path.exists(_p2), "다시 사본 생성")
app.dirty = False
app.rec_save_tab(app.tab)
check(not os.path.exists(_p2), "저장된 문서의 사본은 지움")
app.dirty = True

step("개인정보 한 번에 가리기")
_pg = app.doc[0]
_y = 300
for _i, _l in enumerate(["성명 김철수 주민등록번호 750312-1234567", "연락처 010-9999-8888 이메일 me@test.kr"]):
    _pg.insert_text((60, _y + 25 * _i), _l, fontname="korea", fontsize=11)
check(S.find_pii(_pg, {"rrn"}, set(), []) and S.find_pii(_pg, {"mobile"}, set(), []), "주민번호·휴대폰 찾음")
app.page_no = 0
app.privacy_dialog()
pump(0.3)
_ps = app.privacy_state
_ps["wt"].insert("1.0", "김철수")
_ps["find"]()
_kinds = sorted({_ps["tv"].item(i, "values")[1] for i in _ps["found"]})
check(len(_ps["found"]) >= 4, f"목록에 찾은 항목: {len(_ps['found'])}건 {_kinds}")
_oa = S.messagebox.askyesno
S.messagebox.askyesno = lambda *a_, **k_: True
_ps["apply"]()
S.messagebox.askyesno = _oa
pump(0.5)
_txt = app.doc[0].get_text()
check("750312" not in _txt and "010-9999" not in _txt and "me@test.kr" not in _txt and "김철수" not in _txt, "가린 글자가 파일에서 완전히 지워짐")
check("성명" in _txt and "연락처" in _txt, "나머지 글자는 그대로")
app.do_undo()
pump(0.3)
check("750312-1234567" in app.doc[0].get_text(), "Ctrl+Z 로 되돌아옴")

step("내 정보로 채우기")
_info = [{"name": "성명", "value": "홍길동"}, {"name": "휴대폰", "value": "01012345678"}, {"name": "소속", "value": "부여군청"}]
app.conf["prefs"]["my_info"] = _info
_mi = S.my_info_items(app.conf)
check([x["name"] for x in S.my_info_match(_mi, "성 명")] == ["성명"] and [x["name"] for x in S.my_info_match(_mi, "연락처")] == ["휴대폰"]
      and S.my_info_match(_mi, "소속 기관")[0]["name"] == "소속" and not S.my_info_match(_mi, "비고"), "칸 이름표 ↔ 내 정보 짝짓기")
_e = tk.Entry(app.cv)
_si = app.attach_smart_input(_e, (10, 10), "성명", "", always_bar=True)
pump(0.2)
def _btn_text(txt_start):
    for fr_ in app.cv.winfo_children():
        for r_ in fr_.winfo_children() if fr_.winfo_class() == "Frame" else []:
            for b_ in r_.winfo_children():
                if b_.winfo_class() == "Button" and str(b_.cget("text")).startswith(txt_start):
                    return b_
check(_btn_text("내 정보") is not None, "입력 항목 줄에 [내 정보 ▾]")
_b = _btn_text("↳ 홍길동")
check(_b is not None, "이름표 '성명' 에 어울리는 내 정보 한 번에 넣기 단추")
if _b:
    _b.invoke()
check(_e.get() == "홍길동", f"단추로 넣음: {_e.get()!r}")
_e.destroy()
_e = tk.Entry(app.cv)
_si = app.attach_smart_input(_e, (10, 10), "연락처", "", always_bar=True)
_b = _btn_text("↳ 01012345678")
check(_b is not None, "연락처 → 휴대폰 값 제안")
_si.final
_e.destroy()
# 칸 한꺼번에 채우기
_pg = app.doc[0]
for _r, _lab in ((S.fitz.Rect(60, 560, 160, 590), "성명"), (S.fitz.Rect(60, 590, 160, 620), "휴대폰"), (S.fitz.Rect(60, 620, 160, 650), "비고")):
    _pg.draw_rect(_r, color=(0, 0, 0), width=0.8)
    _pg.draw_rect(S.fitz.Rect(_r.x1, _r.y0, 360, _r.y1), color=(0, 0, 0), width=0.8)
    _pg.insert_text((_r.x0 + 8, _r.y0 + 19), _lab, fontname="korea", fontsize=11)
app.page_no = 0
app.my_info_fill_dialog()
pump(0.3)
_fs = app.my_fill_state
_fs["find"]()
_labs = sorted(_fs["tv"].item(i, "values")[1] for i in _fs["found"])
check(_labs == ["성명", "휴대폰"], f"짝지은 칸: {_labs}")
_fs["apply"]()
pump(0.5)
_tx = app.doc[0].get_text()
check("홍길동" in _tx and "010-1234-5678" in _tx, "내 정보가 칸에 들어감 (휴대폰은 하이픈 모양으로)")
app.do_undo(); pump(0.3)
check("홍길동" not in app.doc[0].get_text(), "Ctrl+Z 로 되돌아옴")
app.my_info_dialog()
pump(0.3)
_st = app.my_info_state
for nv, vv, _a, _b in _st["rows"]:
    if nv.get() == "직위":
        vv.set("과장")
_st["save"]()
check(any(x["name"] == "직위" and x["value"] == "과장" for x in app.conf["prefs"]["my_info"]), "내 정보 편집 저장")

step("암호 문서도 자동 복구")
_te = app.tab
_te.password = "pw-1234"
app.push_undo(); app.doc[0].insert_text((100, 760), "SECRETDOC", fontname="korea", fontsize=12); app.dirty = True
app.rec_save_tab(_te)
_pe, _me = app.rec_paths(_te._rid)
check(os.path.exists(_pe), "암호 문서도 복구 사본 생성")
_chk = S.fitz.open(_pe)
check(_chk.needs_pass and _chk.authenticate("pw-1234") and "SECRETDOC" in _chk[0].get_text(), "사본도 같은 암호로 잠겨 있음 (암호 없이는 못 엶)")
_chk.close()
check(not S.fitz.open(_pe).authenticate("틀린암호"), "틀린 암호로는 안 열림")
_mm = _json.load(open(_me, encoding="utf-8")); _mm["pid"] = 999999; _json.dump(_mm, open(_me, "w", encoding="utf-8"))
_ntabs = len(app.tabs)
_oa, _op = S.messagebox.askyesno, S.ask_password
S.messagebox.askyesno = lambda *a_, **k_: True
S.ask_password = lambda *a_, **k_: "pw-1234"
app.rec_offer(); pump(0.5)
S.messagebox.askyesno, S.ask_password = _oa, _op
check(len(app.tabs) == _ntabs + 1 and app.tab.password == "pw-1234" and "SECRETDOC" in app.doc[0].get_text(), "암호 입력 후 복구본으로 열림 (암호도 이어받음)")
check(not os.path.exists(_pe), "복구 후 사본 정리")
_rt = app.tab
app.switch_tab(_te)
app.tabs.remove(_rt); app.tabbar.forget(_rt.frame); app.rec_forget(_rt)
_te.password = None
app.rec_forget(_te)

step("종료")
for t in app.tabs:
    t._dirty = False
app.on_close()
check(os.path.exists(S.CONF_FILE), "설정 저장")

print()
if errors:
    print("점검 실패:")
    for e in errors:
        print("  ", e)
    sys.exit(1)
print("SMOKE OK — 모든 점검 통과")
