"""영수증 OCR 처리 시스템 - UI 목업 (실제 OCR/저장 없음, 샘플 데이터로 동작)."""
import wx
import wx.grid
import wx.lib.buttons as buttons

DESK = wx.Colour(0xD9, 0xDC, 0xD6)
PAPER = wx.Colour(0xF6, 0xF7, 0xF4)
INK = wx.Colour(0x2A, 0x2E, 0x35)
INK_SUB = wx.Colour(0x6B, 0x70, 0x78)
STAMP = wx.Colour(0x2F, 0x5B, 0xA8)
WARN = wx.Colour(0xB7, 0x79, 0x1F)
RULE = wx.Colour(0xC4, 0xC8, 0xC1)

FACE = "Malgun Gothic"

SAMPLE = {
    "store": "한길마트 서초점",
    "date": "2026-11-28",
    "items": [
        ("우유 1L", 2, 2800),
        ("식빵", 1, 3500),
        ("계란 30구", 1, 7900),
        ("바나나 1송이", 1, 4200),
    ],
    "uncertain": {(3, 2)},  # 확인 필요 셀 (행, 열)
    "raw": (
        "한길마트 서초점\n2026-11-28 18:42\n"
        "우유 1L        2   5,600\n식빵           1   3,500\n"
        "계란 30구      1   7,900\n바나나 1송이   1   4,200\n"
        "합계               21,200\n"
    ),
}


def font(size, bold=False):
    return wx.Font(size, wx.FONTFAMILY_DEFAULT, wx.FONTSTYLE_NORMAL,
                   wx.FONTWEIGHT_SEMIBOLD if bold else wx.FONTWEIGHT_NORMAL,
                   faceName=FACE)


def won(n):
    return f"{n:,}원"


class ReceiptView(wx.Panel):
    """책상 위에 놓인 영수증 이미지. 목업에서는 종이만 그린다."""

    def __init__(self, parent):
        super().__init__(parent)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.loaded = False
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_SIZE, lambda e: (self.Refresh(), e.Skip()))

    def set_loaded(self, loaded):
        self.loaded = loaded
        self.Refresh()

    def on_paint(self, _evt):
        dc = wx.AutoBufferedPaintDC(self)
        gc = wx.GraphicsContext.Create(dc)
        w, h = self.GetClientSize()
        dc.SetBackground(wx.Brush(DESK))
        dc.Clear()

        if not self.loaded:
            gc.SetFont(font(11), INK_SUB)
            msg = "영수증 이미지를 여기에 끌어다 놓거나\n영수증 열기를 누르세요."
            y = h / 2 - 20
            for line in msg.split("\n"):
                tw, th = gc.GetTextExtent(line)[:2]
                gc.DrawText(line, (w - tw) / 2, y)
                y += th + 6
            return

        pw = min(w - 80, 340)
        ph = h - 60
        x, y = (w - pw) / 2, 30
        gc.SetBrush(wx.Brush(wx.Colour(0, 0, 0, 28)))
        gc.SetPen(wx.TRANSPARENT_PEN)
        gc.DrawRectangle(x + 4, y + 5, pw, ph)
        gc.SetBrush(wx.Brush(PAPER))
        gc.DrawRectangle(x, y, pw, ph)

        gc.SetFont(font(11, True), INK)
        gc.DrawText(SAMPLE["store"], x + 24, y + 24)
        gc.SetFont(font(9), INK_SUB)
        gc.DrawText(SAMPLE["date"] + " 18:42", x + 24, y + 50)
        gc.SetPen(wx.Pen(RULE, 1, wx.PENSTYLE_SHORT_DASH))
        gc.StrokeLine(x + 24, y + 78, x + pw - 24, y + 78)
        yy = y + 92
        for name, qty, price in SAMPLE["items"]:
            gc.SetFont(font(9), INK)
            gc.DrawText(name, x + 24, yy)
            right = f"{qty}   {qty * price:,}"
            tw = gc.GetTextExtent(right)[0]
            gc.DrawText(right, x + pw - 24 - tw, yy)
            yy += 26
        gc.StrokeLine(x + 24, yy + 6, x + pw - 24, yy + 6)
        total = sum(q * p for _, q, p in SAMPLE["items"])
        gc.SetFont(font(10, True), INK)
        gc.DrawText("합계", x + 24, yy + 18)
        t = f"{total:,}"
        gc.DrawText(t, x + pw - 24 - gc.GetTextExtent(t)[0], yy + 18)


class MainFrame(wx.Frame):
    def __init__(self):
        super().__init__(None, title="영수증 읽기", size=(1080, 700))
        self.SetMinSize((900, 600))
        self.SetBackgroundColour(DESK)

        root = wx.BoxSizer(wx.VERTICAL)
        body = wx.BoxSizer(wx.HORIZONTAL)

        self.view = ReceiptView(self)
        body.Add(self.view, 1, wx.EXPAND)
        body.Add(self.build_form(), 0, wx.EXPAND)
        root.Add(body, 1, wx.EXPAND)
        root.Add(self.build_bar(), 0, wx.EXPAND)
        self.SetSizer(root)

        self.set_status("영수증을 열어 주세요.")
        self.set_enabled(read=False, save=False)
        self.Centre()

    # ---------- 우측 입력 패널 ----------
    def label(self, parent, text):
        st = wx.StaticText(parent, label=text)
        st.SetFont(font(9))
        st.SetForegroundColour(INK_SUB)
        return st

    def build_form(self):
        panel = wx.Panel(self, size=(430, -1))
        panel.SetBackgroundColour(PAPER)
        s = wx.BoxSizer(wx.VERTICAL)
        pad = 24

        s.Add(self.label(panel, "상호명"), 0, wx.LEFT | wx.RIGHT | wx.TOP, pad)
        self.store = wx.TextCtrl(panel, style=wx.BORDER_SIMPLE)
        self.store.SetFont(font(13))
        self.store.SetForegroundColour(INK)
        s.Add(self.store, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, pad)

        s.Add(self.label(panel, "일자"), 0, wx.LEFT | wx.RIGHT | wx.TOP, pad)
        self.date = wx.TextCtrl(panel, style=wx.BORDER_SIMPLE)
        self.date.SetFont(font(13))
        self.date.SetForegroundColour(INK)
        s.Add(self.date, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, pad)

        # 품목 / 수량 / 가격
        head = wx.BoxSizer(wx.HORIZONTAL)
        head.Add(self.label(panel, "품목"), 1, wx.ALIGN_BOTTOM)
        self.btn_add = wx.Button(panel, label="품목 추가", style=wx.BU_EXACTFIT)
        self.btn_del = wx.Button(panel, label="선택 삭제", style=wx.BU_EXACTFIT)
        head.Add(self.btn_add, 0, wx.RIGHT, 6)
        head.Add(self.btn_del, 0)
        s.Add(head, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, pad)

        self.grid = wx.grid.Grid(panel)
        self.grid.CreateGrid(0, 3)
        for c, name in enumerate(("품목", "수량", "단가(원)")):
            self.grid.SetColLabelValue(c, name)
        self.grid.SetRowLabelSize(0)
        self.grid.SetColSize(0, 190)
        self.grid.SetColSize(1, 60)
        self.grid.SetColSize(2, 100)
        self.grid.SetDefaultRowSize(30)
        self.grid.SetColLabelSize(28)
        self.grid.SetDefaultCellFont(font(11))
        self.grid.SetLabelFont(font(9))
        self.grid.SetLabelTextColour(INK_SUB)
        self.grid.SetLabelBackgroundColour(PAPER)
        self.grid.SetDefaultCellTextColour(INK)
        self.grid.SetDefaultCellBackgroundColour(PAPER)
        self.grid.SetGridLineColour(RULE)
        self.grid.EnableDragGridSize(False)
        self.grid.SetSelectionMode(wx.grid.Grid.SelectRows)
        self.grid.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self.on_cell_changed)
        self.btn_add.Bind(wx.EVT_BUTTON, self.on_add_row)
        self.btn_del.Bind(wx.EVT_BUTTON, self.on_del_row)
        s.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, pad)

        # 금액: 가장 크게
        s.Add(self.label(panel, "금액"), 0, wx.LEFT | wx.RIGHT | wx.TOP, pad)
        self.total = wx.TextCtrl(panel, style=wx.BORDER_NONE | wx.TE_RIGHT)
        self.total.SetFont(font(22, True))
        self.total.SetForegroundColour(INK)
        self.total.SetBackgroundColour(PAPER)
        s.Add(self.total, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, pad)
        self.total_note = self.label(panel, "")
        s.Add(self.total_note, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.TOP, pad)

        # 읽은 원문 (접힘)
        self.raw_pane = wx.CollapsiblePane(panel, label="읽은 원문",
                                           style=wx.CP_NO_TLW_RESIZE)
        pane = self.raw_pane.GetPane()
        self.raw = wx.TextCtrl(pane, style=wx.TE_MULTILINE | wx.TE_READONLY,
                               size=(-1, 110))
        self.raw.SetFont(wx.Font(9, wx.FONTFAMILY_TELETYPE, wx.FONTSTYLE_NORMAL,
                                 wx.FONTWEIGHT_NORMAL, faceName="Consolas"))
        ps = wx.BoxSizer(wx.VERTICAL)
        ps.Add(self.raw, 1, wx.EXPAND)
        pane.SetSizer(ps)
        self.raw_pane.Bind(wx.EVT_COLLAPSIBLEPANE_CHANGED,
                           lambda e: panel.Layout())
        s.Add(self.raw_pane, 0, wx.EXPAND | wx.ALL, pad)

        panel.SetSizer(s)
        self.form = panel
        return panel

    # ---------- 하단 바 ----------
    def build_bar(self):
        bar = wx.Panel(self)
        bar.SetBackgroundColour(DESK)
        h = wx.BoxSizer(wx.HORIZONTAL)

        key_label = self.label(bar, "API 키")
        key_label.SetBackgroundColour(DESK)
        h.Add(key_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 16)
        self.api_key = wx.TextCtrl(bar, style=wx.TE_PASSWORD | wx.BORDER_SIMPLE,
                                   size=(200, -1))
        self.api_key.SetFont(font(10))
        self.api_key.Bind(wx.EVT_TEXT, self.on_key_changed)
        h.Add(self.api_key, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 8)
        self.key_state = wx.StaticText(bar, label="● 입력 전")
        self.key_state.SetFont(font(9))
        self.key_state.SetForegroundColour(INK_SUB)
        h.Add(self.key_state, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 8)

        self.status = wx.StaticText(bar, label="")
        self.status.SetFont(font(10))
        self.status.SetForegroundColour(INK)
        h.Add(self.status, 1, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 24)

        self.btn_open = wx.Button(bar, label="영수증 열기")
        self.btn_read = wx.Button(bar, label="텍스트 읽기")
        self.btn_save = buttons.GenButton(bar, label="저장")
        self.btn_save.SetBackgroundColour(STAMP)
        self.btn_save.SetForegroundColour(wx.WHITE)
        self.btn_save.SetFont(font(10, True))
        self.btn_save.SetBezelWidth(0)
        self.btn_save.SetMinSize((90, 34))
        for b in (self.btn_open, self.btn_read):
            b.SetMinSize((110, 34))
        h.Add(self.btn_open, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        h.Add(self.btn_read, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        h.Add(self.btn_save, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 16)

        self.btn_open.Bind(wx.EVT_BUTTON, self.on_open)
        self.btn_read.Bind(wx.EVT_BUTTON, self.on_read)
        self.btn_save.Bind(wx.EVT_BUTTON, self.on_save)

        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(h, 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 12)
        bar.SetSizer(outer)
        return bar

    # ---------- 상태 ----------
    def set_status(self, text, warn=False):
        self.status.SetLabel(text)
        self.status.SetForegroundColour(WARN if warn else INK)
        self.status.GetParent().Layout()

    def set_enabled(self, read, save):
        self.btn_read.Enable(read)
        self.btn_save.Enable(save)
        self.btn_save.SetBackgroundColour(STAMP if save else RULE)
        self.btn_save.Refresh()

    def on_key_changed(self, _evt):
        has = bool(self.api_key.GetValue().strip())
        self.key_state.SetLabel("● 입력됨" if has else "● 입력 전")
        self.key_state.SetForegroundColour(STAMP if has else INK_SUB)
        self.key_state.GetParent().Layout()

    # ---------- 동작 (목업) ----------
    def on_open(self, _evt):
        dlg = wx.FileDialog(self, "영수증 열기",
                            wildcard="이미지 (*.jpg;*.jpeg;*.png)|*.jpg;*.jpeg;*.png",
                            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        if dlg.ShowModal() == wx.ID_OK:
            self.view.set_loaded(True)
            self.set_enabled(read=True, save=False)
            self.set_status("영수증을 열었습니다. 텍스트 읽기를 누르세요.")
        dlg.Destroy()

    def on_read(self, _evt):
        if not self.api_key.GetValue().strip():
            self.set_status("API 키가 없습니다. API 키 입력란에 키를 입력하세요.",
                            warn=True)
            self.api_key.SetFocus()
            return
        self.set_status("텍스트를 읽는 중…")
        self.btn_read.Disable()
        wx.CallLater(900, self.fill_sample)

    def fill_sample(self):
        self.store.SetValue(SAMPLE["store"])
        self.date.SetValue(SAMPLE["date"])
        n = self.grid.GetNumberRows()
        if n:
            self.grid.DeleteRows(0, n)
        for r, (name, qty, price) in enumerate(SAMPLE["items"]):
            self.grid.AppendRows(1)
            self.grid.SetCellValue(r, 0, name)
            self.grid.SetCellValue(r, 1, str(qty))
            self.grid.SetCellValue(r, 2, f"{price:,}")
            self.grid.SetCellAlignment(r, 1, wx.ALIGN_RIGHT, wx.ALIGN_CENTRE)
            self.grid.SetCellAlignment(r, 2, wx.ALIGN_RIGHT, wx.ALIGN_CENTRE)
        for r, c in SAMPLE["uncertain"]:
            self.grid.SetCellBackgroundColour(r, c, wx.Colour(0xF3, 0xE3, 0xC3))
        self.raw.SetValue(SAMPLE["raw"])
        self.recalc_total()
        self.set_enabled(read=True, save=True)
        self.set_status("읽기를 마쳤습니다. 내용을 확인하고 저장하세요. "
                        "노란 칸은 확인이 필요합니다.")

    def parse_int(self, text):
        digits = "".join(ch for ch in text if ch.isdigit())
        return int(digits) if digits else 0

    def recalc_total(self):
        total = 0
        for r in range(self.grid.GetNumberRows()):
            total += (self.parse_int(self.grid.GetCellValue(r, 1))
                      * self.parse_int(self.grid.GetCellValue(r, 2)))
        self.total.SetValue(won(total))
        self.total_note.SetLabel("수량 × 단가의 합계입니다.")
        self.form.Layout()

    def on_cell_changed(self, evt):
        r, c = evt.GetRow(), evt.GetCol()
        if c == 2:
            self.grid.SetCellValue(r, c, f"{self.parse_int(self.grid.GetCellValue(r, c)):,}")
        self.grid.SetCellBackgroundColour(r, c, PAPER)
        self.recalc_total()
        evt.Skip()

    def on_add_row(self, _evt):
        self.grid.AppendRows(1)
        r = self.grid.GetNumberRows() - 1
        self.grid.SetCellValue(r, 1, "1")
        self.grid.SetCellValue(r, 2, "0")
        for c in (1, 2):
            self.grid.SetCellAlignment(r, c, wx.ALIGN_RIGHT, wx.ALIGN_CENTRE)
        self.grid.GoToCell(r, 0)
        self.recalc_total()

    def on_del_row(self, _evt):
        rows = self.grid.GetSelectedRows() or [self.grid.GetGridCursorRow()]
        for r in sorted(rows, reverse=True):
            if 0 <= r < self.grid.GetNumberRows():
                self.grid.DeleteRows(r, 1)
        self.recalc_total()

    def on_save(self, _evt):
        self.set_status("저장했습니다. (목업: 실제 저장은 하지 않습니다)")


if __name__ == "__main__":
    app = wx.App()
    MainFrame().Show()
    app.MainLoop()
