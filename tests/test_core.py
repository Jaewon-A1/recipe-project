import json
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ocr
import pdf_export
import store

GOOD = {
    "store": "한길마트", "date": "2026-11-28",
    "items": [{"name": "우유", "qty": 2, "price": 2800}, {"name": "식빵", "qty": 1, "price": 3500}],
    "supply_amount": 8273, "tax_amount": 827, "total": 9100, "uncertain": [], "raw_text": "원문",
}


class FakeClient:
    def __init__(self, content):
        create = lambda **kw: SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))])
        self.kwargs = None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._wrap(create)))

    def _wrap(self, create):
        def inner(**kw):
            self.kwargs = kw
            return create(**kw)
        return inner


def test_normalize_clean_receipt_needs_no_review():
    assert ocr.normalize(GOOD)["review"] == []


def test_normalize_marks_missing_and_mismatch():
    bad = dict(GOOD, store=None, total=9999)
    rec = ocr.normalize(bad)
    assert "store" in rec["review"] and "total" in rec["review"]


def test_normalize_marks_uncertain_item_and_model_flags():
    data = dict(GOOD, uncertain=["date"],
                items=[{"name": "우유", "qty": 2, "price": 2800, "uncertain": True},
                       {"name": "식빵", "qty": 1, "price": 3500}])
    review = ocr.normalize(data)["review"]
    assert "item:0" in review and "date" in review and "item:1" not in review


def test_amounts_accept_strings():
    assert ocr.to_int("21,200원") == 21200 and ocr.to_int(None) is None


def test_read_receipt_uses_gpt_4o_mini(tmp_path):
    img = tmp_path / "r.png"
    img.write_bytes(b"\x89PNG fake")
    client = FakeClient(json.dumps(GOOD))
    rec = ocr.read_receipt(str(img), "key", client=client)
    assert client.kwargs["model"] == "gpt-4o-mini" and rec["total"] == 9100


def test_read_receipt_bad_json_raises(tmp_path):
    img = tmp_path / "r.png"
    img.write_bytes(b"x")
    try:
        ocr.read_receipt(str(img), "key", client=FakeClient("not json"))
        assert False
    except ocr.OcrError:
        pass


def test_store_roundtrip_and_overwrite(tmp_path):
    img = tmp_path / "src.png"
    img.write_bytes(b"img")
    base = str(tmp_path / "data")
    rec = ocr.normalize(GOOD)
    rid = store.save(rec, str(img), base=base)
    loaded = store.load(rid, base=base)
    assert loaded["store"] == "한길마트" and store.image_path(loaded, base=base)
    loaded["store"] = "수정됨"
    assert store.save(loaded, store.image_path(loaded, base=base), base=base) == rid
    records = store.list_records(base=base)
    assert len(records) == 1 and records[0]["store"] == "수정됨"


def test_supply_tax_mismatch_is_not_flagged_but_kept():
    rec = ocr.normalize(dict(GOOD, supply_amount=1, tax_amount=1, uncertain=["tax_amount"]))
    assert rec["review"] == [] and rec["supply_amount"] == 1


def test_rapid_saves_never_share_an_id(tmp_path):
    base = str(tmp_path / "data")
    ids = {store.save(ocr.normalize(GOOD), base=base) for _ in range(50)}
    assert len(ids) == 50 and len(store.list_records(base=base)) == 50


def test_store_delete_removes_json_and_image(tmp_path):
    img = tmp_path / "src.png"
    img.write_bytes(b"img")
    base = str(tmp_path / "data")
    rid = store.save(ocr.normalize(GOOD), str(img), base=base)
    store.delete(rid, base=base)
    assert os.listdir(base) == [] and store.list_records(base=base) == []


def test_group_by_date_orders_and_puts_missing_date_last():
    recs = [{"date": "2026-02-01", "store": "b"}, {"date": "", "store": "x"},
            {"date": "2026-01-01", "store": "a"}, {"date": "2026-02-01", "store": "c"}]
    groups = pdf_export.group_by_date(recs)
    assert [g[0] for g in groups] == ["2026-01-01", "2026-02-01", pdf_export.NO_DATE]
    assert len(groups[1][1]) == 2


def test_pdf_export_creates_file(tmp_path):
    out = tmp_path / "out.pdf"
    recs = [dict(ocr.normalize(GOOD), category="식비", confirmed=True),
            dict(ocr.normalize(dict(GOOD, date="")), saved_at="x")]
    pdf_export.export_pdf(recs, str(out))
    assert out.read_bytes().startswith(b"%PDF")
