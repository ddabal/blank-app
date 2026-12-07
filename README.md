# 🍓 전국 딸기 경매시세

전국 공영도매시장의 딸기 경락(경매) 가격을 한 화면에서 보는 Streamlit 웹서비스입니다.

- 평균·최고·최저 kg당 경락가, 총 거래량, 경락 시장 수
- 시장별 / 산지별 / 품종·등급별 / 30분 단위 시간대별 시세
- 경락 내역 원본 표 + CSV 다운로드
- 1·5·10분 자동 새로고침

## 데이터

공공데이터포털 **「한국농수산식품유통공사_전국 공영도매시장 실시간 경매정보」** API를 씁니다.

1. https://www.data.go.kr 에서 위 API를 활용신청합니다.
2. 발급받은 일반 인증키(Decoding)를 `.streamlit/secrets.toml`에 넣거나 사이드바에 입력합니다.

```toml
DATA_GO_KR_KEY = "발급받은_키"
```

키가 없으면 화면 확인용 **데모 데이터**(가상 값)가 표시됩니다.

## 실행

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```
