# v1.6.0
# [버전 히스토리 - 내림차순]
#   v1.6.0 (2026-12-21): 구성 메뉴에 "API 키 변경" 추가 (사용자 "API를 바꾸는 방법이 있나?" → "오케이 만들어줘")
#     - 왜: 한투 앱을 새로 등록하면 옛 App Key가 막히는데, 지금까지는 키를 바꾸는 메뉴가 없어
#           통합을 지우고 종목·지수·MA·해외 20개를 다시 등록해야 했음.
#     - 새 키를 넣으면 KIS에 실제로 접속해(approval_key 발급) 맞는 키일 때만 저장 - 틀린 키로 덮어쓰는 것 방지.
#     - 저장은 entry.data와 entry.options 둘 다(__init__이 {**data, **options}로 읽고, options에도 옛 키 복사본이 있어서
#       한쪽만 바꾸면 옛 키가 이김). 한 번에 바꿔 재시작도 한 번만. 종목·지수·MA·해외 목록은 그대로.
#     - 키 입력칸은 비밀번호 칸(화면에 안 보임). 키는 로그에 남기지 않음.
#   v1.5.0 (2026-12-06): "해외 시세 추가" 메뉴 + 해외 조회 간격 슬라이더 + 삭제 목록에 해외 포함
#   v1.4.0: MA 정식 릴리즈
#   v1.7.1(개발번호): entity 이름을 종목코드로 단순화
#   v1.0.0: 최초 작성
#
# v1.0.0
# KIS 실시간 주식 시세 Config Flow
# ─────────────────────────────────────────────────────────────────────────────
# [개요]
# HA UI에서 App Key/Secret 입력, 종목/지수 추가·삭제, 업데이트 간격 설정을 처리.
# options_flow에서 저장된 종목/지수는 entry.options에 기록됨.
#
# [v1.4.0] selector 사용으로 UI 개선, 종목명 자동 조회, 삭제 버그 수정
# [v1.7.1] entity 이름 단순화: 종목명 영문변환 → 종목코드 그대로 사용
#   - 기존: sensor.kis_tiger_riceubudongsaninpeura (종목명 영문 변환, 너무 길고 불명확)
#   - 변경: sensor.kis_329200 (종목코드 6자리, 단순하고 명확)
#   - _to_entity() 함수 제거 (더 이상 사용 안 함)
#   - 지수는 기존 유지: sensor.kis_kospi / sensor.kis_kosdaq
# [v1.8.0] 수급(기관 순매수) polling 간격 설정 슬라이더 추가
#   - 기존 종목/지수 간격 설정 화면에 investor_poll_sec 슬라이더만 추가 (구조는 그대로)
# [v1.5.0] 이동평균선(MA) 추가 메뉴 신설
#   - 메인 메뉴에 "이동평균선(MA) 추가" 항목 추가. 기존에 등록된 종목/지수 중 하나를
#     고르고, 원하는 기간을 콤마로 구분해 입력하면(예: "10,30,60,200") 한 번에 여러
#     MA 센서가 생성됨. 삭제 메뉴에도 MA 항목이 같이 뜨도록 통합.
# [v1.5.2] MA 추가 화면의 periods 입력란 기본값 제거
#   - "10,20,60,200"이 미리 채워져 있으면 안 건드리고 그대로 제출할 위험이 있어서
#     기본값 없이 빈 칸으로 시작하도록 변경 - Required라 빈 채로는 제출 자체가 안 됨.
# [v1.4.0] 정식 릴리즈 확정 (버전 번호 정리만, 코드 변경 없음)
# [v1.5.0 (2026-12-06)] 해외 시세 추가 메뉴
#   - 한 화면에서 "시장"(해외주식 거래소 9곳 또는 해외지수/환율/금)과 코드를 입력 →
#     다음 화면에서 표시 이름 확인. 해외주식은 티커를 대문자로 정리(nvda → NVDA).
#   - entity는 코드를 소문자+밑줄로 정리해서 자동 결정 (NVDA → sensor.kis_nvda, .DJI → sensor.kis_dji).
#     국내/지수/MA/해외 전체에서 이름이 겹치면 추가를 막음(unique_id 충돌 방지).
# ─────────────────────────────────────────────────────────────────────────────

import re

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
import aiohttp

from .const import (
    DOMAIN,
    CONF_APP_KEY, CONF_APP_SECRET, CONF_URL_BASE,
    CONF_STOCKS, CONF_INDEXES,
    CONF_THROTTLE_SEC, CONF_INDEX_POLL, CONF_INVESTOR_POLL,
    CONF_MAS, CONF_MA_POLL,
    KIS_REST_BASE_DEFAULT,
    DEFAULT_THROTTLE_SEC, DEFAULT_INDEX_POLL, DEFAULT_INVESTOR_POLL, DEFAULT_MA_POLL,
    MIN_THROTTLE_SEC, MAX_THROTTLE_SEC,
    MIN_INDEX_POLL, MAX_INDEX_POLL,
    MIN_INVESTOR_POLL, MAX_INVESTOR_POLL,
    MIN_MA_POLL, MAX_MA_POLL,
    MA_MIN_PERIOD, MA_MAX_PERIOD,
    # v1.5.0(2026-12): 해외 시세
    CONF_OVERSEAS, CONF_OVERSEAS_POLL, DEFAULT_OVERSEAS_POLL,
    MIN_OVERSEAS_POLL, MAX_OVERSEAS_POLL,
    OVERSEAS_EXCHANGES, OVERSEAS_CHART_DIVS, OVERSEAS_INDEX_EXAMPLES,
)


def overseas_entity_slug(code: str) -> str:
    """v1.5.0(2026-12) - 해외 코드 → entity 이름 (NVDA → nvda, .DJI → dji, FX@KRW → fx_krw).
    HA entity_id에 쓸 수 없는 문자는 밑줄로 바꾸고 앞뒤 밑줄은 제거."""
    return re.sub(r"[^a-z0-9]+", "_", str(code).strip().lower()).strip("_")


def overseas_market_options() -> list[dict]:
    """v1.5.0(2026-12) - 해외 추가 화면의 "시장" 선택지 (value = "stock:NAS" / "chart:N")"""
    opts = [
        {"value": f"stock:{k}", "label": f"해외주식 - {v[0]} ({k}, {v[1]})"}
        for k, v in OVERSEAS_EXCHANGES.items()
    ]
    opts += [
        {"value": f"chart:{k}", "label": f"{v[0]} ({k})"}
        for k, v in OVERSEAS_CHART_DIVS.items()
    ]
    return opts


async def _validate_kis_key(app_key: str, app_secret: str, url_base: str) -> bool:
    """App Key / Secret 유효성 검증 (WebSocket approval_key 발급 시도)"""
    url = f"{url_base}/oauth2/Approval"
    payload = {"grant_type": "client_credentials", "appkey": app_key, "secretkey": app_secret}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                return bool((await resp.json()).get("approval_key"))
    except Exception:
        return False


async def _get_token(app_key: str, app_secret: str, url_base: str) -> str:
    """REST API 접근용 Bearer 토큰 발급"""
    url = f"{url_base}/oauth2/tokenP"
    payload = {"grant_type": "client_credentials", "appkey": app_key, "appsecret": app_secret}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, ssl=False, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                return (await resp.json()).get("access_token", "")
    except Exception:
        return ""


async def _fetch_stock_info(app_key: str, app_secret: str, url_base: str, code: str) -> tuple[str, str]:
    """종목코드 → (entity 이름, 한글 종목명) 반환

    v1.7.1 변경:
    - entity: 종목코드 그대로 사용 (예: "329200" → sensor.kis_329200)
    - 기존 stock_{code} 방식 제거
    - friendly_name: 한글 종목명 (KIS API 조회, 실패 시 빈 문자열)
    """
    token = await _get_token(app_key, app_secret, url_base)
    entity = code          # ★ v1.7.1: 종목코드를 entity 이름으로 직접 사용
    friendly = ""
    if not token:
        return entity, friendly
    url = f"{url_base}/uapi/domestic-stock/v1/quotations/inquire-price"
    headers = {
        "authorization": f"Bearer {token}",
        "appkey": app_key, "appsecret": app_secret,
        "tr_id": "FHKST01010100", "custtype": "P",
    }
    params = {"fid_cond_mrkt_div_code": "J", "fid_input_iscd": code}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, params=params, ssl=False,
                                   timeout=aiohttp.ClientTimeout(total=10)) as resp:
                out = (await resp.json()).get("output", {})
                kor_name = out.get("hts_kor_isnm", "")
                if kor_name:
                    friendly = kor_name
    except Exception:
        pass
    return entity, friendly


class KisRealtimeConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self._data = {}

    async def async_step_user(self, user_input=None):
        """초기 설정: App Key / Secret 입력"""
        errors = {}
        if user_input is not None:
            valid = await _validate_kis_key(
                user_input[CONF_APP_KEY],
                user_input[CONF_APP_SECRET],
                user_input.get(CONF_URL_BASE, KIS_REST_BASE_DEFAULT),
            )
            if valid:
                self._data.update(user_input)
                return await self.async_step_interval()
            errors["base"] = "invalid_auth"

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_APP_KEY): str,
                vol.Required(CONF_APP_SECRET): str,
                vol.Optional(CONF_URL_BASE, default=KIS_REST_BASE_DEFAULT): str,
            }),
            errors=errors,
        )

    async def async_step_interval(self, user_input=None):
        """업데이트 간격 설정"""
        if user_input is not None:
            self._data.update(user_input)
            return self.async_create_entry(
                title="KIS 실시간 주식 시세",
                data={**self._data, CONF_STOCKS: [], CONF_INDEXES: [], CONF_OVERSEAS: []},
            )
        return self.async_show_form(
            step_id="interval",
            data_schema=vol.Schema({
                vol.Optional(CONF_THROTTLE_SEC, default=DEFAULT_THROTTLE_SEC):
                    selector.NumberSelector(selector.NumberSelectorConfig(
                        min=MIN_THROTTLE_SEC, max=MAX_THROTTLE_SEC, step=1, mode="slider")),
                vol.Optional(CONF_INDEX_POLL, default=DEFAULT_INDEX_POLL):
                    selector.NumberSelector(selector.NumberSelectorConfig(
                        min=MIN_INDEX_POLL, max=MAX_INDEX_POLL, step=5, mode="slider")),
                # v1.8.0: 수급(기관 순매수) polling 간격
                vol.Optional(CONF_INVESTOR_POLL, default=DEFAULT_INVESTOR_POLL):
                    selector.NumberSelector(selector.NumberSelectorConfig(
                        min=MIN_INVESTOR_POLL, max=MAX_INVESTOR_POLL, step=10, mode="slider")),
                # v1.5.0(2026-12): 해외 시세 조회 간격 (해외장 열려 있을 때)
                vol.Optional(CONF_OVERSEAS_POLL, default=DEFAULT_OVERSEAS_POLL):
                    selector.NumberSelector(selector.NumberSelectorConfig(
                        min=MIN_OVERSEAS_POLL, max=MAX_OVERSEAS_POLL, step=5, mode="slider")),
            }),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return KisRealtimeOptionsFlow(config_entry)


class KisRealtimeOptionsFlow(config_entries.OptionsFlow):

    def __init__(self, config_entry):
        self._entry    = config_entry
        # options 우선, 없으면 data에서 읽음
        opts = config_entry.options if config_entry.options else config_entry.data
        self._stocks   = list(opts.get(CONF_STOCKS, []))
        self._indexes  = list(opts.get(CONF_INDEXES, []))
        self._mas      = list(opts.get(CONF_MAS, []))  # v1.5.0
        self._throttle = opts.get(CONF_THROTTLE_SEC, DEFAULT_THROTTLE_SEC)
        self._poll     = opts.get(CONF_INDEX_POLL, DEFAULT_INDEX_POLL)
        self._investor_poll = opts.get(CONF_INVESTOR_POLL, DEFAULT_INVESTOR_POLL)  # v1.8.0
        self._ma_poll  = opts.get(CONF_MA_POLL, DEFAULT_MA_POLL)  # v1.5.0
        self._overseas = list(opts.get(CONF_OVERSEAS, []))  # v1.5.0(2026-12)
        self._overseas_poll = opts.get(CONF_OVERSEAS_POLL, DEFAULT_OVERSEAS_POLL)  # v1.5.0(2026-12)
        self._pending_overseas: dict = {}  # v1.5.0(2026-12): 해외 추가 1→2단계 사이 임시 저장
        self._pending_code     = ""
        self._pending_entity   = ""
        self._pending_friendly = ""

    def _save(self):
        """현재 상태를 options에 저장"""
        return self.async_create_entry(title="", data={
            **self._entry.data,
            CONF_STOCKS:       self._stocks,
            CONF_INDEXES:      self._indexes,
            CONF_MAS:          self._mas,  # v1.5.0
            CONF_THROTTLE_SEC: int(self._throttle),
            CONF_INDEX_POLL:   int(self._poll),
            CONF_INVESTOR_POLL: int(self._investor_poll),  # v1.8.0
            CONF_MA_POLL:      int(self._ma_poll),  # v1.5.0
            CONF_OVERSEAS:     self._overseas,  # v1.5.0(2026-12)
            CONF_OVERSEAS_POLL: int(self._overseas_poll),  # v1.5.0(2026-12)
        })

    def _all_entity_names(self) -> set[str]:
        """v1.5.0(2026-12) - 국내/지수/MA/해외 전체 entity 이름 (중복 추가 방지용)"""
        return (
            {s["entity"] for s in self._stocks}
            | {i["entity"] for i in self._indexes}
            | {m["entity"] for m in self._mas}
            | {o["entity"] for o in self._overseas}
        )

    async def async_step_init(self, user_input=None):
        return await self.async_step_menu()

    async def async_step_menu(self, user_input=None):
        """메인 메뉴: 종목/지수 추가·삭제·간격 조정·저장"""
        if user_input is not None:
            action = user_input.get("action")
            if action == "add_stock":  return await self.async_step_add_stock_code()
            if action == "add_index":  return await self.async_step_add_index()
            if action == "add_ma":     return await self.async_step_add_ma()  # v1.5.0
            if action == "add_overseas": return await self.async_step_add_overseas()  # v1.5.0(2026-12)
            if action == "remove":     return await self.async_step_remove()
            if action == "interval":   return await self.async_step_interval()
            if action == "change_key": return await self.async_step_change_key()  # v1.6.0
            return self._save()

        # 현재 등록 목록 표시 (sensor ID 형태로)
        stock_list = ", ".join(f"sensor.kis_{s['entity']}" for s in self._stocks) or "없음"
        index_list = ", ".join(f"sensor.kis_{i['entity']}" for i in self._indexes) or "없음"
        ma_list    = ", ".join(f"sensor.kis_{m['entity']}" for m in self._mas) or "없음"  # v1.5.0
        overseas_list = ", ".join(f"sensor.kis_{o['entity']}" for o in self._overseas) or "없음"  # v1.5.0(2026-12)

        return self.async_show_form(
            step_id="menu",
            data_schema=vol.Schema({
                vol.Required("action", default="save"): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=[
                        {"value": "add_stock", "label": "종목 추가 (ETF/개별주)"},
                        {"value": "add_index", "label": "지수 추가 (코스피/코스닥)"},
                        {"value": "add_ma",    "label": "이동평균선(MA) 추가"},  # v1.5.0
                        {"value": "add_overseas", "label": "해외 시세 추가 (미국 주식 / 해외지수 / 환율 / 금)"},  # v1.5.0(2026-12)
                        {"value": "remove",    "label": "종목/지수/MA/해외 삭제"},
                        {"value": "interval",  "label": f"업데이트 간격 조정 (종목 {int(self._throttle)}초 / 지수 {int(self._poll)}초 / 수급 {int(self._investor_poll)}초 / MA {int(self._ma_poll)}초 / 해외 {int(self._overseas_poll)}초)"},
                        {"value": "change_key", "label": "API 키 변경 (App Key / App Secret)"},  # v1.6.0
                        {"value": "save",      "label": "저장"},
                    ], mode="list")
                ),
            }),
            description_placeholders={"stocks": stock_list, "indexes": index_list, "mas": ma_list,
                                      "overseas": overseas_list},
        )

    async def async_step_change_key(self, user_input=None):
        """v1.6.0 - App Key / App Secret 바꾸기.
        KIS에 접속해 맞는 키인지 확인한 뒤 data·options를 한 번에 바꾸고 통합을 다시 시작함.
        (주의) 이 메뉴에서 저장하면 같은 창에서 아직 '저장'하지 않은 종목 추가·삭제는 반영되지 않음 - 아래 안내문에 적어 둠."""
        errors = {}
        url_base = self._entry.data.get(CONF_URL_BASE) or KIS_REST_BASE_DEFAULT
        if user_input is not None:
            new_key = str(user_input.get(CONF_APP_KEY, "")).strip()
            new_secret = str(user_input.get(CONF_APP_SECRET, "")).strip()
            if not new_key or not new_secret:
                errors["base"] = "invalid_auth"
            elif not await _validate_kis_key(new_key, new_secret, url_base):
                errors["base"] = "invalid_auth"   # 키 값은 메시지·로그에 안 남김
            else:
                new_keys = {CONF_APP_KEY: new_key, CONF_APP_SECRET: new_secret}
                # data·options 둘 다 한 번에 갱신 → update listener가 한 번만 돌아 재시작 1회
                self.hass.config_entries.async_update_entry(
                    self._entry,
                    data={**self._entry.data, **new_keys},
                    options={**self._entry.options, **new_keys} if self._entry.options else self._entry.options,
                )
                return self.async_abort(reason="key_updated")

        pw = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))
        return self.async_show_form(
            step_id="change_key",
            data_schema=vol.Schema({
                vol.Required(CONF_APP_KEY): pw,
                vol.Required(CONF_APP_SECRET): pw,
            }),
            errors=errors,
        )

    async def async_step_add_stock_code(self, user_input=None):
        """종목 추가 1단계: 종목코드 입력"""
        errors = {}
        if user_input is not None:
            code = str(user_input["code"]).zfill(6)
            if any(s["code"] == code for s in self._stocks):
                errors["code"] = "already_exists"
            else:
                self._pending_code = code
                self._pending_entity, self._pending_friendly = await _fetch_stock_info(
                    self._entry.data[CONF_APP_KEY],
                    self._entry.data[CONF_APP_SECRET],
                    self._entry.data.get(CONF_URL_BASE, KIS_REST_BASE_DEFAULT),
                    code,
                )
                return await self.async_step_add_stock_confirm()

        return self.async_show_form(
            step_id="add_stock_code",
            data_schema=vol.Schema({vol.Required("code"): str}),
            errors=errors,
            description_placeholders={"example": "예) 069500 (KODEX 200), 005930 (삼성전자)"},
        )

    async def async_step_add_stock_confirm(self, user_input=None):
        """종목 추가 2단계: 표시 이름(friendly_name) 확인·수정
        entity는 종목코드로 자동 확정 (수정 불가)
        """
        if user_input is not None:
            friendly = user_input.get("friendly_name", "").strip() or f"[KIS] {self._pending_code}"
            self._stocks.append({
                "code":          self._pending_code,
                "entity":        self._pending_entity,   # 종목코드 (예: "329200")
                "friendly_name": friendly,
            })
            return await self.async_step_menu()

        return self.async_show_form(
            step_id="add_stock_confirm",
            data_schema=vol.Schema({
                vol.Optional("friendly_name", default=self._pending_friendly): str,
            }),
            description_placeholders={
                "code":   self._pending_code,
                "entity": self._pending_entity,
                "sensor": f"sensor.kis_{self._pending_entity}",  # 예: sensor.kis_329200
            },
        )

    async def async_step_add_ma(self, user_input=None):
        """v1.5.0 신규 - 이동평균선(MA) 추가: 대상(종목/지수) 선택 + 원하는
        기간을 콤마로 구분해 한 번에 여러 개 추가 가능 (예: "10,30,60,200").
        기간 개수 제한은 없음 - 원하는 만큼 자유롭게 입력.
        """
        targets = (
            [{"value": f"stock:{s['code']}", "label": f"{s.get('friendly_name') or s['entity']} ({s['code']})"} for s in self._stocks] +
            [{"value": f"index:{i['code']}", "label": f"{i.get('friendly_name') or i['entity']} ({i['code']})"} for i in self._indexes]
        )
        if not targets:
            # 종목/지수를 먼저 하나 이상 추가해야 MA를 걸 수 있음
            return await self.async_step_menu()

        errors = {}
        if user_input is not None:
            market_type, code = user_input["target"].split(":", 1)
            periods_raw = user_input["periods"]

            periods: list[int] = []
            parse_ok = True
            for token in periods_raw.split(","):
                token = token.strip()
                if not token:
                    continue
                try:
                    periods.append(int(token))
                except ValueError:
                    parse_ok = False
                    break

            out_of_range = [p for p in periods if not (MA_MIN_PERIOD <= p <= MA_MAX_PERIOD)]

            if not parse_ok or not periods:
                errors["periods"] = "invalid_periods"
            elif out_of_range:
                errors["periods"] = "period_out_of_range"
            else:
                target_list = self._stocks if market_type == "stock" else self._indexes
                target_meta = next((t for t in target_list if t["code"] == code), None)
                base_name = (target_meta.get("friendly_name") or code) if target_meta else code

                added = 0
                for period in sorted(set(periods)):
                    entity = f"{code}_ma{period}"
                    if any(m["entity"] == entity for m in self._mas):
                        continue  # 이미 있는 조합은 조용히 건너뜀
                    self._mas.append({
                        "code":          code,
                        "market_type":   market_type,
                        "period":        period,
                        "entity":        entity,
                        "friendly_name": f"{base_name} {period}일선",
                    })
                    added += 1

                if added == 0:
                    errors["periods"] = "already_exists"
                else:
                    return await self.async_step_menu()

        return self.async_show_form(
            step_id="add_ma",
            data_schema=vol.Schema({
                vol.Required("target"): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=targets, mode="list")),
                # v1.5.2: 기본값(default)을 없앰 - "10,20,60,200"이 미리 채워져 있으면
                # 사용자가 직접 안 건드리고 실수로 그대로 제출할 위험이 있었음.
                # Required라 빈 채로는 제출 자체가 안 되니, 매번 직접 입력해야만 넘어감.
                vol.Required("periods"): str,
            }),
            errors=errors,
            description_placeholders={
                "example": f"예) 10,30,60,200 (콤마로 구분, 각 {MA_MIN_PERIOD}~{MA_MAX_PERIOD} 사이 원하는 만큼)"
            },
        )

    async def async_step_add_overseas(self, user_input=None):
        """v1.5.0(2026-12) 해외 시세 추가 1단계: 시장 선택 + 코드 입력
        - 해외주식: 거래소 + 티커 (예: 나스닥 + NVDA, 아멕스 + TQQQ)
        - 해외지수/환율/금: 시장구분 + 코드 (예: 해외지수 + .DJI)"""
        errors = {}
        if user_input is not None:
            kind, market = user_input["market"].split(":", 1)
            code = str(user_input["code"]).strip()
            if kind == "stock":
                code = code.upper()  # 티커는 대문자가 표준
            entity = overseas_entity_slug(code)
            if not code or not entity:
                errors["code"] = "invalid_code"
            elif entity in self._all_entity_names():
                errors["code"] = "already_exists"
            else:
                self._pending_overseas = {"kind": kind, "market": market, "code": code, "entity": entity}
                return await self.async_step_add_overseas_confirm()

        return self.async_show_form(
            step_id="add_overseas",
            data_schema=vol.Schema({
                vol.Required("market", default="stock:NAS"): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=overseas_market_options(), mode="dropdown")),
                vol.Required("code"): str,
            }),
            errors=errors,
            description_placeholders={
                "example": f"해외주식 예) NVDA, AAPL (TQQQ는 나스닥 상장) / 해외지수 예) {OVERSEAS_INDEX_EXAMPLES}"
            },
        )

    async def async_step_add_overseas_confirm(self, user_input=None):
        """v1.5.0(2026-12) 해외 시세 추가 2단계: 표시 이름 확인·수정"""
        p = self._pending_overseas
        if user_input is not None:
            friendly = user_input.get("friendly_name", "").strip() or p["code"]
            self._overseas.append({**p, "friendly_name": friendly})
            self._pending_overseas = {}
            return await self.async_step_menu()

        return self.async_show_form(
            step_id="add_overseas_confirm",
            data_schema=vol.Schema({
                vol.Optional("friendly_name", default=p["code"]): str,
            }),
            description_placeholders={
                "code":   f"{p['market']}:{p['code']}",
                "sensor": f"sensor.kis_{p['entity']}",
            },
        )

    async def async_step_add_index(self, user_input=None):
        """지수 추가 1단계: 코스피/코스닥 선택"""
        if user_input is not None:
            code = str(user_input["code"]).zfill(4)
            if any(i["code"] == code for i in self._indexes):
                return self.async_show_form(
                    step_id="add_index",
                    data_schema=vol.Schema({
                        vol.Required("code"): selector.SelectSelector(
                            selector.SelectSelectorConfig(options=[
                                {"value": "0001", "label": "코스피 (0001) → sensor.kis_kospi"},
                                {"value": "1001", "label": "코스닥 (1001) → sensor.kis_kosdaq"},
                            ], mode="list")
                        ),
                    }),
                    errors={"code": "already_exists"},
                )
            self._pending_code = code
            # 지수는 코드번호보다 이름이 직관적이므로 기존 유지
            INDEX_MAP = {"0001": ("kospi", "코스피"), "1001": ("kosdaq", "코스닥")}
            self._pending_entity, self._pending_friendly = INDEX_MAP.get(code, (f"index_{code}", code))
            return await self.async_step_add_index_confirm()

        return self.async_show_form(
            step_id="add_index",
            data_schema=vol.Schema({
                vol.Required("code"): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=[
                        {"value": "0001", "label": "코스피 (0001) → sensor.kis_kospi"},
                        {"value": "1001", "label": "코스닥 (1001) → sensor.kis_kosdaq"},
                    ], mode="list")
                ),
            }),
        )

    async def async_step_add_index_confirm(self, user_input=None):
        """지수 추가 2단계: 표시 이름 확인·수정"""
        if user_input is not None:
            friendly = user_input.get("friendly_name", "").strip() or self._pending_friendly
            self._indexes.append({
                "code":          self._pending_code,
                "entity":        self._pending_entity,
                "friendly_name": friendly,
            })
            return await self.async_step_menu()

        return self.async_show_form(
            step_id="add_index_confirm",
            data_schema=vol.Schema({
                vol.Optional("friendly_name", default=self._pending_friendly): str,
            }),
            description_placeholders={
                "code":   self._pending_code,
                "sensor": f"sensor.kis_{self._pending_entity}",
            },
        )

    async def async_step_interval(self, user_input=None):
        """업데이트 간격 조정"""
        if user_input is not None:
            self._throttle = user_input[CONF_THROTTLE_SEC]
            self._poll     = user_input[CONF_INDEX_POLL]
            self._investor_poll = user_input[CONF_INVESTOR_POLL]  # v1.8.0
            self._ma_poll  = user_input[CONF_MA_POLL]  # v1.5.0
            self._overseas_poll = user_input.get(CONF_OVERSEAS_POLL, self._overseas_poll)  # v1.5.0(2026-12)
            return await self.async_step_menu()

        return self.async_show_form(
            step_id="interval",
            data_schema=vol.Schema({
                vol.Optional(CONF_THROTTLE_SEC, default=int(self._throttle)):
                    selector.NumberSelector(selector.NumberSelectorConfig(
                        min=MIN_THROTTLE_SEC, max=MAX_THROTTLE_SEC, step=1, mode="slider")),
                vol.Optional(CONF_INDEX_POLL, default=int(self._poll)):
                    selector.NumberSelector(selector.NumberSelectorConfig(
                        min=MIN_INDEX_POLL, max=MAX_INDEX_POLL, step=5, mode="slider")),
                # v1.8.0: 수급(기관 순매수) polling 간격
                vol.Optional(CONF_INVESTOR_POLL, default=int(self._investor_poll)):
                    selector.NumberSelector(selector.NumberSelectorConfig(
                        min=MIN_INVESTOR_POLL, max=MAX_INVESTOR_POLL, step=10, mode="slider")),
                # v1.5.0: 이동평균(MA) 재계산 간격
                vol.Optional(CONF_MA_POLL, default=int(self._ma_poll)):
                    selector.NumberSelector(selector.NumberSelectorConfig(
                        min=MIN_MA_POLL, max=MAX_MA_POLL, step=60, mode="slider")),
                # v1.5.0(2026-12): 해외 시세 조회 간격 (해외장 열려 있을 때, 닫히면 10분 간격)
                vol.Optional(CONF_OVERSEAS_POLL, default=int(self._overseas_poll)):
                    selector.NumberSelector(selector.NumberSelectorConfig(
                        min=MIN_OVERSEAS_POLL, max=MAX_OVERSEAS_POLL, step=5, mode="slider")),
            }),
        )

    async def async_step_remove(self, user_input=None):
        """종목/지수/MA 삭제: 체크박스로 복수 선택 후 즉시 저장"""
        all_items = (
            [{"value": f"stock:{s['code']}:{s['entity']}", "label": f"{s.get('friendly_name', s['entity'])} (sensor.kis_{s['entity']})"} for s in self._stocks] +
            [{"value": f"index:{i['code']}:{i['entity']}", "label": f"{i.get('friendly_name', i['entity'])} (sensor.kis_{i['entity']})"} for i in self._indexes] +
            [{"value": f"ma:{m['entity']}", "label": f"{m.get('friendly_name', m['entity'])} (sensor.kis_{m['entity']})"} for m in self._mas] +  # v1.5.0
            [{"value": f"overseas:{o['entity']}", "label": f"{o.get('friendly_name', o['entity'])} (sensor.kis_{o['entity']})"} for o in self._overseas]  # v1.5.0(2026-12)
        )
        if not all_items:
            return await self.async_step_menu()

        if user_input is not None:
            to_remove = user_input.get("items", [])
            self._stocks  = [s for s in self._stocks  if f"stock:{s['code']}:{s['entity']}" not in to_remove]
            self._indexes = [i for i in self._indexes if f"index:{i['code']}:{i['entity']}" not in to_remove]
            self._mas     = [m for m in self._mas     if f"ma:{m['entity']}" not in to_remove]  # v1.5.0
            self._overseas = [o for o in self._overseas if f"overseas:{o['entity']}" not in to_remove]  # v1.5.0(2026-12)
            # 삭제 즉시 저장 → __init__.py의 _async_update_listener가 entity registry 정리
            return self._save()

        return self.async_show_form(
            step_id="remove",
            data_schema=vol.Schema({
                vol.Optional("items", default=[]): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=all_items,
                        multiple=True,
                        mode="list",
                    )
                ),
            }),
        )
