"""OpenAI(gpt-4o-mini)로 영수증 이미지를 읽고 핵심 항목을 추출한다."""
import base64
import json
import mimetypes

MODEL = "gpt-4o-mini"

PROMPT = """너는 영수증 판독기다. 영수증 이미지를 읽고 아래 JSON 형식으로만 답하라.
읽을 수 없거나 확신이 없는 값은 지어내지 말고 null(문자열/숫자) 로 두고, 애매하면 uncertain 에 표시하라.

{
  "store": "사용처(상호명)",
  "date": "사용 일자 YYYY-MM-DD",
  "items": [{"name": "품목명", "qty": 수량(정수), "price": 단가(정수, 원), "uncertain": false}],
  "supply_amount": 공급가액(정수 또는 null),
  "tax_amount": 부가세(정수 또는 null),
  "total": 최종 결제 금액(정수. 공급가/부가세/소계가 아니라 실제 지불한 합계),
  "uncertain": ["store", "date", "total", "supply_amount", "tax_amount" 중 확신 없는 항목],
  "raw_text": "영수증에서 읽은 전체 글자"
}
금액은 숫자만(쉼표, 원 표시 없이) 쓴다."""


class OcrError(Exception):
    pass


def to_int(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    return int(digits) if digits else None


def image_data_url(path):
    mime = mimetypes.guess_type(path)[0] or "image/jpeg"
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def normalize(data):
    """모델 응답을 화면/저장용 레코드로 정리하고 '검토 필요' 항목을 계산한다."""
    items = []
    review = set(data.get("uncertain") or [])
    for i, it in enumerate(data.get("items") or []):
        name = (it.get("name") or "").strip()
        qty, price = to_int(it.get("qty")), to_int(it.get("price"))
        if not name or qty is None or price is None or it.get("uncertain"):
            review.add(f"item:{i}")
        items.append({"name": name, "qty": qty if qty is not None else 1,
                      "price": price if price is not None else 0})

    rec = {
        "store": (data.get("store") or "").strip(),
        "date": (data.get("date") or "").strip(),
        "items": items,
        "supply_amount": to_int(data.get("supply_amount")),
        "tax_amount": to_int(data.get("tax_amount")),
        "total": to_int(data.get("total")),
        "raw_text": data.get("raw_text") or "",
    }
    # 화면에 보이는 항목(사용처/일자/금액/품목)만 검토 대상으로 삼는다.
    review = {k for k in review | check_review(rec)
              if k in ("store", "date", "total") or k.startswith("item:")}
    rec["review"] = sorted(review)
    return rec


def check_review(rec):
    """값이 비었거나 서로 맞지 않으면 검토 필요로 표시한다."""
    review = set()
    if not rec["store"]:
        review.add("store")
    if not rec["date"]:
        review.add("date")
    if rec["total"] is None:
        review.add("total")
    elif rec["items"]:
        items_sum = sum(i["qty"] * i["price"] for i in rec["items"])
        if items_sum != rec["total"]:
            review.add("total")
    return review


def read_receipt(image_path, api_key, client=None):
    """영수증 이미지를 읽어 정리된 레코드를 돌려준다."""
    if client is None:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": image_data_url(image_path)}},
            ]}],
        )
        data = json.loads(resp.choices[0].message.content)
    except json.JSONDecodeError as e:
        raise OcrError("읽은 결과를 해석하지 못했습니다. 다시 시도하세요.") from e
    except Exception as e:  # 인증/네트워크/요청 오류를 한 곳에서 안내
        raise OcrError(f"읽기에 실패했습니다: {e}") from e
    return normalize(data)
