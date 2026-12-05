# v1.5.0
# [버전 히스토리 - 내림차순]
#   v1.5.0 (2026-12-06): 해외 시세 추가 - 해외주식(HHDFS00000300) + 해외지수/환율/금(FHKST03030100)
#   v1.4.1 (2026-11-07): 토큰 발급 경쟁·재시도 폭주 방지 + 장외 종가 재시도
#   v1.4.0: 이동평균선(MA) 정식 릴리즈
#   v1.3.2: 수급(네이버 스크랩) 정식 릴리즈
#   v1.0.0: WebSocket 실시간 체결 + 지수 REST
#
# v1.5.0 (2026-12-06): 해외 시세 추가 (사용자 요청 "해외시세도 받고 싶은데 / KIS에서 받을 수 있을까")
#   [개요] SmallTV 주식 화면에 미국 주식·나스닥 등을 같이 띄우려고 추가.
#   (1) 해외주식: 해외주식 현재체결가(HHDFS00000300). 등락은 KIS의 diff/rate를 그대로
#       믿지 않고 last(현재가) - base(전일종가)로 직접 계산 - 해외 diff가 부호 없는 절대값으로
#       오는지 공식 예제로 확인이 안 돼서, 부호가 틀릴 여지를 아예 없앰. base가 없을 때만 rate 사용.
#   (2) 해외지수/환율/금: 기간별시세(FHKST03030100)의 output1(현재가 요약)만 사용.
#   (3) 별도 태스크(_run_overseas_poll)로 돌림 - 국내 WebSocket/지수/수급/MA 루프와 독립이라
#       해외 쪽 실패가 국내 센서에 번지지 않음. 토큰은 v1.4.1의 잠금(_token_lock)을 그대로 공유.
#   (4) 해외장이 열려 있을 때만 설정 간격(기본 30초)으로, 닫혀 있으면 10분 간격으로 조회 -
#       미국 서머타임은 거래소 시간대(America/New_York)로 계산해서 자동 반영.
#   (5) 가격 0 이하 응답(점검 시간 등)은 무시하고 마지막 정상값 유지 - 국내 지수와 같은 방식.
#   ⚠ 실제 앱키로 살아있는 응답을 직접 테스트하지 못했음. 첫 실행 때 log.debug의 원본 응답을
#     한번 확인 권장 (특히 COMP/SPX 같은 지수코드와 환율·금 코드).
#
# v1.0.0
# KIS 실시간 시세 Coordinator
# - WebSocket (H0STCNT0): 장중 실시간 체결가
# - REST (FHKST01010100): 장외 종가 조회
# - REST (FHPUP02100000): 코스피/코스닥 지수 조회
# - 장외 시간 자동 대기, 장 시작 시 자동 연결
# - 연결 끊김 자동 재연결
# v1.2.0: KIS access token 자체 발급 (kis_token_cache.json 의존 제거)
# v1.3.0: 종목별 기관/외국인/개인 순매수(수급) polling 추가
#   [개요] 웹소켓 체결(H0STCNT0)에는 투자자 구분이 없어서, 지수 polling과 동일한 패턴으로
#   REST(FHKST01010900, 주식현재가 투자자)를 별도 태스크로 주기 조회함.
#   기존 self.data[entity_name]을 통째로 덮어쓰면 가격 정보가 날아가므로, 수급 값은
#   기존 캐시에 "병합"해서 _notify 하도록 구현 (아래 _run_investor_poll 참고).
#   ⚠ 주의: FHKST01010900 TR_ID와 필드명(orgn_ntby_qty 등)은 KIS 공식 문서/커뮤니티 자료
#   기준으로 확인했지만, 실제 앱키로 살아있는 응답을 직접 테스트하지는 못했음.
#   처음 실행 시 로그(log.debug)로 실제 응답 구조를 한번 확인해보는 걸 권장.
# v1.4.0: 코스피/코스닥 "시장 전체" 수급(기관/외국인/개인 순매수) 추가
#   [개요] KIS에는 시장 전체 기준 투자자매매동향 TR_ID를 못 찾아서, 대신 KRX 데이터를
#   직접 감싸는 pykrx 라이브러리를 씀. pykrx는 동기(sync) 라이브러리라서 HA의 비동기
#   이벤트 루프를 막지 않도록 hass.async_add_executor_job으로 별도 스레드에서 실행함.
#   지수 polling(_run_index_poll)과는 별개로, 종목 수급과 같은 _run_investor_poll
#   루프 안에서 같이 처리 (업데이트 주기가 어차피 같은 수준이라 태스크를 늘리지 않음).
# v1.3.1.1: 지수 수급을 KIS REST(FHPDK01010200, 업종 투자자매매동향)로 우선 시도하고,
#   실패하면 pykrx로 자동 대체(fallback)하도록 변경.
#   [개요] 사용자가 KIS 가이드에서 지수용 TR_ID를 찾아줌. 다만 Claude가 독립적으로
#   재검증은 못한 값이라, 혹시 틀렸을 때를 대비해 기존 pykrx 경로를 지우지 않고
#   "1차 시도: KIS REST → 실패 시 2차 시도: pykrx" 순서로 이중 안전망을 만듦.
#   원본 응답은 log.debug로 그대로 남겨서, 필드명이 안 맞으면 로그 보고 바로 고칠 수 있게 함.
# v1.3.1.2: 수급 딕셔너리 키를 institution_buy/foreign_buy_qty/individual_buy →
#   investor_institution_buy/investor_foreign_buy/investor_individual_buy 로 리네임.
#   기존 이름이 서로 통일이 안 돼있었고, 기존 foreign_buy(현재가 API 값)와 헷갈린다는
#   피드백을 반영 (sensor.py 쪽 상세 설명 참고).
# v1.3.1.4: pykrx가 KRX 서버로부터 계속 빈 응답/차단을 당하는 문제(100% 실패, 18시간+)가
#   해결되지 않아서, pykrx보다 먼저 시도할 대체 경로로 네이버 금융 "투자자별 매매동향"
#   페이지 직접 파싱을 추가함 (_fetch_index_investor_naver / _sync_parse_naver_investor_html).
#   [개요] 이 방식도 제가(Claude) 직접 네이버 페이지에 접근해서 테스트해보진 못했음
#   (제 web_fetch 도구가 finance.naver.com을 차단 목록으로 막고 있음) — pykrx 제작자의
#   공개 참고 구현(GitHub Gist)에서 확인한 테이블 구조를 기준으로 작성했고, 컬럼명이
#   달라도 최대한 안 죽게 방어적으로 짰음. 우선순위: (비활성)KIS REST → 네이버 스크랩 →
#   pykrx(최후 폴백). pandas/lxml을 새 의존성으로 manifest.json에 추가함.
# v1.3.1.5: _notify가 dict를 통째로 덮어써서 수급(investor_*) 필드가 다음 가격 polling에
#   지워지던 버그 수정 (아래 _notify 함수 주석 참고). 사용자 실기기 테스트로 네이버 스크랩 +
#   이 버그 수정까지 정상 동작 확인됨.
# v1.3.2: 위 1.3.1.1~1.3.1.5 테스트 사이클에서 나온 변경사항을 정식 버전으로 확정.
#   [개요] 사용자가 실제 HA 서버(코스피/코스닥 둘 다)에서 네이버 스크랩 기반 지수 수급이
#   정상 조회되고, 가격 polling에도 값이 안 지워지고 유지되는 것까지 확인해줌 → 테스트
#   완료로 판단하고 4자리 테스트 버전 표기를 3자리 정식 버전으로 전환. 기능적으로 1.3.1.5와
#   동일 (코드 변경 없음, 버전 번호만 정리).
# v1.5.0: 이동평균선(MA) 센서 추가
#   [개요] FHKST03010100(국내주식기간별시세, 종목/지수 공용)로 일별 종가 히스토리를
#   받아와 사용자가 지정한 기간(예: 10일/30일/200일, 자유 입력)의 단순이동평균(SMA)을
#   직접 계산 - _fetch_period_closes()/_run_ma_poll() 신규. 같은 종목/지수에 여러
#   기간이 설정돼 있으면 히스토리 조회를 한 번만 재사용해서 API 호출을 아낌.
#   ⚠ 지수(코스피/코스닥) 조회 시 FID_COND_MRKT_DIV_CODE="U" 사용은 공식 문서로
#   100% 검증 못한 값 - 기존 수급 API들과 동일하게 log.debug로 원본 응답을 남겨둠.
# v1.5.1: 지수 MA에 pykrx 폴백 추가
#   [개요] inquire-daily-itemchartprice의 공식 문서상 FID_COND_MRKT_DIV_CODE는
#   "J"(주식/ETF/ETN)와 "W"(ELW)만 확인되고 "U"(지수)는 검증되지 않음 - 이
#   엔드포인트가 지수 자체를 지원 안 할 가능성이 실제로 있음. KIS REST로 지수
#   히스토리를 하나도 못 받으면(collected 비어있음) pykrx.get_index_ohlcv()로
#   자동 폴백하도록 _sync_fetch_index_ohlcv_closes() 신규 추가 - 기존 수급 조회의
#   "KIS 우선 → 실패 시 pykrx" 이중 안전망과 동일한 패턴. pykrx의 지수 코드 체계가
#   KIS 자체 코드(0001/1001)와 달라서(커뮤니티 예제 기준 1001=코스피/2001=코스닥)
#   const.py에 별도 매핑(PYKRX_INDEX_OHLCV_CODE) 추가.
# v1.5.3: 지수 MA 3차 폴백(네이버 금융) 추가
#   [개요] 실사용 로그로 pykrx 폴백까지 KeyError('지수명')로 실패하는 게 확인됨
#   (수급 조회 때 pykrx가 KRX로부터 장시간 차단당했던 것과 같은 유형의 문제로
#   추정). KIS REST → pykrx 둘 다 실패하면, 수급 조회에서 이미 실전 검증된 것과
#   같은 소스(네이버 금융 "코스피/코스닥 일별시세" 페이지)로 마지막 폴백하도록
#   _fetch_index_history_naver()/_sync_parse_naver_index_day_html() 신규 추가.
#   한 페이지에 약 10일치만 나와서 여러 페이지를 순회하며 모음.
# v1.5.4: 네이버 지수 히스토리 폴백이 실전에서 200일 요청에 150일만 모으고
#   멈추는 문제 확인(로그로 실측). "새 날짜 0개인 페이지 1번"만 나와도 바로
#   중단하던 조기종료 조건이 너무 성급했던 것으로 추정 - 연속 3번 "새 데이터
#   없음"이 나와야 진짜 종료로 판단하도록 완화, 페이지 상한도 늘림.
# v1.4.0: 위 v1.5.0~v1.5.4 개발/테스트 사이클을 정식 릴리즈로 확정.
# v1.4.1 (2026-11-07): 토큰 발급 경쟁·재시도 폭주 방지 + 장외 종가 재시도(사용자 확정 "일단 두개해주고").
#   [배경] 11/07(토) 재시작 뒤 KOSPI·종목이 전부 '-'. 로그: 09:35부터 "token 발급 제한(EGW00133)" 29회,
#   "access token 발급 실패(EGW00002 서버 에러)" 12회. 한투 서버 쪽 문제(주말 점검 추정)에, 종가·지수·수급·MA
#   4개 작업이 각자 동시에 토큰을 요청하고 1분 뒤 또 동시에 재시도해서 발급 제한까지 겹침.
#   그리고 시작할 때 종가 조회가 한 번 실패하면 장 시작(평일 09:00)까지 다시 안 받아서 계속 '-'였음.
#   (1) 토큰 발급을 asyncio.Lock으로 한 번에 하나만 - 나머지 작업은 기다렸다가 받은 토큰을 같이 씀
#   (2) 발급에 실패하면 5분 동안은 새로 요청하지 않음(각 작업이 따로 재시도하며 제한을 다시 거는 것 방지)
#   (3) 장외 대기 중 종목 종가가 하나도 없으면 10분마다 종가 조회 다시 시도(서버가 돌아오면 재시작 없이 채워짐)
#   * 매매 스크립트들의 kis_token_cache.json 공유는 하지 않음 - 이 통합의 앱 키가 같은지 키 파일을 열지 않고는
#     확인할 수 없어서(다른 키의 토큰을 쓰면 오류)
#   [개요] 사용자 실제 HA 서버에서 종목 MA(삼성전자 20일선 등)뿐 아니라 지수
#   MA(코스피 200일선, 3단계 폴백 중 네이버 경로)까지 정상 조회되는 것을
#   최종 확인함. v1.3.2와 동일한 패턴으로 4자리 개발 버전(1.5.x)을 3자리
#   정식 버전으로 정리 - MA는 버그수정이 아닌 신규 기능이라 1.3.2 → 1.4.0으로
#   minor 버전을 올림. 코드 변경 없음, 버전 번호 정리만.

import asyncio
import json
import logging
import time
from datetime import datetime, time as dt_time, timedelta
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")

import aiohttp
import websockets

from .const import (
    KIS_REST_BASE_DEFAULT,
    KIS_WS_URL,
    DEFAULT_THROTTLE_SEC,
    DEFAULT_INDEX_POLL,
    DEFAULT_INVESTOR_POLL,
    DEFAULT_MA_POLL,
    CONF_THROTTLE_SEC,
    CONF_INDEX_POLL,
    CONF_INVESTOR_POLL,
    CONF_MA_POLL,
    MARKET_OPEN_H, MARKET_OPEN_M,
    MARKET_CLOSE_H, MARKET_CLOSE_M,
    TR_STOCK_CONTRACT,
    TR_STOCK_PRICE,
    TR_INDEX_PRICE,
    TR_STOCK_INVESTOR,
    TR_INDEX_INVESTOR,
    TR_PERIOD_PRICE,
    MA_MARKET_DIV,
    PYKRX_INDEX_OHLCV_CODE,
    INDEX_MARKET_MAP,
    NAVER_SOSOK_MAP,
    NAVER_INVESTOR_URL,
    NAVER_INDEX_DAY_URL,
    SIGN_MAP,
    WS_FIELD_NAMES,
    # v1.5.0: 해외 시세
    CONF_OVERSEAS_POLL,
    DEFAULT_OVERSEAS_POLL,
    OVERSEAS_IDLE_POLL,
    TR_OVERSEAS_PRICE,
    TR_OVERSEAS_CHART,
    OVERSEAS_EXCHANGES,
)

log = logging.getLogger(__name__)


# ── v1.5.0: 해외 시세 순수 함수 (HA 없이 단위 테스트 가능하도록 클래스 밖에 둠) ──
def _to_float(v, default: float = 0.0) -> float:
    """KIS 응답은 숫자도 전부 문자열("123.45", "", "+1.2")이라 안전하게 float 변환"""
    try:
        s = str(v).strip().replace(",", "")
        return float(s) if s else default
    except (TypeError, ValueError):
        return default


def _sign_from_change(change: float) -> str:
    """등락값 부호 → 국내 센서와 같은 표기(SIGN_MAP의 ↑/→/↓)로 맞춤"""
    if change > 0:
        return SIGN_MAP["2"]
    if change < 0:
        return SIGN_MAP["5"]
    return SIGN_MAP["3"]


def is_overseas_market_open(excd: str, now: datetime | None = None) -> bool:
    """v1.5.0 - 해외주식 거래소 정규장 여부(전후 10분 여유 포함).
    거래소 현지 시간대로 계산하므로 미국 서머타임이 자동 반영됨. 현지 공휴일은 고려하지 않음
    (공휴일엔 열려있다고 판단해도 30초마다 같은 종가를 받을 뿐 값이 틀어지진 않음)."""
    info = OVERSEAS_EXCHANGES.get(excd)
    if not info:
        return False
    _, _, tz_name, (oh, om), (ch, cm) = info
    local = (now or datetime.now(KST)).astimezone(ZoneInfo(tz_name))
    if local.weekday() >= 5:
        return False
    open_t = (datetime.combine(local.date(), dt_time(oh, om), local.tzinfo) - timedelta(minutes=10)).time()
    close_t = (datetime.combine(local.date(), dt_time(ch, cm), local.tzinfo) + timedelta(minutes=10)).time()
    return open_t <= local.time() <= close_t


def parse_overseas_price(out: dict, excd: str, symbol: str) -> dict | None:
    """v1.5.0 - HHDFS00000300(해외주식 현재체결가) output → 센서 데이터 dict.
    price가 0 이하이면 None(점검/장전 빈 응답으로 보고 마지막 정상값 유지)."""
    if not out:
        return None
    price = _to_float(out.get("last"))
    if price <= 0:
        return None
    prev_close = _to_float(out.get("base"))
    if prev_close > 0:
        change = price - prev_close
        change_rate = change / prev_close * 100
    else:
        # 전일종가가 없을 때만 KIS 값 사용 (diff는 부호 없이 올 수 있어 rate 부호를 따라감)
        change_rate = _to_float(out.get("rate"))
        change = abs(_to_float(out.get("diff"))) * (1 if change_rate >= 0 else -1)
    decimals = int(_to_float(out.get("zdiv"), 2))
    currency = OVERSEAS_EXCHANGES.get(excd, ("", "USD"))[1]
    return {
        "symbol":      symbol,
        "exchange":    excd,
        "currency":    currency,
        "time":        datetime.now(KST).strftime("%H%M%S"),
        "price":       round(price, decimals),
        "prev_close":  round(prev_close, decimals),
        "change":      round(change, decimals),
        "change_rate": round(change_rate, 2),
        "sign":        _sign_from_change(change),
        "acc_volume":  int(_to_float(out.get("tvol"))),
        "acc_amount":  _to_float(out.get("tamt")),
        "orderable":   out.get("ordy", ""),
        "is_overseas": True,
    }


def parse_overseas_chart(out: dict, div: str, code: str) -> dict | None:
    """v1.5.0 - FHKST03030100(해외 종목/지수/환율 기간별시세) output1 → 센서 데이터 dict.
    지수·환율·금은 소수점 자리가 응답에 없어서 4자리로 반올림(환율 1,400.50 / 지수 18,000.12 모두 커버)."""
    if not out:
        return None
    price = _to_float(out.get("ovrs_nmix_prpr"))
    if price <= 0:
        return None
    prev_close = _to_float(out.get("ovrs_nmix_prdy_clpr"))
    if prev_close > 0:
        change = price - prev_close
        change_rate = change / prev_close * 100
    else:
        change_rate = _to_float(out.get("prdy_ctrt"))
        change = abs(_to_float(out.get("ovrs_nmix_prdy_vrss"))) * (1 if change_rate >= 0 else -1)
    return {
        "symbol":      code,
        "market_div":  div,
        "name":        str(out.get("hts_kor_isnm", "")).strip(),
        "time":        datetime.now(KST).strftime("%H%M%S"),
        "price":       round(price, 4),
        "prev_close":  round(prev_close, 4),
        "change":      round(change, 4),
        "change_rate": round(change_rate, 2),
        "sign":        _sign_from_change(change),
        "open":        _to_float(out.get("ovrs_prod_oprc")),
        "high":        _to_float(out.get("ovrs_prod_hgpr")),
        "low":         _to_float(out.get("ovrs_prod_lwpr")),
        "acc_volume":  int(_to_float(out.get("acml_vol"))),
        "is_overseas": True,
        "is_index":    div == "N",
    }


def is_market_hours() -> bool:
    """현재 장중 여부 (평일 09:00~15:35) - KST 기준"""
    now = datetime.now(KST)
    if now.weekday() >= 5:
        return False
    t = now.time()
    open_t  = dt_time(MARKET_OPEN_H,  MARKET_OPEN_M)
    close_t = dt_time(MARKET_CLOSE_H, MARKET_CLOSE_M)
    return open_t <= t <= close_t


def parse_ws_message(raw: str) -> dict | None:
    """H0STCNT0 WebSocket 체결 메시지 파싱"""
    fields = raw.split("^")
    if len(fields) < 23:
        return None
    d = {name: fields[i] for i, name in enumerate(WS_FIELD_NAMES)}
    sign_str = SIGN_MAP.get(d["sign"], d["sign"])
    try:
        return {
            "symbol":      d["symbol"],
            "time":        d["time"],
            "price":       int(d["price"]),
            "change":      int(d["change"]),
            "change_rate": float(d["change_rate"]),
            "sign":        sign_str,
            "open":        int(d["open"]),
            "high":        int(d["high"]),
            "low":         int(d["low"]),
            "ask1":        int(d["ask1"]),
            "bid1":        int(d["bid1"]),
            "volume":      int(d["volume"]),
            "acc_volume":  int(d["acc_volume"]),
            "acc_amount":  int(d["acc_amount"]),
            "strength":    float(d["strength"]),
            "buy_ratio":   float(d["buy_ratio"]),
        }
    except (ValueError, KeyError):
        return None


def _sync_fetch_market_investor(market: str, retries: int = 3) -> dict | None:
    """v1.4.0 신규 - pykrx로 시장 전체(KOSPI/KOSDAQ) 기관/외국인/개인 순매수 조회
    v1.3.1.1: 원인 파악이 안 되는 "조용한 실패"를 없애기 위해 로그를 촘촘히 추가
      (이전 버전은 df가 비어있을 때 아무 로그도 안 남기고 그냥 None을 반환해서,
       왜 지수 수급이 안 뜨는지 사용자 쪽 로그로는 전혀 알 수 없었음)
    v1.3.1.3: 재시도(retry) 로직 추가
      [개요] 사용자 로그로 확인해보니 KIS 서버(openapi.koreainvestment.com)는 정상 응답
      (404였지만 어쨌든 응답은 옴)하는데, KRX 쪽(data.krx.co.kr)만 유독 빈 응답
      (JSONDecodeError)이 오는 걸 확인함. 즉 네트워크 자체가 막힌 게 아니라 KRX가
      가끔/일시적으로 요청을 거부하는(봇 감지, 세션 처리 실패 등) 상황으로 추정됨.
      pykrx는 undocumented 내부 API를 흉내내는 방식이라 원래 이런 일시적 실패가
      흔하다고 알려져 있어서, 짧은 대기 후 최대 3회까지 재시도하도록 함.
      ⚠ 그래도 계속 실패한다면 일시적 문제가 아니라 사용자 네트워크(방화벽/DNS/ISP
      차단 등)가 data.krx.co.kr 자체를 못 가는 상황일 수 있음 - 이 경우 코드로는
      해결이 안 되고 네트워크 쪽을 확인해봐야 함.

    - 동기(sync) 함수라서 반드시 hass.async_add_executor_job으로 별도 스레드에서 호출할 것
      (asyncio 이벤트 루프 안에서 직접 부르면 다른 sensor 업데이트가 멈춤)
    - pykrx는 내부적으로 KRX 정보데이터시스템에 OTP 발급→다운로드 방식으로 접근함
      (KIS 앱키/시크릿과 무관, 별도 인증 없는 공개 데이터)
    - 최근 10일치를 조회해서 가장 최근(마지막) 행을 사용 (당일 데이터가 아직 없으면
      직전 영업일 값이 자동으로 잡힘)
    """
    try:
        from pykrx import stock as pykrx_stock  # 지연 import: 설치 전에도 통합 자체는 죽지 않게
    except ImportError as e:
        log.error(f"[수급] pykrx import 실패 (설치가 안 됐거나 버전 문제): {e}")
        return None

    today = datetime.now(KST)
    fromdate = (today - timedelta(days=10)).strftime("%Y%m%d")
    todate   = today.strftime("%Y%m%d")

    for attempt in range(1, retries + 1):
        log.debug(f"[수급] pykrx 조회 시도 {attempt}/{retries}: market={market}")
        try:
            df = pykrx_stock.get_market_trading_volume_by_date(fromdate, todate, market)
            if df is None or df.empty:
                log.warning(f"[수급] pykrx 응답이 비어있음 (시도 {attempt}/{retries}): market={market}, 기간={fromdate}~{todate}")
            else:
                last = df.iloc[-1]
                last_date = df.index[-1]
                date_str = last_date.strftime("%Y-%m-%d") if hasattr(last_date, "strftime") else str(last_date)
                return {
                    "investor_institution_buy": int(last.get("기관합계", 0)),
                    "investor_foreign_buy": int(last.get("외국인합계", 0)),
                    "investor_individual_buy":  int(last.get("개인", 0)),
                    "investor_date":   date_str,
                }
        except Exception as e:
            log.warning(f"[수급] pykrx 조회 오류 (시도 {attempt}/{retries}) market={market}: {e}")

        if attempt < retries:
            time.sleep(2)  # 동기 함수 안이라 asyncio.sleep이 아니라 time.sleep 사용 (executor 스레드 안이라 안전)

    log.error(f"[수급] pykrx {retries}회 재시도 모두 실패: market={market} — 네트워크(방화벽/DNS)에서 data.krx.co.kr 접근이 막혀있는지 확인 필요")
    return None


def _sync_parse_naver_investor_html(html: str) -> dict | None:
    """v1.3.1.4 신규 - 네이버 금융 "투자자별 매매동향" 페이지 HTML을 파싱해서
    시장 전체(코스피/코스닥) 기관계/외국인/개인 순매수 수량을 뽑아냄.

    [왜 이렇게 짰나]
    pykrx 제작자(sharebook-kr)가 공개한 참고 구현은 pd.read_html(...,
    skiprows=[0,1,2,8,9,10,16,17])처럼 "몇 번째 줄을 건너뛸지"를 고정된 숫자로
    지정하는 방식인데, 이건 네이버가 페이지 마크업을 조금만 바꿔도 깨지는
    취약한 방식이라 판단함. 그래서 skiprows를 쓰는 대신, pd.read_html()로 페이지의
    모든 테이블을 가져온 뒤 "개인"/"외국인"/"기관계" 컬럼명이 실제로 존재하는
    테이블을 찾아서 그 컬럼명으로 값을 뽑는 방식으로 바꿈 (컬럼 순서가 바뀌어도
    안전, 다만 컬럼명 텍스트 자체가 바뀌면 여전히 실패할 수 있음 - 이 경우
    아래에서 실패 사유를 로그로 남기고 None을 반환해서 pykrx로 자동 폴백됨).

    ⚠ 실제 네이버 페이지에 직접 접근해서 검증하지 못했음 (Claude의 web_fetch 도구가
    finance.naver.com을 차단 목록으로 막고 있어서). 합성(가짜) HTML로 파싱 로직
    자체의 동작만 확인한 상태 - 실제 페이지 구조가 다르면 아래 로그를 보고 컬럼명/
    구조를 다시 맞춰야 할 수 있음.

    - 동기(sync) 함수: pandas.read_html은 CPU 바운드라 hass.async_add_executor_job으로
      별도 스레드에서 호출해야 함 (이벤트 루프 안에서 직접 부르면 안 됨)
    """
    try:
        import pandas as pd
    except ImportError as e:
        log.error(f"[수급] pandas import 실패 (설치가 안 됐거나 버전 문제): {e}")
        return None

    import io

    try:
        tables = pd.read_html(io.StringIO(html), thousands=",")
    except Exception as e:
        log.warning(f"[수급] 네이버 페이지 테이블 파싱 실패 (read_html): {e}")
        return None

    if not tables:
        log.warning("[수급] 네이버 페이지에서 테이블을 하나도 못 찾음 (구조가 예상과 다를 수 있음)")
        return None

    target = None
    for t in tables:
        # colspan 헤더가 있으면 MultiIndex 컬럼이 되므로 마지막 레벨만 사용
        if isinstance(t.columns, pd.MultiIndex):
            t.columns = t.columns.get_level_values(-1)
        cols = [str(c).strip() for c in t.columns]
        if "개인" in cols and "외국인" in cols and "기관계" in cols:
            target = t
            target.columns = cols
            break

    if target is None:
        log.warning(
            "[수급] 네이버 페이지에서 개인/외국인/기관계 컬럼을 가진 테이블을 못 찾음 "
            "(페이지 구조가 바뀌었을 수 있음 - pykrx로 자동 폴백)"
        )
        return None

    # 첫 번째 컬럼을 날짜 컬럼으로 간주 (네이버 표는 보통 첫 칸이 날짜)
    date_col = target.columns[0]

    def _parse_date(s):
        return pd.to_datetime(str(s).strip(), format="%y.%m.%d", errors="coerce")

    target["_date"] = target[date_col].apply(_parse_date)
    valid = target.dropna(subset=["_date"])
    if valid.empty:
        log.warning(f"[수급] 네이버 테이블에서 유효한 날짜 행을 못 찾음 (date_col={date_col})")
        return None

    latest = valid.loc[valid["_date"].idxmax()]
    try:
        return {
            "investor_institution_buy": int(latest["기관계"]),
            "investor_foreign_buy": int(latest["외국인"]),
            "investor_individual_buy": int(latest["개인"]),
            "investor_date": latest["_date"].strftime("%Y%m%d"),
        }
    except (ValueError, TypeError) as e:
        log.warning(f"[수급] 네이버 테이블 값 변환 실패 (숫자가 아닌 값 포함 가능): {e}")
        return None


def _sync_fetch_index_ohlcv_closes(pykrx_code: str, fromdate: str, todate: str, retries: int = 3) -> list[float] | None:
    """v1.5.1 신규 - pykrx.get_index_ohlcv()로 지수(코스피/코스닥) 일별 종가 히스토리
    조회. MA 계산용 KIS REST 폴백(지수는 U 코드가 미검증이라 실패할 가능성이 있음).

    - 동기(sync) 함수라서 반드시 hass.async_add_executor_job으로 별도 스레드에서 호출할 것
      (기존 _sync_fetch_market_investor와 동일한 이유/패턴)
    - pykrx_code는 KIS 자체 지수코드(0001/1001)가 아니라 PYKRX_INDEX_OHLCV_CODE로
      변환된 값이어야 함(호출부에서 변환해서 넘겨줌)
    """
    try:
        from pykrx import stock as pykrx_stock
    except ImportError as e:
        log.error(f"[MA] pykrx import 실패 (설치가 안 됐거나 버전 문제): {e}")
        return None

    for attempt in range(1, retries + 1):
        log.debug(f"[MA] pykrx 지수 OHLCV 조회 시도 {attempt}/{retries}: code={pykrx_code}, {fromdate}~{todate}")
        try:
            df = pykrx_stock.get_index_ohlcv(fromdate, todate, pykrx_code)
            if df is None or df.empty:
                log.warning(f"[MA] pykrx 지수 OHLCV 응답이 비어있음 (시도 {attempt}/{retries}): code={pykrx_code}")
            else:
                col = "종가" if "종가" in df.columns else None
                if col is None:
                    log.error(f"[MA] pykrx 지수 OHLCV 응답에 '종가' 컬럼이 없음: 실제 컬럼={list(df.columns)}")
                    return None
                closes = [float(v) for v in df[col].tolist() if v]
                return closes if closes else None
        except Exception as e:
            log.warning(f"[MA] pykrx 지수 OHLCV 조회 오류 (시도 {attempt}/{retries}) code={pykrx_code}: {e}")

        if attempt < retries:
            time.sleep(2)

    log.error(f"[MA] pykrx 지수 OHLCV {retries}회 재시도 모두 실패: code={pykrx_code}")
    return None


def _sync_parse_naver_index_day_html(html: str) -> dict | None:
    """v1.5.3 신규 - 네이버 금융 "코스피/코스닥 일별시세" 페이지 HTML을 파싱해서
    {날짜문자열(YYYYMMDD): 종가} 딕셔너리로 반환(한 페이지 = 약 10일치).
    MA 계산용 3차 폴백(KIS REST → pykrx 둘 다 실패했을 때의 최후 경로).

    [설계] 기존 수급 파싱(_sync_parse_naver_investor_html)과 동일하게, 고정된
    컬럼 위치/skiprows에 의존하지 않고 "날짜"/"체결가"(또는 "종가") 컬럼명이
    실제로 존재하는 테이블을 찾아서 그 컬럼명으로 값을 뽑는 방식 - 페이지
    마크업이 조금 바뀌어도 안전.

    ⚠ 수급 파싱과 마찬가지로 실제 네이버 페이지에 직접 접근해서 검증하지
    못했음(web_fetch 도구가 finance.naver.com을 차단 목록으로 막고 있음).
    합성 HTML로 파싱 로직 자체의 동작만 확인한 상태 - 실제 페이지 구조가
    다르면 아래 경고 로그를 보고 컬럼명을 다시 맞춰야 할 수 있음.

    - 동기(sync) 함수: pandas.read_html은 CPU 바운드라 hass.async_add_executor_job으로
      별도 스레드에서 호출해야 함
    """
    try:
        import pandas as pd
    except ImportError as e:
        log.error(f"[MA] pandas import 실패 (설치가 안 됐거나 버전 문제): {e}")
        return None

    import io

    try:
        tables = pd.read_html(io.StringIO(html), thousands=",")
    except Exception as e:
        log.warning(f"[MA] 네이버 지수 일별시세 테이블 파싱 실패 (read_html): {e}")
        return None

    if not tables:
        log.warning("[MA] 네이버 지수 일별시세 페이지에서 테이블을 하나도 못 찾음 (구조가 예상과 다를 수 있음)")
        return None

    target = None
    close_col = None
    date_col = None
    for t in tables:
        if isinstance(t.columns, pd.MultiIndex):
            t.columns = t.columns.get_level_values(-1)
        cols = [str(c).strip() for c in t.columns]
        cand_close = "체결가" if "체결가" in cols else ("종가" if "종가" in cols else None)
        cand_date = "날짜" if "날짜" in cols else None
        if cand_close and cand_date:
            target = t
            target.columns = cols
            close_col, date_col = cand_close, cand_date
            break

    if target is None:
        log.warning("[MA] 네이버 지수 일별시세 - '날짜'/'체결가(종가)' 컬럼을 가진 테이블을 못 찾음")
        return None

    result: dict[str, float] = {}
    for _, row in target.iterrows():
        raw_date = str(row.get(date_col, "")).strip()
        raw_close = row.get(close_col, None)
        if not raw_date or raw_date == "nan" or pd.isna(raw_close):
            continue
        norm_date = raw_date.replace(".", "").replace("-", "").strip()  # "2026.08.07" -> "20260807"
        if len(norm_date) != 8 or not norm_date.isdigit():
            continue
        try:
            result[norm_date] = float(raw_close)
        except (ValueError, TypeError):
            continue

    return result if result else None


class KisRealtimeCoordinator:
    """KIS 실시간 시세 데이터 관리 및 HA sensor 콜백"""

    def __init__(self, hass, config: dict):
        self.hass        = hass
        self._app_key    = config["app_key"]
        self._app_secret = config["app_secret"]
        self._url_base   = config.get("url_base", KIS_REST_BASE_DEFAULT)
        self._stocks     = {s["code"]: s["entity"] for s in config.get("stocks", [])}
        self._indexes    = {i["code"]: i["entity"] for i in config.get("indexes", [])}
        # v1.5.0: MA(이동평균) 설정 - entity_name → {code, market_type, period}
        self._mas = {
            m["entity"]: {"code": m["code"], "market_type": m["market_type"], "period": m["period"]}
            for m in config.get("moving_averages", [])
        }
        # v1.5.0: 해외 항목 - entity_name → {kind("stock"/"chart"), market(거래소코드 또는 시장구분), code}
        self._overseas = {
            o["entity"]: {"kind": o["kind"], "market": o["market"], "code": o["code"]}
            for o in config.get("overseas", [])
        }
        self._overseas_poll = config.get(CONF_OVERSEAS_POLL, DEFAULT_OVERSEAS_POLL)

        # 업데이트 간격 (UI에서 설정 가능)
        self._throttle_sec = config.get(CONF_THROTTLE_SEC, DEFAULT_THROTTLE_SEC)
        self._index_poll   = config.get(CONF_INDEX_POLL,   DEFAULT_INDEX_POLL)
        self._investor_poll = config.get(CONF_INVESTOR_POLL, DEFAULT_INVESTOR_POLL)  # v1.3.0
        self._ma_poll       = config.get(CONF_MA_POLL, DEFAULT_MA_POLL)  # v1.5.0

        # KIS access token 자체 발급 및 캐시
        # App Key/Secret으로 직접 발급 → kis_token_cache.json 불필요
        self._access_token: str       = ""
        self._token_expires: datetime = datetime.min
        # [v1.4.1] 토큰 발급은 한 번에 하나만(4개 작업 동시 요청 방지) + 실패 후 쉬는 시각(monotonic 초)
        self._token_lock = asyncio.Lock()
        self._token_fail_until: float = 0.0

        # sensor 콜백: entity_name → callable(data)
        self._callbacks: dict[str, list] = {}

        # 마지막 수신 데이터 캐시
        self.data: dict[str, dict] = {}

        self._task         = None
        self._index_task   = None  # v1.0.0: 지수 polling 전용 태스크
        self._investor_task = None  # v1.3.0: 수급(기관 순매수) polling 전용 태스크
        self._ma_task       = None  # v1.5.0: 이동평균(MA) 계산 전용 태스크
        self._overseas_task = None  # v1.5.0(2026-12): 해외 시세 polling 전용 태스크
        self._session: aiohttp.ClientSession | None = None

    # ── 콜백 등록/해제 ──────────────────────────
    def register_callback(self, entity_name: str, callback):
        self._callbacks.setdefault(entity_name, []).append(callback)
        # 이미 캐시된 데이터가 있으면 즉시 콜백 호출
        if entity_name in self.data:
            callback(self.data[entity_name])

    def unregister_callback(self, entity_name: str, callback):
        if entity_name in self._callbacks:
            try:
                self._callbacks[entity_name].remove(callback)
            except ValueError:
                pass

    # v1.3.1.5: _notify가 항상 dict를 "통째로" 덮어쓰던 걸 "기존 캐시 + 새 데이터 병합"으로 변경
    #   [개요] 지수 수급이 실제로는 정상 조회(네이버 스크랩 성공)되는데도 sensor에는 항상 0으로만
    #   보이는 원인을 로그로 추적한 결과, 수급 polling(_run_investor_poll, 5분 주기)이 값을 넣어놔도
    #   그 직후 돌아오는 지수 가격 polling(_run_index_poll, 10~30초 주기)이 가격 필드만 담긴 dict로
    #   self._notify를 호출하면서 수급 필드가 통째로 사라지는 구조적 버그를 발견함.
    #   (수급 polling 루프 쪽은 이미 자기 호출부에서 {**기존값, **새값} 병합을 해서 _notify를 부르고
    #   있었지만, 가격 polling/WebSocket 체결 수신부/_fetch_all_closing 등 다른 호출부들은 병합 없이
    #   그냥 새 dict를 통째로 넘기고 있었음 — 호출하는 쪽마다 "병합해야 한다"는 걸 기억해야 하는
    #   구조라 실수하기 쉬웠음)
    #   그래서 _notify 자체를 "항상 병합"하도록 바꿔서, 앞으로 어떤 곳에서 _notify를 부르든
    #   실수로 다른 필드를 지우는 일이 구조적으로 없도록 함. (이미 병합해서 넘기던 호출부는
    #   중복 병합이라 결과가 똑같아서 안전함)
    #   ⚠ 종목(주식) 쪽도 장중 WebSocket 체결 수신부가 같은 버그를 갖고 있었는데, 장중에만
    #   발생해서(장외엔 WebSocket이 안 돎) 지금까지 장외 시간에 확인할 땐 우연히 안 드러났던 것으로
    #   추정됨 — 이번 수정으로 같이 해결됨.
    def _notify(self, entity_name: str, data: dict):
        merged = {**self.data.get(entity_name, {}), **data}
        self.data[entity_name] = merged
        for cb in self._callbacks.get(entity_name, []):
            cb(merged)

    # ── 시작/종료 ────────────────────────────────
    async def async_start(self):
        self._session    = aiohttp.ClientSession()
        self._task       = asyncio.create_task(self._run())
        # v1.0.0: 지수 polling 전용 태스크 (장중/장외 무관하게 독립 실행)
        self._index_task = asyncio.create_task(self._run_index_poll())
        # v1.3.0: 수급(기관 순매수) polling 전용 태스크
        self._investor_task = asyncio.create_task(self._run_investor_poll())
        # v1.5.0: 이동평균(MA) 계산 전용 태스크
        self._ma_task = asyncio.create_task(self._run_ma_poll())
        # v1.5.0(2026-12): 해외 시세 polling 전용 태스크 (해외 항목이 없으면 루프 안에서 그냥 쉼)
        self._overseas_task = asyncio.create_task(self._run_overseas_poll())

    async def async_stop(self):
        if self._overseas_task:  # v1.5.0(2026-12)
            self._overseas_task.cancel()
        if self._task:
            self._task.cancel()
        if self._index_task:
            self._index_task.cancel()
        if self._investor_task:  # v1.3.0
            self._investor_task.cancel()
        if self._ma_task:  # v1.5.0
            self._ma_task.cancel()
        if self._session:
            await self._session.close()

    # ── 종목/지수 동적 업데이트 ──────────────────
    def update_config(self, stocks: dict, indexes: dict):
        self._stocks  = stocks
        self._indexes = indexes

    # ── WebSocket 접속키 발급 ────────────────────
    async def _get_approval_key(self) -> str:
        url = f"{self._url_base}/oauth2/Approval"
        payload = {
            "grant_type": "client_credentials",
            "appkey":     self._app_key,
            "secretkey":  self._app_secret,
        }
        async with self._session.post(url, json=payload) as resp:
            data = await resp.json()
            key = data.get("approval_key", "")
            if not key:
                raise RuntimeError(f"접속키 발급 실패: {data}")
            return key

    # ── KIS Access Token 발급 ───────────────────
    async def _get_access_token(self) -> str:
        """[v1.4.1] 토큰 요청 입구 - 유효한 토큰이 있으면 바로, 없으면 잠금 안에서 1번만 발급.
        발급 실패 후 5분 동안은 새로 요청하지 않고 기존(빈) 토큰을 돌려줌."""
        def _valid() -> bool:
            return bool(self._access_token) and datetime.now(KST) < self._token_expires - timedelta(minutes=10)

        if _valid():
            return self._access_token
        if time.monotonic() < self._token_fail_until:
            return self._access_token
        async with self._token_lock:
            # 잠금을 기다리는 동안 다른 작업이 받아뒀으면 그대로 사용
            if _valid():
                return self._access_token
            if time.monotonic() < self._token_fail_until:
                return self._access_token
            before = self._access_token
            tok = await self._issue_access_token()
            if not tok or (tok == before and not _valid()):
                self._token_fail_until = time.monotonic() + 300
                log.warning("[v1.4.1] 토큰 발급 실패 - 5분 뒤 다시 시도(그 사이 조회는 건너뜀)")
            return tok

    async def _issue_access_token(self) -> str:
        """[v1.4.1] 예전 _get_access_token 본문 그대로(이름만 바꿈) - 실제 발급·재시도.
        KIS OAuth2 access token 발급 (24시간 유효, 자동 갱신)
        - 1분에 1회 발급 제한 → 기존 token 유지 후 60초 후 재시도
        - App Key/Secret으로 직접 발급 → 외부 파일 불필요
        """
        now = datetime.now(KST)  # KST 기준
        # 만료 10분 전에 갱신
        if self._access_token and now < self._token_expires - timedelta(minutes=10):
            return self._access_token

        url = f"{self._url_base}/oauth2/tokenP"
        payload = {
            "grant_type": "client_credentials",
            "appkey":     self._app_key,
            "appsecret":  self._app_secret,
        }
        # 최대 3회 재시도 (1분 간격)
        for attempt in range(3):
            try:
                async with self._session.post(url, json=payload, ssl=False) as resp:
                    data = await resp.json()
                    token = data.get("access_token", "")
                    if not token:
                        err_code = data.get("error_code", "")
                        if err_code == "EGW00133":
                            # 1분에 1회 제한 → 기존 token 있으면 유지
                            if self._access_token:
                                log.warning("token 발급 제한 (1분 1회) → 기존 token 유지")
                                return self._access_token
                            log.warning(f"token 발급 제한 → 60초 후 재시도 ({attempt+1}/3)")
                            await asyncio.sleep(62)
                            continue
                        log.error(f"access token 발급 실패: {data}")
                        return self._access_token
                    expires_in = int(data.get("expires_in", 86400))
                    self._access_token  = token
                    self._token_expires = now + timedelta(seconds=expires_in)
                    log.info(f"KIS access token 발급 완료 (만료: {self._token_expires.strftime('%H:%M')})")
                    return token
            except Exception as e:
                log.error(f"access token 발급 오류: {e}")
                return self._access_token
        return self._access_token

    # ── REST: 종목 현재가/종가 조회 ──────────────
    async def _fetch_stock_price(self, symbol: str) -> dict | None:
        """FHKST01010100 - 현재가(장외=종가) + 부가정보"""
        access_token = await self._get_access_token()
        if not access_token:
            return None

        url = f"{self._url_base}/uapi/domestic-stock/v1/quotations/inquire-price"
        headers = {
            "authorization": f"Bearer {access_token}",
            "appkey":        self._app_key,
            "appsecret":     self._app_secret,
            "tr_id":         TR_STOCK_PRICE,
            "custtype":      "P",
        }
        params = {"fid_cond_mrkt_div_code": "J", "fid_input_iscd": symbol}
        try:
            async with self._session.get(url, headers=headers, params=params, ssl=False) as resp:
                out = (await resp.json()).get("output", {})
                if not out:
                    return None
                sign_str = SIGN_MAP.get(out.get("prdy_vrss_sign", "3"), "→")
                return {
                    "symbol":        symbol,
                    "time":          "153000",
                    "price":         int(out.get("stck_prpr", 0)),
                    "change":        int(out.get("prdy_vrss", 0)),
                    "change_rate":   float(out.get("prdy_ctrt", 0)),
                    "sign":          sign_str,
                    "open":          int(out.get("stck_oprc", 0)),
                    "high":          int(out.get("stck_hgpr", 0)),
                    "low":           int(out.get("stck_lwpr", 0)),
                    "ask1":          0,
                    "bid1":          0,
                    "volume":        0,
                    "acc_volume":    int(out.get("acml_vol", 0)),
                    "acc_amount":    int(out.get("acml_tr_pbmn", 0)),
                    "strength":      0.0,
                    "buy_ratio":     0.0,
                    "week52_high":   int(out.get("stck_mxpr", 0)),
                    "week52_low":    int(out.get("stck_llam", 0)),
                    "per":           out.get("per", "0"),
                    "pbr":           out.get("pbr", "0"),
                    "eps":           out.get("eps", "0"),
                    "bps":           out.get("bps", "0"),
                    "foreign_rate":  out.get("hts_frgn_ehrt", "0"),
                    "foreign_buy":   out.get("frgn_ntby_qty", "0"),
                    "listed_shares": out.get("lstn_stcn", "0"),
                    "market_cap":    int(out.get("hts_avls", 0)) if out.get("hts_avls") else 0,
                    "vol_rate":      out.get("prdy_vrss_vol_rate", "0"),
                    "vwap":          out.get("wghn_avrg_stck_prc", "0"),
                }
        except Exception as e:
            log.error(f"종목 가격 조회 실패 [{symbol}]: {e}")
            return None

    # ── REST: 종목별 기관/외국인/개인 순매수(수급) 조회 ──── v1.3.0 신규
    async def _fetch_stock_investor(self, symbol: str) -> dict | None:
        """FHKST01010900 - 주식현재가 투자자 (기관계/외국인/개인 순매수 수량)

        - KIS 서버가 집계한 당일 누적 순매수 수량 스냅샷 (체결처럼 틱 단위 아님)
        - output이 배열(list)로 오는 경우와 단일 객체(dict)로 오는 경우 둘 다 대응
          → 문서상으로는 최신순 배열일 가능성이 높다고 알려져 있으나, 계정 없이는
            100% 확정할 수 없어서 방어적으로 두 형태 모두 처리하도록 작성함
        """
        access_token = await self._get_access_token()
        if not access_token:
            return None

        url = f"{self._url_base}/uapi/domestic-stock/v1/quotations/inquire-investor"
        headers = {
            "authorization": f"Bearer {access_token}",
            "appkey":        self._app_key,
            "appsecret":     self._app_secret,
            "tr_id":         TR_STOCK_INVESTOR,
            "custtype":      "P",
        }
        params = {"fid_cond_mrkt_div_code": "J", "fid_input_iscd": symbol}
        try:
            async with self._session.get(url, headers=headers, params=params, ssl=False) as resp:
                body = await resp.json()
                raw_out = body.get("output", body.get("output1", {}))

                # 응답이 배열이면 가장 최근(0번째) 값을 사용, 객체면 그대로 사용
                if isinstance(raw_out, list):
                    if not raw_out:
                        return None
                    out = raw_out[0]
                else:
                    out = raw_out
                if not out:
                    return None

                return {
                    # 기관계 순매수 수량 (요청하신 "기관 순매수" 핵심 필드)
                    "investor_institution_buy": int(out.get("orgn_ntby_qty", 0) or 0),
                    # 외국인/개인 순매수도 같은 응답에 포함되어 있어 함께 저장 (참고용)
                    "investor_foreign_buy": int(out.get("frgn_ntby_qty", 0) or 0),
                    "investor_individual_buy":  int(out.get("prsn_ntby_qty", 0) or 0),
                    "investor_date":   out.get("stck_bsop_date", ""),
                }
        except Exception as e:
            log.error(f"수급(투자자매매동향) 조회 실패 [{symbol}]: {e}")
            return None

    # ── REST: 지수(업종) 투자자매매동향 조회 ──── v1.3.1.1 신규
    async def _fetch_index_investor_kis(self, code: str) -> dict | None:
        """FHPDK01010200 - 업종별 투자자매매동향 (지수 기준 기관/외국인/개인 순매수)

        ⚠ TR_ID·파라미터는 사용자가 KIS 가이드에서 찾아준 값이고, 응답 필드명은
        종목용 TR(FHKST01010900)과 같은 네이밍 패턴일 거라 "추정"해서 파싱함.
        원본 응답을 log.debug로 통째로 남기니, 값이 이상하면 그 로그를 보고
        필드명을 다시 맞추면 됨.
        """
        access_token = await self._get_access_token()
        if not access_token:
            return None

        url = f"{self._url_base}/uapi/domestic-stock/v1/quotations/inquire-investor-trend"
        headers = {
            "authorization": f"Bearer {access_token}",
            "appkey":        self._app_key,
            "appsecret":     self._app_secret,
            "tr_id":         TR_INDEX_INVESTOR,
            "custtype":      "P",
        }
        params = {
            "FID_INPUT_ISCD":    code,  # 0001=코스피, 1001=코스닥
            "FID_DIV_CLS_CODE":  "0",   # 0: 정규장 수급 기준
        }
        try:
            async with self._session.get(url, headers=headers, params=params, ssl=False) as resp:
                body = await resp.json()
                log.debug(f"[수급] KIS 지수 투자자매매동향 원본 응답 [{code}]: {body}")

                raw_out = body.get("output", body.get("output1", {}))
                if isinstance(raw_out, list):
                    if not raw_out:
                        return None
                    out = raw_out[0]
                else:
                    out = raw_out
                if not out:
                    return None

                return {
                    "investor_institution_buy": int(out.get("orgn_ntby_qty", 0) or 0),
                    "investor_foreign_buy": int(out.get("frgn_ntby_qty", 0) or 0),
                    "investor_individual_buy":  int(out.get("prsn_ntby_qty", 0) or 0),
                    "investor_date":   out.get("stck_bsop_date", ""),
                }
        except Exception as e:
            log.error(f"[수급] KIS 지수 투자자매매동향 조회 실패 [{code}]: {e}")
            return None

    # ── pykrx: 시장 전체(코스피/코스닥) 수급 조회 (KIS 실패 시 대체용) ──── v1.4.0
    async def _fetch_index_investor_pykrx(self, code: str) -> dict | None:
        """지수 코드(0001/1001)를 KOSPI/KOSDAQ 문자열로 매핑해서 pykrx 조회

        실제 네트워크 호출은 동기 함수(_sync_fetch_market_investor)에서 일어나므로
        이벤트 루프를 막지 않도록 executor job으로 위임.
        """
        market = INDEX_MARKET_MAP.get(code)
        if not market:
            return None
        try:
            return await self.hass.async_add_executor_job(_sync_fetch_market_investor, market)
        except Exception as e:
            log.error(f"[수급] pykrx 지수 수급 조회 실패 [{code}]: {e}")
            return None

    # ── 네이버 금융: 시장 전체(코스피/코스닥) 수급 조회 ──── v1.3.1.4 신규
    #   [개요] pykrx가 KRX로부터 지속적으로 차단당해서(100% 실패, 18시간+ 확인), pykrx보다
    #   먼저 시도할 대체 경로로 추가. KIS 앱키와 무관, 별도 인증 없는 공개 페이지를
    #   그냥 GET해서 HTML 테이블을 파싱하는 방식이라 KRX 봇 차단과는 다른 경로임.
    #   실제 파싱은 CPU 바운드(pandas)라 executor job으로 위임.
    async def _fetch_index_investor_naver(self, code: str) -> dict | None:
        sosok = NAVER_SOSOK_MAP.get(code)
        if not sosok:
            return None

        bizdate = datetime.now(KST).strftime("%Y%m%d")
        url = NAVER_INVESTOR_URL.format(bizdate=bizdate, sosok=sosok)
        headers = {
            # 네이버가 non-browser User-Agent를 다르게 취급할 가능성을 대비해 일반 브라우저처럼 요청
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
        }
        try:
            async with self._session.get(url, headers=headers, ssl=False) as resp:
                if resp.status != 200:
                    log.warning(f"[수급] 네이버 지수 수급 페이지 응답 실패 [{code}]: HTTP {resp.status}")
                    return None
                html = await resp.text()
        except Exception as e:
            log.warning(f"[수급] 네이버 지수 수급 페이지 요청 실패 [{code}]: {e}")
            return None

        try:
            result = await self.hass.async_add_executor_job(_sync_parse_naver_investor_html, html)
        except Exception as e:
            log.warning(f"[수급] 네이버 지수 수급 파싱 실패 [{code}]: {e}")
            return None

        if result:
            log.debug(f"[수급] 지수 {code}: 네이버 스크랩 성공 - {result}")
        return result

    # ── 지수 수급 통합 진입점 ──── v1.3.1.4
    #   [개요] v1.3.1.1에서 KIS REST(FHPDK01010200)를 1차로 시도하도록 만들었는데,
    #   실제 서버에서 호출해보니 404(그런 endpoint 자체가 없음)로 확인됨 → TR_ID가
    #   틀린 정보였던 것으로 결론. 매번 404를 받는 호출은 의미가 없어서 우선 순위에서
    #   제외함. _fetch_index_investor_kis 함수 자체는 나중에 정확한 TR_ID를 찾으면
    #   바로 다시 켤 수 있도록 지우지 않고 남겨둠 (아래에서 주석 처리한 코드 참고).
    #   v1.3.1.4: pykrx가 계속 막혀서, pykrx보다 먼저 네이버 스크랩을 시도하도록 순서 변경.
    #   우선순위: (비활성)KIS REST → 네이버 스크랩(신규) → pykrx(최후 폴백).
    async def _fetch_index_investor(self, code: str) -> dict | None:
        # ⚠ FHPDK01010200 / inquire-investor-trend 는 실제 KIS 서버에서 404 확인됨
        #   (2026-07-18 사용자 로그로 확인). 정확한 TR_ID를 찾기 전까지는 비활성화.
        # result = await self._fetch_index_investor_kis(code)
        # if result:
        #     log.debug(f"[수급] 지수 {code}: KIS REST 성공 - {result}")
        #     return result
        # log.debug(f"[수급] 지수 {code}: KIS REST 실패/빈 응답 → 네이버로 재시도")

        result = await self._fetch_index_investor_naver(code)
        if result:
            return result
        log.debug(f"[수급] 지수 {code}: 네이버 스크랩 실패/빈 응답 → pykrx로 재시도")

        result = await self._fetch_index_investor_pykrx(code)
        if result:
            log.debug(f"[수급] 지수 {code}: pykrx 성공 - {result}")
        else:
            log.warning(f"[수급] 지수 {code}: 네이버·pykrx 둘 다 실패 (당분간 수급 속성이 안 뜰 수 있음)")
        return result

    # ── REST: 지수 조회 ──────────────────────────
    async def _fetch_index_price(self, code: str) -> dict | None:
        """FHPUP02100000 - 코스피/코스닥 지수"""
        access_token = await self._get_access_token()
        if not access_token:
            return None
        url = f"{self._url_base}/uapi/domestic-stock/v1/quotations/inquire-index-price"
        headers = {
            "authorization": f"Bearer {access_token}",
            "appkey":        self._app_key,
            "appsecret":     self._app_secret,
            "tr_id":         TR_INDEX_PRICE,
            "custtype":      "P",
        }
        params = {"fid_cond_mrkt_div_code": "U", "fid_input_iscd": code}
        try:
            async with self._session.get(url, headers=headers, params=params, ssl=False) as resp:
                out = (await resp.json()).get("output", {})
                if not out:
                    return None
                sign_str = SIGN_MAP.get(out.get("prdy_vrss_sign", "3"), "→")
                return {
                    "symbol":      code,
                    "time":        "153000",
                    "price":       float(out.get("bstp_nmix_prpr", 0)),
                    "change":      float(out.get("bstp_nmix_prdy_vrss", 0)),
                    "change_rate": float(out.get("bstp_nmix_prdy_ctrt", 0)),
                    "sign":        sign_str,
                    "open":        float(out.get("bstp_nmix_oprc", 0)),
                    "high":        float(out.get("bstp_nmix_hgpr", 0)),
                    "low":         float(out.get("bstp_nmix_lwpr", 0)),
                    "acc_volume":  int(out.get("acml_vol", 0)),
                    "acc_amount":  int(out.get("acml_tr_pbmn", 0)),
                    "is_index":    True,
                }
        except Exception as e:
            log.error(f"지수 조회 실패 [{code}]: {e}")
            return None

    # ── REST: 기간별 종가 히스토리 조회 (MA 계산용) ──── v1.5.0 신규
    async def _fetch_period_closes(self, code: str, market_type: str, need_days: int) -> list[float] | None:
        """FHKST03010100 - 국내주식기간별시세(일/주/월/년)로 일별 종가를
        need_days(영업일)만큼 모아서, 오래된 날짜 → 최신 날짜 순으로 반환.

        [설계 이유] 이 API가 한 번 호출로 몇 건까지 돌려주는지 공식 문서로
        확정하지 못했음(커뮤니티 자료 기준으로는 제한이 있는 걸로 보임 -
        기존 수급 API들과 같은 수준의 미검증 상태). 그래서 FK100/NK100 같은
        페이지네이션 토큰의 정확한 응답 필드명에 기대는 대신, 날짜 구간
        (FID_INPUT_DATE_1/2)을 뒤로 옮겨가며 여러 번 호출해서 이어붙이는
        더 단순하고 실패에 안전한 방식을 택함 - 필요한 만큼 모이면 중단.

        ⚠ 지수(코스피/코스닥)는 market_type="index" → FID_COND_MRKT_DIV_CODE="U"로
        같은 엔드포인트를 씀 - 이 부분은 공식 문서로 100% 검증 못함(아래 로그로
        원본 응답을 남기니, 값이 이상하면 로그를 보고 확인 필요).
        """
        access_token = await self._get_access_token()
        if not access_token:
            return None

        market_div = MA_MARKET_DIV.get(market_type, "J")
        url = f"{self._url_base}/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice"
        headers = {
            "authorization": f"Bearer {access_token}",
            "appkey":        self._app_key,
            "appsecret":     self._app_secret,
            "tr_id":         TR_PERIOD_PRICE,
            "custtype":      "P",
        }

        collected: dict[str, float] = {}  # 날짜문자열 -> 종가 (자동 중복 제거)
        end_date = datetime.now(KST).date()
        window_days = 90   # 호출 1번당 조회할 달력일 범위
        max_calls = 9      # MA_MAX_PERIOD(480영업일 ≈ 달력일 670일 안팎)까지
                            # 여유있게 커버(90일×9회=810일). 실측으로 max_calls=6일
                            # 때 480일선 확보가 부족한 걸 시뮬레이션으로 확인해 늘림.

        for call_idx in range(max_calls):
            start_date = end_date - timedelta(days=window_days)
            params = {
                "FID_COND_MRKT_DIV_CODE": market_div,
                "FID_INPUT_ISCD":         code,
                "FID_INPUT_DATE_1":       start_date.strftime("%Y%m%d"),
                "FID_INPUT_DATE_2":       end_date.strftime("%Y%m%d"),
                "FID_PERIOD_DIV_CODE":    "D",
                "FID_ORG_ADJ_PRC":        "1",  # 수정주가 반영
            }
            try:
                async with self._session.get(url, headers=headers, params=params, ssl=False) as resp:
                    body = await resp.json()
                    rows = body.get("output2", [])
                    log.debug(f"[MA] 기간별시세 응답 [{code}/{market_type}] "
                              f"{start_date}~{end_date}: rt_cd={body.get('rt_cd')}, 행수={len(rows)}")
                    if not rows:
                        break  # 더 받을 데이터 없음(상장 전 구간 등) - 조기 종료
                    for row in rows:
                        d     = row.get("stck_bsop_date", "")
                        close = row.get("stck_clpr", "")
                        if d and close:
                            try:
                                collected[d] = float(close)
                            except ValueError:
                                continue
            except Exception as e:
                log.error(f"[MA] 기간별시세 조회 실패 [{code}/{market_type}] (호출 {call_idx+1}): {e}")
                break

            if len(collected) >= need_days:
                break
            end_date = start_date - timedelta(days=1)  # 다음 호출은 더 과거로
            await asyncio.sleep(0.3)  # KIS 초당 호출 제한 방어

        if not collected:
            # v1.5.1: KIS REST(U 코드, 미검증)로 못 받았고 지수라면 pykrx로 폴백
            if market_type == "index":
                pykrx_code = PYKRX_INDEX_OHLCV_CODE.get(code)
                if pykrx_code:
                    log.info(f"[MA] KIS REST로 지수 히스토리를 못 받아 pykrx로 폴백 시도: {code} → pykrx코드 {pykrx_code}")
                    fromdate = (datetime.now(KST) - timedelta(days=window_days * max_calls)).strftime("%Y%m%d")
                    todate = datetime.now(KST).strftime("%Y%m%d")
                    closes = await self.hass.async_add_executor_job(
                        _sync_fetch_index_ohlcv_closes, pykrx_code, fromdate, todate
                    )
                    if closes:
                        return closes[-need_days:] if len(closes) > need_days else closes

                # v1.5.3: pykrx도 실패하면(KRX 차단 등, 수급 조회 때의 전례와 동일)
                # 네이버 금융 일별시세 페이지로 마지막 폴백
                log.info(f"[MA] pykrx로도 지수 히스토리를 못 받아 네이버 금융으로 폴백 시도: {code}")
                closes = await self._fetch_index_history_naver(code, need_days)
                if closes:
                    return closes
            return None
        sorted_dates = sorted(collected.keys())
        return [collected[d] for d in sorted_dates]

    # ── 네이버 금융: 지수 일별시세 히스토리 조회 (MA 3차 폴백) ──── v1.5.3 신규
    async def _fetch_index_history_naver(self, code: str, need_days: int) -> list[float] | None:
        """네이버 금융 "코스피/코스닥 일별시세" 페이지를 여러 장 순회하며 지수
        종가 히스토리를 모음(한 페이지 ≈ 10일치). KIS REST·pykrx 둘 다 실패했을
        때의 최후 폴백 - 수급 조회에서 이미 실전 검증된 것과 같은 소스/패턴."""
        market = INDEX_MARKET_MAP.get(code)  # "0001"→"KOSPI" / "1001"→"KOSDAQ"
        if not market:
            return None

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
        }
        collected: dict[str, float] = {}
        # [v1.5.4] 200일선 요청 시 150일에서 멈추는 문제 실측 확인 - 기존엔 "새 날짜가
        # 0개 늘어난 페이지 1번"만 나와도 바로 중단했는데, 이게 일시적으로 겹치는
        # 페이지 하나 때문에 전체가 조기 종료되는 원인으로 추정됨. 연속 3번
        # "새 데이터 없음"이 나와야 진짜로 끝난 걸로 판단하도록 완화 + 상한도 넉넉하게.
        max_pages = min(80, (need_days // 8) + 15)
        no_progress_streak = 0
        max_no_progress = 3

        for page in range(1, max_pages + 1):
            url = NAVER_INDEX_DAY_URL.format(code=market, page=page)
            try:
                async with self._session.get(url, headers=headers, ssl=False) as resp:
                    if resp.status != 200:
                        log.warning(f"[MA] 네이버 지수 일별시세 응답 실패 [{market}] page={page}: HTTP {resp.status}")
                        break
                    html = await resp.text()
            except Exception as e:
                log.warning(f"[MA] 네이버 지수 일별시세 요청 실패 [{market}] page={page}: {e}")
                break

            page_data = await self.hass.async_add_executor_job(_sync_parse_naver_index_day_html, html)
            if not page_data:
                no_progress_streak += 1
                log.debug(f"[MA] 네이버 지수 일별시세 [{market}] page={page}: 파싱 결과 없음 "
                          f"(연속 {no_progress_streak}/{max_no_progress})")
                if no_progress_streak >= max_no_progress:
                    break
                await asyncio.sleep(0.3)
                continue

            before = len(collected)
            collected.update(page_data)
            gained = len(collected) - before
            if gained == 0:
                no_progress_streak += 1
                log.debug(f"[MA] 네이버 지수 일별시세 [{market}] page={page}: 새 날짜 0개 "
                          f"(연속 {no_progress_streak}/{max_no_progress}, 누적 {len(collected)}일)")
                if no_progress_streak >= max_no_progress:
                    break
            else:
                no_progress_streak = 0  # 진전이 있었으면 연속 카운트 초기화

            if len(collected) >= need_days:
                break
            await asyncio.sleep(0.3)

        if not collected:
            log.error(f"[MA] 네이버 금융 지수 히스토리도 실패 - {code}({market}) MA 계산 불가")
            return None
        sorted_dates = sorted(collected.keys())
        closes = [collected[d] for d in sorted_dates]
        return closes[-need_days:] if len(closes) > need_days else closes

    # ── REST: 해외주식 현재체결가 ──── v1.5.0(2026-12) 신규
    async def _fetch_overseas_stock(self, excd: str, symbol: str) -> dict | None:
        """HHDFS00000300 - 해외주식 현재체결가. 필수 파라미터는 AUTH(빈 값)/EXCD/SYMB 세 개뿐
        (국내와 달리 FID_ 접두어 없음 - 공식 예제 price.py 기준)."""
        access_token = await self._get_access_token()
        if not access_token:
            return None
        url = f"{self._url_base}/uapi/overseas-price/v1/quotations/price"
        headers = {
            "authorization": f"Bearer {access_token}",
            "appkey":        self._app_key,
            "appsecret":     self._app_secret,
            "tr_id":         TR_OVERSEAS_PRICE,
            "custtype":      "P",
        }
        params = {"AUTH": "", "EXCD": excd, "SYMB": symbol}
        try:
            async with self._session.get(url, headers=headers, params=params, ssl=False) as resp:
                body = await resp.json()
                log.debug(f"[해외] 현재체결가 원본 응답 [{excd}:{symbol}]: {body}")
                if body.get("rt_cd") not in (None, "0"):
                    log.warning(f"[해외] 현재체결가 오류 [{excd}:{symbol}]: {body.get('msg_cd')} {body.get('msg1')}")
                    return None
                return parse_overseas_price(body.get("output", {}), excd, symbol)
        except Exception as e:
            log.error(f"[해외] 현재체결가 조회 실패 [{excd}:{symbol}]: {e}")
            return None

    # ── REST: 해외지수/환율/금 현재가 ──── v1.5.0(2026-12) 신규
    async def _fetch_overseas_chart(self, div: str, code: str) -> dict | None:
        """FHKST03030100 - 해외주식 종목/지수/환율 기간별시세(일).
        현재가 요약(output1)만 쓰면 되므로 최근 7일 범위로 짧게 조회 (주말/휴장 끼어도 빈 응답 방지)."""
        access_token = await self._get_access_token()
        if not access_token:
            return None
        url = f"{self._url_base}/uapi/overseas-price/v1/quotations/inquire-daily-chartprice"
        headers = {
            "authorization": f"Bearer {access_token}",
            "appkey":        self._app_key,
            "appsecret":     self._app_secret,
            "tr_id":         TR_OVERSEAS_CHART,
            "custtype":      "P",
        }
        today = datetime.now(KST).date()
        params = {
            "FID_COND_MRKT_DIV_CODE": div,    # N=해외지수 / X=환율 / S=금선물
            "FID_INPUT_ISCD":         code,   # 예: .DJI
            "FID_INPUT_DATE_1":       (today - timedelta(days=7)).strftime("%Y%m%d"),
            "FID_INPUT_DATE_2":       today.strftime("%Y%m%d"),
            "FID_PERIOD_DIV_CODE":    "D",
        }
        try:
            async with self._session.get(url, headers=headers, params=params, ssl=False) as resp:
                body = await resp.json()
                log.debug(f"[해외] 지수/환율 원본 응답 [{div}:{code}]: {body.get('rt_cd')} {body.get('output1')}")
                if body.get("rt_cd") not in (None, "0"):
                    log.warning(f"[해외] 지수/환율 오류 [{div}:{code}]: {body.get('msg_cd')} {body.get('msg1')}")
                    return None
                out = body.get("output1", {})
                if isinstance(out, list):
                    out = out[0] if out else {}
                return parse_overseas_chart(out, div, code)
        except Exception as e:
            log.error(f"[해외] 지수/환율 조회 실패 [{div}:{code}]: {e}")
            return None

    def _overseas_item_is_live(self, item: dict) -> bool:
        """이 해외 항목을 지금 빠르게 조회해야 하는지.
        - 해외주식: 그 거래소 정규장(±10분)일 때만
        - 해외지수(N): 미국장 시간대를 기준으로 판단(나스닥/S&P/다우가 주 용도)
        - 환율(X)/금(S): 거의 24시간 움직이므로 항상"""
        if item["kind"] == "stock":
            return is_overseas_market_open(item["market"])
        if item["market"] == "N":
            return is_overseas_market_open("NAS")
        return True

    # ── 해외 시세 polling 루프 (독립 태스크) ──── v1.5.0(2026-12) 신규
    async def _run_overseas_poll(self):
        """해외 항목을 주기적으로 조회.
        장이 열린 항목은 매 회차(기본 30초) 조회, 닫힌 항목은 OVERSEAS_IDLE_POLL(10분)마다만 조회.
        시작 직후 1회는 모든 항목을 조회해서 재시작 직후에도 마지막 종가가 바로 뜨게 함."""
        await asyncio.sleep(12)  # 다른 태스크들과 토큰 요청 시점이 겹치지 않게 살짝 늦게 시작
        last_fetch: dict[str, float] = {}

        while True:
            try:
                now_mono = time.monotonic()
                for entity_name, item in list(self._overseas.items()):
                    live = self._overseas_item_is_live(item)
                    due = now_mono - last_fetch.get(entity_name, -1e9) >= OVERSEAS_IDLE_POLL
                    if not live and not due:
                        continue
                    if item["kind"] == "stock":
                        data = await self._fetch_overseas_stock(item["market"], item["code"])
                    else:
                        data = await self._fetch_overseas_chart(item["market"], item["code"])
                    # 실패해도 시도 시각은 기록 - 잘못된 코드가 장외에 30초마다 계속 호출되는 것 방지
                    last_fetch[entity_name] = now_mono
                    if data:
                        data["market_open"] = live
                        self._notify(entity_name, data)
                        log.debug(f"[해외] {entity_name} = {data['price']} ({data['change_rate']:+.2f}%)")
                    await asyncio.sleep(0.5)  # KIS 초당 호출 제한 방어
            except asyncio.CancelledError:
                log.info("해외 시세 polling 태스크 종료")
                break
            except Exception as e:
                log.error(f"해외 시세 polling 오류: {e}")

            await asyncio.sleep(self._overseas_poll)

    # ── 이동평균(MA) polling 루프 (독립 태스크) ──── v1.5.0 신규
    async def _run_ma_poll(self):
        """설정된 모든 MA 센서를 주기적으로 재계산. 일봉 기반이라 자주 갱신할
        필요 없음(기본 30분). 같은 종목/지수에 여러 기간(10일/30일/200일 등)이
        설정돼 있으면, 히스토리 조회는 한 번만 하고 그 안에서 여러 기간을
        한꺼번에 계산함(같은 code에 대한 중복 API 호출 방지)."""
        await asyncio.sleep(10)  # 시작 직후 세션/토큰 준비 대기

        while True:
            try:
                if self._mas:
                    # code+market_type 조합별로 필요한 최대 기간을 모아서
                    # 히스토리 조회를 1회만 하고 여러 엔티티에 재사용
                    grouped: dict[tuple, list] = {}
                    for entity_name, cfg in self._mas.items():
                        key = (cfg["code"], cfg["market_type"])
                        grouped.setdefault(key, []).append((entity_name, cfg["period"]))

                    for (code, market_type), items in grouped.items():
                        max_period = max(p for _, p in items)
                        closes = await self._fetch_period_closes(code, market_type, max_period)
                        if not closes:
                            log.warning(f"[MA] 히스토리 조회 실패 - {code}({market_type}) 계산 스킵")
                            continue

                        for entity_name, period in items:
                            if len(closes) < period:
                                log.warning(
                                    f"[MA] {entity_name}: 확보된 데이터({len(closes)}일)가 "
                                    f"요청 기간({period}일)보다 적어 계산 스킵"
                                )
                                continue
                            ma_value = sum(closes[-period:]) / period
                            result = {
                                "price":       round(ma_value, 2),
                                "period":      period,
                                "base_code":   code,
                                "market_type": market_type,
                                "data_points": len(closes),
                                "last_calc":   datetime.now(KST).isoformat(),
                            }
                            self._notify(entity_name, result)
                            log.debug(f"[MA] {entity_name} = {ma_value:,.2f} "
                                      f"({period}일선, 데이터 {len(closes)}개)")
                        await asyncio.sleep(0.5)

            except asyncio.CancelledError:
                log.info("MA polling 태스크 종료")
                break
            except Exception as e:
                log.error(f"MA polling 오류: {e}")

            await asyncio.sleep(self._ma_poll)

    # ── 지수 polling 루프 (독립 태스크) ──────────
    async def _run_index_poll(self):
        """v1.0.0: 장중/장외 무관하게 주기적으로 지수 REST API 조회
        - WebSocket 루프와 별도 태스크로 실행
        - 지수는 WebSocket 미지원이므로 REST polling 필수
        - _index_poll 초(기본 30초) 간격으로 반복
        - 토큰이 없으면 직접 발급 후 조회 (장외에도 동작)
        """
        # HA 시작 직후 세션 준비 대기
        await asyncio.sleep(5)

        while True:
            try:
                # 토큰 없으면 직접 발급 (장외에도 지수 조회 가능하도록)
                if not self._access_token:
                    await self._get_access_token()

                for code, entity_name in list(self._indexes.items()):
                    data = await self._fetch_index_price(code)
                    # v1.0.0: price가 0 이하면 KIS 서버 점검/비정상값으로 판단 → 마지막 정상값 유지
                    if data and float(data.get("price", 0)) > 0:
                        self._notify(entity_name, data)
                        log.debug(f"지수 polling: {code} {data['price']}pt")
                    elif data:
                        log.warning(f"지수 비정상값 무시: {code} price={data.get('price')}")
                    await asyncio.sleep(0.5)

            except asyncio.CancelledError:
                log.info("지수 polling 태스크 종료")
                break
            except Exception as e:
                log.error(f"지수 polling 오류: {e}")

            await asyncio.sleep(self._index_poll)

    # ── 수급(기관 순매수) polling 루프 (독립 태스크) ──── v1.3.0 신규
    async def _run_investor_poll(self):
        """장중/장외 무관하게 주기적으로 종목별 + 시장 전체 기관/외국인/개인 순매수 조회

        - _index_poll과 동일한 패턴: 별도 태스크로 독립 실행
        - 기존 self.data(가격/체결 정보)를 지우지 않도록, 조회한 수급 값만
          기존 캐시 위에 "병합"해서 _notify 호출 (그냥 덮어쓰면 가격 필드가 사라짐)
        - v1.4.0: 종목(KIS REST)뿐 아니라 지수(pykrx)도 같은 루프에서 같이 처리.
          둘 다 "하루 몇 번만 갱신되는 수급 데이터"라 굳이 태스크를 따로 둘 필요가 없음.
        """
        await asyncio.sleep(7)  # 시작 직후 세션/토큰 준비 대기

        while True:
            try:
                for symbol, entity_name in list(self._stocks.items()):
                    investor = await self._fetch_stock_investor(symbol)
                    if investor:
                        # 기존 캐시(가격 등) + 새로 받은 수급 데이터 병합
                        merged = {**self.data.get(entity_name, {}), **investor}
                        self._notify(entity_name, merged)
                        log.debug(
                            f"수급 polling: {symbol} 기관 {investor['investor_institution_buy']:,} / "
                            f"외국인 {investor['investor_foreign_buy']:,} / 개인 {investor['investor_individual_buy']:,}"
                        )
                    await asyncio.sleep(0.5)

                # v1.4.0: 지수(코스피/코스닥) 시장 전체 수급 - pykrx 기반
                for code, entity_name in list(self._indexes.items()):
                    investor = await self._fetch_index_investor(code)
                    if investor:
                        merged = {**self.data.get(entity_name, {}), **investor}
                        self._notify(entity_name, merged)
                        log.debug(
                            f"시장 수급 polling: {code} 기관 {investor['investor_institution_buy']:,} / "
                            f"외국인 {investor['investor_foreign_buy']:,} / 개인 {investor['investor_individual_buy']:,}"
                        )
                    await asyncio.sleep(0.5)

            except asyncio.CancelledError:
                log.info("수급 polling 태스크 종료")
                break
            except Exception as e:
                log.error(f"수급 polling 오류: {e}")

            await asyncio.sleep(self._investor_poll)

    # ── 전체 종가/지수 일괄 조회 ─────────────────
    async def _fetch_all_closing(self):
        """종목 + 지수 전체 종가 조회 → 콜백 호출"""
        log.info("종가 초기화/업데이트 중...")
        for symbol, entity_name in self._stocks.items():
            data = await self._fetch_stock_price(symbol)
            if data:
                self._notify(entity_name, data)
                log.info(f"종가: {symbol} {data['price']:,}원 ({data['sign']}{data['change_rate']:+.2f}%)")
            await asyncio.sleep(0.5)

        for code, entity_name in self._indexes.items():
            data = await self._fetch_index_price(code)
            if data:
                self._notify(entity_name, data)
                log.info(f"지수: {code} {data['price']}pt ({data['sign']}{data['change_rate']:+.2f}%)")
            await asyncio.sleep(0.5)

    # ── 메인 루프 ────────────────────────────────
    async def _run(self):
        last_update: dict[str, float] = {}

        # 시작 즉시 종가 로드
        try:
            await self._fetch_all_closing()
        except Exception as e:
            log.error(f"초기 종가 조회 실패: {e}")

        while True:
            try:
                # 장외 대기
                # [v1.4.1] 대기 중 종목 종가가 하나도 없으면(시작 때 조회 실패) 10분마다 다시 시도
                #   예전: while not is_market_hours(): await asyncio.sleep(60)
                waited = 0
                while not is_market_hours():
                    await asyncio.sleep(60)
                    waited += 1
                    if waited % 10 == 0 and self._stocks and not any(e in self.data for e in self._stocks.values()):
                        log.info("[v1.4.1] 장외 종가가 없어 다시 조회")
                        try:
                            await self._fetch_all_closing()
                        except Exception as e:
                            log.error(f"종가 재조회 실패: {e}")

                log.info("장 시작 - WebSocket 연결")
                approval_key = await self._get_approval_key()

                async with websockets.connect(
                    KIS_WS_URL,
                    ping_interval=60,
                    ping_timeout=30,
                    close_timeout=10,
                    max_size=1024 * 1024,
                    open_timeout=30,
                ) as ws:
                    log.info(f"WebSocket 연결 완료")

                    # 종목 구독
                    for symbol in self._stocks:
                        msg = json.dumps({
                            "header": {
                                "approval_key": approval_key,
                                "custtype":     "P",
                                "tr_type":      "1",
                                "content-type": "utf-8",
                            },
                            "body": {"input": {"tr_id": TR_STOCK_CONTRACT, "tr_key": symbol}}
                        })
                        await ws.send(msg)
                        log.info(f"구독: {symbol} ({self._stocks[symbol]})")
                        await asyncio.sleep(0.1)

                    # 수신 루프
                    async for raw_msg in ws:
                        if raw_msg.startswith("{"):
                            msg = json.loads(raw_msg)
                            rt_cd = msg.get("body", {}).get("rt_cd", "")
                            if rt_cd != "0":
                                log.warning(f"제어 메시지: {msg}")
                            continue

                        parts = raw_msg.split("|")
                        if len(parts) < 4 or parts[0] != "0" or parts[1] != TR_STOCK_CONTRACT:
                            continue

                        data = parse_ws_message(parts[3])
                        if not data:
                            continue

                        symbol = data["symbol"]
                        entity_name = self._stocks.get(symbol)
                        if not entity_name:
                            continue

                        now = time.time()
                        if now - last_update.get(symbol, 0) < self._throttle_sec:
                            continue
                        last_update[symbol] = now

                        self._notify(entity_name, data)

            except websockets.exceptions.ConnectionClosed as e:
                log.warning(f"WebSocket 끊김: {e}")
                if not is_market_hours():
                    log.info("장마감 → 종가 업데이트")
                    try:
                        await self._fetch_all_closing()
                    except Exception as ce:
                        log.error(f"종가 조회 오류: {ce}")
                await asyncio.sleep(10)

            except asyncio.CancelledError:
                log.info("Coordinator 종료")
                break

            except Exception as e:
                log.error(f"예외: {e} — 15초 후 재시도")
                await asyncio.sleep(15)
