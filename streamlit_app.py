import datetime as dt
import os

import pandas as pd
import plotly.express as px
import streamlit as st

from auction_data import demo_data, fetch_api

st.set_page_config(page_title="전국 딸기 경매시세", page_icon="🍓", layout="wide")

KST = dt.timezone(dt.timedelta(hours=9))
now = dt.datetime.now(KST).replace(tzinfo=None)


def get_key() -> str:
    try:
        return st.secrets.get("DATA_GO_KR_KEY", "")
    except Exception:
        return os.environ.get("DATA_GO_KR_KEY", "")


# ---------------- 사이드바 ----------------
with st.sidebar:
    st.header("🍓 설정")
    date = st.date_input("경매일", now.date(), max_value=now.date())
    key = st.text_input("공공데이터포털 인증키", get_key(), type="password",
                        help="data.go.kr 「전국 공영도매시장 실시간 경매정보」 활용신청 후 받은 Decoding 키")
    refresh = st.select_slider("자동 새로고침", ["끄기", "1분", "5분", "10분"], "5분")
    st.caption("경매는 보통 새벽 0시~오전 9시에 진행됩니다.")


@st.cache_data(ttl=60, show_spinner="경매 데이터를 불러오는 중…")
def load(key: str, date: dt.date, bucket: int) -> tuple[pd.DataFrame, str]:
    if key:
        try:
            return fetch_api(key, date), "api"
        except Exception as e:  # noqa: BLE001
            st.session_state["api_error"] = str(e)
    return demo_data(date, now), "demo"


def wavg(g: pd.DataFrame, col: str = "kg당가격") -> float:
    g = g.dropna(subset=[col])
    return (g[col] * g["거래량"]).sum() / g["거래량"].sum() if len(g) else float("nan")


interval = {"끄기": None, "1분": 60, "5분": 300, "10분": 600}[refresh]


@st.fragment(run_every=interval)
def dashboard():
    bucket = int(dt.datetime.now().timestamp() // (interval or 10**9))
    df, source = load(key, date, bucket)

    st.title("🍓 전국 공영도매시장 딸기 경매시세")
    c1, c2 = st.columns([3, 1])
    c1.caption(f"{date:%Y년 %m월 %d일} 경락 기준 · 마지막 갱신 {dt.datetime.now(KST):%H:%M:%S}")
    if source == "demo":
        c2.warning("데모 데이터 (실제 시세 아님)")
        if "api_error" in st.session_state:
            st.error(f"API 호출 실패: {st.session_state.pop('api_error')}")
    else:
        c2.success("실시간 API 연결됨")

    if df.empty:
        st.info("선택한 날짜에 딸기 경락 데이터가 없습니다. (휴장일이거나 아직 경매 전일 수 있습니다)")
        return

    # 필터
    f1, f2, f3 = st.columns(3)
    var = f1.multiselect("품종", sorted(df["품종"].dropna().unique()))
    grd = f2.multiselect("등급", sorted(df["등급"].dropna().unique()))
    mkt = f3.multiselect("도매시장", sorted(df["도매시장"].dropna().unique()))
    if var:
        df = df[df["품종"].isin(var)]
    if grd:
        df = df[df["등급"].isin(grd)]
    if mkt:
        df = df[df["도매시장"].isin(mkt)]
    if df.empty:
        st.info("조건에 맞는 경락 건이 없습니다.")
        return

    # KPI
    k = st.columns(5)
    k[0].metric("평균 경락가 (kg당)", f"{wavg(df):,.0f}원")
    k[1].metric("최고 (kg당)", f"{df['kg당가격'].max():,.0f}원")
    k[2].metric("최저 (kg당)", f"{df['kg당가격'].min():,.0f}원")
    k[3].metric("총 거래량", f"{df['거래량'].sum():,.0f}")
    k[4].metric("경락 시장 수", f"{df['도매시장'].nunique()}곳")

    tab1, tab2, tab3, tab4 = st.tabs(["🏪 시장별", "🌱 산지·품종별", "⏱ 시간대별", "📋 경락 내역"])

    with tab1:
        by = (df.groupby("도매시장").apply(lambda g: pd.Series({
            "kg당 평균가": wavg(g), "거래량": g["거래량"].sum(), "건수": len(g)}),
            include_groups=False).reset_index().sort_values("kg당 평균가", ascending=False))
        fig = px.bar(by, x="도매시장", y="kg당 평균가", color="kg당 평균가",
                     color_continuous_scale="Reds", hover_data=["거래량", "건수"])
        fig.update_layout(height=420, coloraxis_showscale=False, yaxis_title="원/kg")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(by.style.format({"kg당 평균가": "{:,.0f}", "거래량": "{:,.0f}", "건수": "{:,.0f}"}),
                     use_container_width=True, hide_index=True)

    with tab2:
        a, b = st.columns(2)
        reg = df.groupby("산지").apply(lambda g: wavg(g), include_groups=False) \
            .rename("kg당 평균가").reset_index().sort_values("kg당 평균가")
        a.plotly_chart(px.bar(reg, x="kg당 평균가", y="산지", orientation="h",
                              title="산지별 kg당 평균가", color_discrete_sequence=["#e63946"]),
                       use_container_width=True)
        b.plotly_chart(px.box(df, x="품종", y="kg당가격", color="등급",
                              title="품종·등급별 kg당 가격 분포"),
                       use_container_width=True)

    with tab3:
        t = df.dropna(subset=["경락일시"]).set_index("경락일시").sort_index()
        if t.empty:
            st.info("경락 시각 정보가 없습니다.")
        else:
            ts = t.groupby(pd.Grouper(freq="30min")).apply(
                lambda g: pd.Series({"kg당 평균가": wavg(g), "거래량": g["거래량"].sum()}),
                include_groups=False).dropna().reset_index()
            fig = px.line(ts, x="경락일시", y="kg당 평균가", markers=True,
                          title="30분 단위 kg당 평균 경락가")
            fig.update_traces(line_color="#e63946")
            st.plotly_chart(fig, use_container_width=True)
            st.plotly_chart(px.bar(ts, x="경락일시", y="거래량", title="30분 단위 거래량"),
                            use_container_width=True)

    with tab4:
        cols = ["경락일시", "도매시장", "법인", "품종", "산지", "등급", "크기",
                "단위수량", "단위", "거래량", "경락가", "kg당가격"]
        view = df[cols].sort_values("경락일시", ascending=False)
        st.dataframe(view, use_container_width=True, hide_index=True,
                     column_config={"경락가": st.column_config.NumberColumn(format="%d원"),
                                    "kg당가격": st.column_config.NumberColumn(format="%d원"),
                                    "경락일시": st.column_config.DatetimeColumn(format="HH:mm")})
        st.download_button("CSV 다운로드", view.to_csv(index=False).encode("utf-8-sig"),
                           f"strawberry_auction_{date}.csv", "text/csv")

    st.caption("출처: 한국농수산식품유통공사 전국 공영도매시장 실시간 경매정보 (공공데이터포털). "
               "kg당 가격은 단위중량으로 환산한 값이며 평균은 거래량 가중평균입니다.")


dashboard()
