"""영수증 OCR 처리 시스템 - 실행 파일. `python app.py`"""
import os
import threading

import wx
import wx.grid

import ocr
import pdf_export
import store

DESK = wx.Colour(0xD9, 0xDC, 0xD6)
PAPER = wx.Colour(0xF6, 0xF7, 0xF4)
INK = wx.Colour(0x2A, 0x2E, 0x35)
INK_SUB = wx.Colour(0x6B, 0x70, 0x78)
STAMP = wx.Colour(0x2F, 0x5B, 0xA8)
STAMP_TINT = wx.Colour(0xDC, 0xE6, 0xF4)
WARN = wx.Colour(0xB7, 0x79, 0x1F)
RULE = wx.Colour(0xC4, 0xC8, 0xC1)
REVIEW_BG = wx.Colour(0xF3, 0xE3, 0xC3)

FACE = "Malgun Gothic"
IMAGE_WILDCARD = "이미지 (*.jpg;*.jpeg;*.png)|*.jpg;*.jpeg;*.png"
KEY_HINT = "API 키를 입력해야 영수증을 읽을 수 있습니다."
CHECK_COL = 3


def font(size, bold=False):
    return wx.Font(size, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL,
                   wx.FONTWEIGHT_SEMIBOLD if bold else wx.FONTWEIGHT_NORMAL,
                   faceName=FACE)


def won(n):
    return f"{n:,}원"


def parse_int(text):
    digits = "".join(ch for ch in text if ch.isdigit())
    return int(digits) if digits else 0


class ReceiptView(wx.Panel):
    """가운데: 책상 위에 놓인 영수증 이미지."""

    def __init__(self, parent, on_drop):
        super().__init__(parent)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.image = None
        self._cache = (None, None)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, lambda e: (self.Refresh(), e.Skip()))
        self.SetDropTarget(_Drop(on_drop))

    def set_image(self, path):
        self.image = None
        if path:
            img = wx.Image(path)
            if img.IsOk():
                self.image = img
        self._cache = (None, None)
        self.Refresh()

    def on_paint(self, _evt):
        dc = wx.AutoBufferedPaintDC(self)
        gc = wx.GraphicsContext.Create(dc)
        w, h = self.GetClientSize()
        dc.SetBackground(wx.Brush(DESK))
        dc.Clear()

        if self.image is None:
            gc.SetFont(font(11), INK_SUB)
            y = h / 2 - 20
            for line in "영수증 이미지를 여기에 끌어다 놓거나\n영수증 불러오기를 누르세요.".split("\n"):
                tw, th = gc.GetTextExtent(line)[:2]
                gc.DrawText(line, (w - tw) / 2, y)
                y += th + 6
            return

        aw, ah = max(w - 60, 50), max(h - 60, 50)
        scale = min(aw / self.image.GetWidth(), ah / self.image.GetHeight())
        size = (max(int(self.image.GetWidth() * scale), 1),
                max(int(self.image.GetHeight() * scale), 1))
        if self._cache[0] != size:
            bmp = wx.Bitmap(self.image.Scale(size[0], size[1], wx.IMAGE_QUALITY_HIGH))
            self._cache = (size, bmp)
        x, y = (w - size[0]) / 2, (h - size[1]) / 2
        gc.SetBrush(wx.Brush(wx.Colour(0, 0, 0, 28)))
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.DrawRectangle(x + 4, y + 5, size[0], size[1])
        dc.DrawBitmap(self._cache[1], int(x), int(y))


class _Drop(wx.FileDropTarget):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def OnDropFiles(self, _x, _y, filenames):
        self.callback(filenames[0])
        return True


class RecordList(wx.VListBox):
    """왼쪽: 저장한 영수증 목록 (사용처 / 일자·금액 / 상태)."""

    def __init__(self, parent):
        super().__init__(parent, style=wx.BORDER_NONE)
        self.records = []
        self.SetBackgroundColour(PAPER)

    def set_records(self, records):
        self.records = records
        self.SetItemCount(len(records))
        self.Refresh()

    def index_of(self, rec_id):
        for i, r in enumerate(self.records):
            if r.get("id") == rec_id:
                return i
        return wx.NOT_FOUND

    def OnMeasureItem(self, _n):
        return 58

    def OnDrawBackground(self, dc, rect, n):
        dc.SetPen(wx.TRANSPARENT_PEN)
        dc.SetBrush(wx.Brush(STAMP_TINT if self.IsSelected(n) else PAPER))
        dc.DrawRectangle(rect)
        dc.SetPen(wx.Pen(RULE))
        dc.DrawLine(rect.x, rect.bottom, rect.right + 1, rect.bottom)

    def OnDrawItem(self, dc, rect, n):
        rec = self.records[n]
        confirmed = bool(rec.get("confirmed"))
        dc.SetFont(font(10, True))
        dc.SetTextForeground(INK)
        dc.DrawText(rec.get("store") or "(사용처 없음)", rect.x + 14, rect.y + 9)

        dc.SetFont(font(8, True))
        dc.SetTextForeground(STAMP if confirmed else WARN)
        tag = "확인됨" if confirmed else "검토 필요"
        tw = dc.GetTextExtent(tag)[0]
        dc.DrawText(tag, rect.right - 12 - tw, rect.y + 11)

        dc.SetFont(font(9))
        dc.SetTextForeground(INK_SUB)
        total = rec.get("total")
        dc.DrawText(f"{rec.get('date') or '-'}   {won(total) if total is not None else '-'}",
                    rect.x + 14, rect.y + 32)


class MainFrame(wx.Frame):
    def __init__(self):
        super().__init__(None, title="영수증 OCR 처리")
        # 화면(작업 영역)보다 크지 않게 맞춘다.
        area = wx.Display(0).GetClientArea()
        scale = self.GetDPIScaleFactor()
        max_w, max_h = int(area.width / scale) - 20, int(area.height / scale) - 20
        self.SetMinSize((min(1000, max_w), min(600, max_h)))
        self.SetSize((min(1180, max_w), min(780, max_h)))
        self.SetBackgroundColour(DESK)

        self.image_path = None
        self.record_id = None
        self.review = set()    # 검토 필요: store / date / total / item:<행>
        self.confirmed = False
        self.extra = {}        # 화면에 보이지 않지만 기록에 보관하는 값(공급가액, 부가세)
        self.raw_text = ""
        self.dirty = False
        self.reading = False

        root = wx.BoxSizer(wx.VERTICAL)
        root.Add(self.build_top(), 0, wx.EXPAND)
        body = wx.BoxSizer(wx.HORIZONTAL)
        body.Add(self.build_side(), 0, wx.EXPAND)
        self.view = ReceiptView(self, self.load_image)
        body.Add(self.view, 1, wx.EXPAND)
        body.Add(self.build_form(), 0, wx.EXPAND)
        root.Add(body, 1, wx.EXPAND)
        self.SetSizer(root)

        self.refresh_list()
        self.refresh_marks()
        self.set_status("영수증을 불러오세요.")
        self.update_buttons()
        self.Centre()

    # ---------- 상단: API 키 ----------
    def build_top(self):
        bar = wx.Panel(self)
        bar.SetBackgroundColour(PAPER)
        h = wx.BoxSizer(wx.HORIZONTAL)
        lab = wx.StaticText(bar, label="API 키")
        lab.SetFont(font(9))
        lab.SetForegroundColour(INK_SUB)
        h.Add(lab, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 16)
        self.api_key = wx.TextCtrl(bar, style=wx.TE_PASSWORD | wx.BORDER_SIMPLE, size=(320, -1))
        self.api_key.SetFont(font(10))
        self.api_key.Bind(wx.EVT_TEXT, self.on_key_changed)
        h.Add(self.api_key, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 10)
        self.key_hint = wx.StaticText(bar, label=KEY_HINT)
        self.key_hint.SetFont(font(9))
        self.key_hint.SetForegroundColour(WARN)
        h.Add(self.key_hint, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 14)
        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(h, 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 10)
        bar.SetSizer(outer)
        return bar

    # ---------- 왼쪽: 영수증 목록 ----------
    def build_side(self):
        panel = wx.Panel(self, size=(250, -1))
        panel.SetBackgroundColour(PAPER)
        s = wx.BoxSizer(wx.VERTICAL)

        title = wx.StaticText(panel, label="영수증")
        title.SetFont(font(12, True))
        title.SetForegroundColour(INK)
        s.Add(title, 0, wx.ALL, 16)

        self.list = RecordList(panel)
        self.list.Bind(wx.EVT_LISTBOX, self.on_select)
        self.list_empty = wx.StaticText(panel, label="저장한 영수증이 없습니다.")
        self.list_empty.SetFont(font(9))
        self.list_empty.SetForegroundColour(INK_SUB)
        s.Add(self.list_empty, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 16)
        s.Add(self.list, 1, wx.EXPAND)

        self.btn_open = wx.Button(panel, label="영수증 불러오기")
        self.btn_del = wx.Button(panel, label="삭제")
        self.btn_pdf = wx.Button(panel, label="PDF로 내보내기")
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(self.btn_open, 1, wx.RIGHT, 6)
        row.Add(self.btn_del, 0)
        s.Add(row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
        s.Add(self.btn_pdf, 0, wx.EXPAND | wx.ALL, 12)
        for b in (self.btn_open, self.btn_del, self.btn_pdf):
            b.SetMinSize((-1, 32))
        self.btn_open.Bind(wx.EVT_BUTTON, self.on_open)
        self.btn_del.Bind(wx.EVT_BUTTON, self.on_delete)
        self.btn_pdf.Bind(wx.EVT_BUTTON, self.on_pdf)
        panel.SetSizer(s)
        return panel

    # ---------- 오른쪽: 입력 패널 ----------
    def label(self, parent, text):
        st = wx.StaticText(parent, label=text)
        st.SetFont(font(8))
        st.SetForegroundColour(INK_SUB)
        return st

    def field(self, panel, align=0):
        tc = wx.TextCtrl(panel, style=wx.BORDER_SIMPLE | align)
        tc.SetFont(font(10))
        tc.SetForegroundColour(INK)
        return tc

    def build_form(self):
        panel = wx.Panel(self, size=(370, -1))
        panel.SetBackgroundColour(PAPER)
        s = wx.BoxSizer(wx.VERTICAL)
        pad = 18

        # 합계: 가장 크게
        s.Add(self.label(panel, "합계"), 0, wx.LEFT | wx.RIGHT | wx.TOP, pad)
        self.total_big = wx.StaticText(panel, label="-", style=wx.ALIGN_RIGHT | wx.ST_NO_AUTORESIZE)
        self.total_big.SetFont(font(22, True))
        self.total_big.SetForegroundColour(INK)
        s.Add(self.total_big, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, pad)
        self.total_note = self.label(panel, "")
        s.Add(self.total_note, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.TOP, pad)

        s.Add(self.label(panel, "사용처 (상호명)"), 0, wx.LEFT | wx.RIGHT | wx.TOP, pad)
        self.store_tc = self.field(panel)
        s.Add(self.store_tc, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 4)

        s.Add(self.label(panel, "일자 (YYYY-MM-DD)"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
        self.date_tc = self.field(panel)
        s.Add(self.date_tc, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 4)

        s.Add(self.label(panel, "금액 (최종 결제 금액)"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
        self.total_tc = self.field(panel, wx.TE_RIGHT)
        s.Add(self.total_tc, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 4)

        s.Add(self.label(panel, "분류"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
        self.category_tc = self.field(panel)
        s.Add(self.category_tc, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 4)

        head = wx.BoxSizer(wx.HORIZONTAL)
        head.Add(self.label(panel, "품목"), 1, wx.ALIGN_BOTTOM)
        self.btn_add = wx.Button(panel, label="행 추가", style=wx.BU_EXACTFIT)
        self.btn_rm = wx.Button(panel, label="행 삭제", style=wx.BU_EXACTFIT)
        head.Add(self.btn_add, 0, wx.RIGHT, 6)
        head.Add(self.btn_rm, 0)
        s.Add(head, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)

        self.grid = wx.grid.Grid(panel)
        self.grid.CreateGrid(0, 4)
        for c, name in enumerate(("품목", "수량", "단가", "확인")):
            self.grid.SetColLabelValue(c, name)
        self.grid.SetRowLabelSize(0)
        for c, w in enumerate((140, 46, 72, 46)):
            self.grid.SetColSize(c, w)
        attr = wx.grid.GridCellAttr()
        attr.SetRenderer(wx.grid.GridCellBoolRenderer())
        attr.SetReadOnly(True)
        attr.SetAlignment(wx.ALIGN_CENTRE, wx.ALIGN_CENTRE)
        self.grid.SetColAttr(CHECK_COL, attr)
        self.grid.SetDefaultRowSize(28)
        self.grid.SetColLabelSize(26)
        self.grid.SetDefaultCellFont(font(9))
        self.grid.SetLabelFont(font(8))
        self.grid.SetLabelTextColour(INK_SUB)
        self.grid.SetLabelBackgroundColour(PAPER)
        self.grid.SetDefaultCellTextColour(INK)
        self.grid.SetDefaultCellBackgroundColour(PAPER)
        self.grid.SetGridLineColour(RULE)
        self.grid.EnableDragGridSize(False)
        self.grid.SetSelectionMode(wx.grid.Grid.SelectRows)
        self.grid.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self.on_cell_changed)
        self.grid.Bind(wx.grid.EVT_GRID_CELL_LEFT_CLICK, self.on_cell_click)
        self.grid.SetMinSize((-1, 110))
        self.btn_add.Bind(wx.EVT_BUTTON, self.on_add_row)
        self.btn_rm.Bind(wx.EVT_BUTTON, self.on_del_row)
        s.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 4 + pad - 4)

        self.status = wx.StaticText(panel, label="")
        self.status.SetFont(font(9))
        s.Add(self.status, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, pad)

        self.btn_read = wx.Button(panel, label="텍스트 읽기")
        self.btn_save = wx.Button(panel, label="저장")
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(self.btn_read, 1, wx.RIGHT, 8)
        row.Add(self.btn_save, 1)
        s.Add(row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, pad)
        self.btn_confirm = wx.Button(panel, label="확인 완료")
        s.Add(self.btn_confirm, 0, wx.EXPAND | wx.ALL, pad)
        for b in (self.btn_read, self.btn_save, self.btn_confirm):
            b.SetMinSize((-1, 32))
        self.btn_read.Bind(wx.EVT_BUTTON, self.on_read)
        self.btn_save.Bind(wx.EVT_BUTTON, self.on_save)
        self.btn_confirm.Bind(wx.EVT_BUTTON, self.on_confirm)

        panel.SetSizer(s)
        self.form = panel

        # 사용자가 직접 고치면 해당 항목의 '검토 필요'를 해제한다.
        for key, tc in (("store", self.store_tc), ("date", self.date_tc), ("total", self.total_tc)):
            tc.Bind(wx.EVT_TEXT, lambda e, k=key: self.on_field_edited(k))
        self.category_tc.Bind(wx.EVT_TEXT, lambda e: self.on_field_edited(None))
        self.total_tc.Bind(wx.EVT_KILL_FOCUS, self.on_amount_blur)
        return panel

    # ---------- 상태 ----------
    def set_status(self, text, warn=False):
        self.status.SetLabel(text)
        self.status.SetForegroundColour(WARN if warn else STAMP)
        self.status.Wrap(330)
        self.form.Layout()

    def has_data(self):
        return bool(self.store_tc.GetValue().strip() or self.date_tc.GetValue().strip()
                    or self.total_tc.GetValue().strip() or self.grid.GetNumberRows())

    def update_buttons(self):
        busy = self.reading
        data = self.has_data() and not busy
        self.btn_open.Enable(not busy)
        self.btn_pdf.Enable(bool(self.list.records) and not busy)
        self.btn_del.Enable(self.record_id is not None and not busy)
        self.btn_read.Enable(bool(self.image_path) and not busy)
        self.btn_read.SetLabel("다시 읽기" if self.has_data() else "텍스트 읽기")
        self.btn_save.Enable(data)
        self.btn_confirm.SetLabel("확인됨" if self.confirmed else "확인 완료")
        self.btn_confirm.Enable(data and not self.confirmed)

    def on_key_changed(self, _evt):
        self.key_hint.Show(not self.api_key.GetValue().strip())
        self.key_hint.GetParent().Layout()

    def refresh_list(self):
        self.list.set_records(store.list_records())
        self.list_empty.Show(not self.list.records)
        self.list.GetParent().Layout()
        self.list.SetSelection(self.list.index_of(self.record_id) if self.record_id
                               else wx.NOT_FOUND)

    # ---------- 검토 필요 표시 ----------
    def items_sum(self):
        return sum(parse_int(self.grid.GetCellValue(r, 1)) * parse_int(self.grid.GetCellValue(r, 2))
                   for r in range(self.grid.GetNumberRows()))

    def total_mismatch(self):
        if not self.total_tc.GetValue().strip() or not self.grid.GetNumberRows():
            return False
        return self.items_sum() != parse_int(self.total_tc.GetValue())

    def refresh_marks(self):
        mismatch = self.total_mismatch()
        for key, tc in (("store", self.store_tc), ("date", self.date_tc), ("total", self.total_tc)):
            marked = key in self.review or (key == "total" and mismatch and not self.confirmed)
            tc.SetBackgroundColour(REVIEW_BG if marked else wx.WHITE)
            tc.Refresh()
        for r in range(self.grid.GetNumberRows()):
            flagged = f"item:{r}" in self.review
            self.grid.SetCellValue(r, CHECK_COL, "" if flagged else "1")
            for c in range(4):
                self.grid.SetCellBackgroundColour(r, c, REVIEW_BG if flagged else PAPER)
        self.grid.ForceRefresh()

        text = self.total_tc.GetValue().strip()
        self.total_big.SetLabel(won(parse_int(text)) if text else "-")
        if mismatch:
            self.total_note.SetLabel(f"품목 합계 {won(self.items_sum())}와 다릅니다.")
            self.total_note.SetForegroundColour(WARN)
        else:
            self.total_note.SetLabel("")
        self.form.Layout()

    def touch(self):
        self.dirty = True
        self.refresh_marks()
        self.update_buttons()

    def on_field_edited(self, key):
        if key:
            self.review.discard(key)
        self.touch()

    def on_amount_blur(self, evt):
        tc = evt.GetEventObject()
        if tc.GetValue().strip():
            tc.ChangeValue(won(parse_int(tc.GetValue())))
        evt.Skip()

    # ---------- 불러오기 / 채우기 ----------
    def confirm_discard(self):
        if not (self.dirty and self.has_data()):
            return True
        dlg = wx.MessageDialog(self, "저장하지 않은 변경이 있습니다. 버리고 계속할까요?",
                               "영수증", wx.YES_NO | wx.NO_DEFAULT)
        ok = dlg.ShowModal() == wx.ID_YES
        dlg.Destroy()
        return ok

    def load_image(self, path):
        if self.reading:
            return
        if os.path.splitext(path)[1].lower() not in (".jpg", ".jpeg", ".png"):
            self.set_status("jpg 또는 png 이미지만 열 수 있습니다.", warn=True)
            return
        if not self.confirm_discard():
            return
        self.image_path = path
        self.record_id = None
        self.clear_form()
        self.view.set_image(path)
        self.refresh_list()
        self.set_status("영수증을 불러왔습니다. 텍스트 읽기를 누르세요.")
        self.update_buttons()

    def clear_form(self):
        self.review = set()
        self.confirmed = False
        self.extra = {}
        self.raw_text = ""
        self.dirty = False
        for tc in (self.store_tc, self.date_tc, self.total_tc, self.category_tc):
            tc.ChangeValue("")
        n = self.grid.GetNumberRows()
        if n:
            self.grid.DeleteRows(0, n)
        self.refresh_marks()

    def fill_form(self, rec):
        self.clear_form()
        self.store_tc.ChangeValue(rec.get("store") or "")
        self.date_tc.ChangeValue(rec.get("date") or "")
        self.category_tc.ChangeValue(rec.get("category") or "")
        if rec.get("total") is not None:
            self.total_tc.ChangeValue(won(rec["total"]))
        for it in rec.get("items") or []:
            self.append_row(it["name"], it["qty"], it["price"])
        self.extra = {k: rec.get(k) for k in ("supply_amount", "tax_amount")}
        self.review = set(rec.get("review") or [])
        self.confirmed = bool(rec.get("confirmed"))
        self.refresh_marks()
        self.update_buttons()

    def collect_record(self):
        items = [{"name": self.grid.GetCellValue(r, 0).strip(),
                  "qty": parse_int(self.grid.GetCellValue(r, 1)),
                  "price": parse_int(self.grid.GetCellValue(r, 2))}
                 for r in range(self.grid.GetNumberRows())]
        total = self.total_tc.GetValue().strip()
        marks = set(self.review)
        if self.total_mismatch() and not self.confirmed:
            marks.add("total")
        return {"id": self.record_id,
                "store": self.store_tc.GetValue().strip(),
                "date": self.date_tc.GetValue().strip(),
                "category": self.category_tc.GetValue().strip(),
                "items": items,
                "total": parse_int(total) if total else None,
                "supply_amount": self.extra.get("supply_amount"),
                "tax_amount": self.extra.get("tax_amount"),
                "raw_text": self.raw_text,
                "confirmed": self.confirmed,
                "review": sorted(marks)}

    # ---------- 품목 표 ----------
    def append_row(self, name="", qty=1, price=0):
        self.grid.AppendRows(1)
        r = self.grid.GetNumberRows() - 1
        self.grid.SetCellValue(r, 0, name)
        self.grid.SetCellValue(r, 1, str(qty))
        self.grid.SetCellValue(r, 2, f"{price:,}")
        for c in (1, 2):
            self.grid.SetCellAlignment(r, c, wx.ALIGN_RIGHT, wx.ALIGN_CENTRE)
        return r

    def on_cell_changed(self, evt):
        r, c = evt.GetRow(), evt.GetCol()
        if c == 2:
            self.grid.SetCellValue(r, c, f"{parse_int(self.grid.GetCellValue(r, c)):,}")
        self.review.discard(f"item:{r}")   # 직접 고친 품목은 확인한 것으로 본다
        self.touch()
        evt.Skip()

    def on_cell_click(self, evt):
        r, c = evt.GetRow(), evt.GetCol()
        if c != CHECK_COL:
            evt.Skip()
            return
        key = f"item:{r}"
        if key in self.review:
            self.review.discard(key)
        else:
            self.review.add(key)
        self.touch()

    def on_add_row(self, _evt):
        r = self.append_row()
        self.grid.GoToCell(r, 0)
        self.touch()

    def on_del_row(self, _evt):
        rows = self.grid.GetSelectedRows() or [self.grid.GetGridCursorRow()]
        for r in sorted(rows, reverse=True):
            if 0 <= r < self.grid.GetNumberRows():
                self.grid.DeleteRows(r, 1)
                shifted = set()
                for k in self.review:
                    if k.startswith("item:"):
                        i = int(k[5:])
                        if i == r:
                            continue
                        k = f"item:{i - 1 if i > r else i}"
                    shifted.add(k)
                self.review = shifted
        self.touch()

    # ---------- 버튼 동작 ----------
    def on_open(self, _evt):
        dlg = wx.FileDialog(self, "영수증 불러오기", wildcard=IMAGE_WILDCARD,
                            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        if dlg.ShowModal() == wx.ID_OK:
            self.load_image(dlg.GetPath())
        dlg.Destroy()

    def on_select(self, evt):
        idx = evt.GetSelection()
        if not (0 <= idx < len(self.list.records)):
            return
        rec = self.list.records[idx]
        if rec["id"] == self.record_id:
            return
        if not self.confirm_discard():
            self.list.SetSelection(self.list.index_of(self.record_id) if self.record_id
                                   else wx.NOT_FOUND)
            return
        self.record_id = rec["id"]
        self.image_path = store.image_path(rec)
        self.view.set_image(self.image_path)
        self.fill_form(rec)
        self.raw_text = rec.get("raw_text") or ""
        self.dirty = False
        self.set_status("저장한 영수증을 열었습니다. 고친 뒤 저장하면 덮어씁니다.")
        self.update_buttons()

    def on_delete(self, _evt):
        if self.record_id is None:
            return
        dlg = wx.MessageDialog(self, "선택한 영수증을 삭제할까요? 되돌릴 수 없습니다.",
                               "삭제", wx.YES_NO | wx.NO_DEFAULT)
        ok = dlg.ShowModal() == wx.ID_YES
        dlg.Destroy()
        if not ok:
            return
        try:
            store.delete(self.record_id)
        except OSError as e:
            self.set_status(f"삭제하지 못했습니다: {e}", warn=True)
            return
        self.record_id = None
        self.image_path = None
        self.raw_text = ""
        self.clear_form()
        self.view.set_image(None)
        self.refresh_list()
        self.set_status("영수증을 삭제했습니다.")
        self.update_buttons()

    def on_read(self, _evt):
        key = self.api_key.GetValue().strip()
        if not key:
            self.set_status(KEY_HINT, warn=True)
            self.api_key.SetFocus()
            return
        if self.has_data():
            ask = wx.MessageDialog(self, "지금 입력된 내용이 읽은 결과로 바뀝니다. 계속할까요?",
                                   "다시 읽기", wx.YES_NO | wx.NO_DEFAULT)
            ok = ask.ShowModal() == wx.ID_YES
            ask.Destroy()
            if not ok:
                return
        self.reading = True
        self.set_status("텍스트를 읽는 중…")
        self.update_buttons()
        path = self.image_path

        def work():
            try:
                wx.CallAfter(self.on_read_done, ocr.read_receipt(path, key), None)
            except ocr.OcrError as e:
                wx.CallAfter(self.on_read_done, None, str(e))

        threading.Thread(target=work, daemon=True).start()

    def on_read_done(self, rec, error):
        self.reading = False
        if error:
            self.set_status(error, warn=True)
            self.update_buttons()
            return
        rec["category"] = self.category_tc.GetValue().strip()   # 분류는 다시 읽어도 유지
        self.fill_form(rec)
        self.raw_text = rec.get("raw_text") or ""
        self.dirty = True
        self.update_buttons()
        n = len(self.review)
        if n:
            self.set_status(f"읽기를 마쳤습니다. 노란 칸 {n}곳은 검토가 필요합니다.", warn=True)
        else:
            self.set_status("읽기를 마쳤습니다. 내용을 확인하고 저장하세요.")

    def on_confirm(self, _evt):
        self.review = set()
        self.confirmed = True
        self.touch()
        self.set_status("확인됨으로 표시했습니다. 저장하면 반영됩니다.")

    def on_save(self, _evt):
        rec = self.collect_record()
        try:
            self.record_id = store.save(rec, self.image_path)
        except OSError as e:
            self.set_status(f"저장하지 못했습니다: {e}", warn=True)
            return
        self.image_path = store.image_path(store.load(self.record_id)) or self.image_path
        self.dirty = False
        self.refresh_list()
        self.update_buttons()
        left = len(rec["review"])
        if self.confirmed or not left:
            self.set_status("저장했습니다.")
        else:
            self.set_status(f"저장했습니다. 검토 필요 {left}곳이 남아 있습니다.", warn=True)

    def on_pdf(self, _evt):
        records = store.list_records()
        if not records:
            return
        dlg = wx.FileDialog(self, "PDF로 내보내기", defaultFile="영수증_제출_자료.pdf",
                            wildcard="PDF (*.pdf)|*.pdf", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT)
        if dlg.ShowModal() == wx.ID_OK:
            try:
                pdf_export.export_pdf(records, dlg.GetPath())
                self.set_status(f"저장한 영수증 {len(records)}건을 PDF로 내보냈습니다.")
            except (OSError, RuntimeError) as e:
                self.set_status(f"PDF를 만들지 못했습니다: {e}", warn=True)
        dlg.Destroy()


if __name__ == "__main__":
    app = wx.App()
    MainFrame().Show()
    app.MainLoop()
