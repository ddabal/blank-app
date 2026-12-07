"""딸기 경매(경락) 데이터 수집 모듈.

데이터 출처: 공공데이터포털
  "한국농수산식품유통공사_전국 공영도매시장 실시간 경매정보"
  https://www.data.go.kr  (활용신청 후 발급받은 일반 인증키(Decoding) 사용)

API 키가 없으면 데모용 가상 데이터를 생성한다.
"""
from __future__ import annotations

import datetime as dt
import random
import re

import pandas as pd
import requests

API_URL = "https://apis.data.go.kr/B552845/katRealTime/trades"
ITEM_KEYWORD = "딸기"

# API 응답 필드 -> 앱 내부 컬럼명
FIELD_MAP = {
    "trd_clcln_ymd": "정산일자",
    "scsbd_dt": "경락일시",
    "whsl_mrkt_nm": "도매시장",
    "corp_nm": "법인",
    "gds_mclsf_nm": "품목",
    "gds_sclsf_nm": "품종",
    "plor_nm": "산지",
    "unit_qty": "단위수량",
    "unit_nm": "단위",
    "pkg_nm": "포장",
    "sz_nm": "크기",
    "grd_nm": "등급",
    "qty": "거래량",
    "scsbd_prc": "경락가",
}

# 주요 공영도매시장 (데모 데이터 생성용)
MARKETS = [
    "서울가락", "서울강서", "부산엄궁", "부산반여", "대구북부", "인천구월",
    "인천삼산", "광주각화", "광주서부", "대전오정", "대전노은", "울산",
    "수원", "안양", "안산", "구리", "춘천", "원주", "강릉", "청주",
    "충주", "천안", "전주", "익산", "정읍", "순천", "포항", "안동",
    "구미", "창원팔용", "창원내서", "진주",
]
REGIONS = {
    "경남 진주": 1.00, "경남 산청": 1.05, "충남 논산": 1.02, "충남 홍성": 0.98,
    "전남 담양": 1.03, "경남 밀양": 0.97, "전북 완주": 0.95, "경북 고령": 0.99,
}
VARIETIES = {"설향": 1.00, "금실": 1.25, "죽향": 1.20, "킹스베리": 1.60, "장희": 1.10}
GRADES = {"특": 1.25, "상": 1.00, "보통": 0.75}


def _to_kg(qty, unit) -> float | None:
    """단위수량·단위를 kg 으로 환산."""
    try:
        q = float(qty)
    except (TypeError, ValueError):
        return None
    u = str(unit or "").strip().lower()
    if u in ("kg", "킬로그램"):
        return q
    if u in ("g", "그램"):
        return q / 1000
    m = re.match(r"([\d.]+)\s*(kg|g)", u)
    if m:
        v = float(m.group(1))
        return q * (v if m.group(2) == "kg" else v / 1000)
    return None


def _finalize(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    df["경락가"] = pd.to_numeric(df["경락가"], errors="coerce")
    df["거래량"] = pd.to_numeric(df["거래량"], errors="coerce").fillna(1)
    df["중량kg"] = [_to_kg(q, u) for q, u in zip(df["단위수량"], df["단위"])]
    df["kg당가격"] = df["경락가"] / df["중량kg"]
    df["경락일시"] = pd.to_datetime(df["경락일시"], errors="coerce")
    df["시도"] = df["산지"].fillna("").str.split().str[0]
    return df.dropna(subset=["경락가"])


def fetch_api(service_key: str, date: dt.date, max_pages: int = 30,
              rows: int = 1000) -> pd.DataFrame:
    """공공데이터포털 실시간 경매정보 API 에서 해당 일자 딸기 경락 건을 가져온다."""
    records: list[dict] = []
    for page in range(1, max_pages + 1):
        params = {
            "serviceKey": service_key,
            "pageNo": page,
            "numOfRows": rows,
            "returnType": "json",
            "cond[trd_clcln_ymd::EQ]": date.strftime("%Y-%m-%d"),
        }
        r = requests.get(API_URL, params=params, timeout=20)
        r.raise_for_status()
        body = r.json().get("response", {}).get("body", {})
        items = body.get("items", {})
        items = items.get("item", []) if isinstance(items, dict) else items
        if isinstance(items, dict):
            items = [items]
        if not items:
            break
        records += [i for i in items if ITEM_KEYWORD in str(i.get("gds_mclsf_nm", ""))
                    or ITEM_KEYWORD in str(i.get("gds_sclsf_nm", ""))]
        total = int(body.get("totalCount") or 0)
        if page * rows >= total:
            break
    df = pd.DataFrame(records)
    if df.empty:
        return pd.DataFrame(columns=list(FIELD_MAP.values()))
    df = df.rename(columns=FIELD_MAP)
    for c in FIELD_MAP.values():
        if c not in df:
            df[c] = None
    return _finalize(df[list(FIELD_MAP.values())].copy())


def demo_data(date: dt.date, now: dt.datetime | None = None) -> pd.DataFrame:
    """API 키 없이 화면을 확인하기 위한 가상 경락 데이터 (실제 시세 아님)."""
    rng = random.Random(date.toordinal())
    now = now or dt.datetime.now()
    start = dt.datetime.combine(date, dt.time(0, 30))
    end = min(dt.datetime.combine(date, dt.time(9, 0)), now) if date == now.date() \
        else dt.datetime.combine(date, dt.time(9, 0))
    base = 13000 + 3000 * abs((date.month + 6) % 12 - 6) / 6  # 겨울철 고가
    rows = []
    for market in MARKETS:
        mk = rng.uniform(0.92, 1.08)
        for _ in range(rng.randint(8, 30)):
            t = start + (end - start) * rng.random() if end > start else start
            if t > end:
                continue
            region, rf = rng.choice(list(REGIONS.items()))
            var, vf = rng.choices(list(VARIETIES.items()), weights=[70, 10, 8, 5, 7])[0]
            grd, gf = rng.choices(list(GRADES.items()), weights=[25, 55, 20])[0]
            unit = rng.choice([2, 2, 2, 1, 0.5])
            per_kg = base * mk * rf * vf * gf * rng.uniform(0.85, 1.15)
            rows.append({
                "정산일자": date.isoformat(), "경락일시": t, "도매시장": market,
                "법인": f"{market}청과", "품목": "딸기", "품종": var, "산지": region,
                "단위수량": unit, "단위": "kg", "포장": "상자",
                "크기": rng.choice(["2L", "L", "M"]), "등급": grd,
                "거래량": rng.randint(5, 200), "경락가": round(per_kg * unit, -1),
            })
    return _finalize(pd.DataFrame(rows, columns=list(FIELD_MAP.values())))
