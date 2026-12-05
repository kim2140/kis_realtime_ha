# v1.5.0
# [버전 히스토리 - 내림차순]
#   v1.5.0 (2026-12-06): 해외 시세 Sensor(KisOverseasSensor) 추가
#   v1.4.0: MA Sensor 정식 릴리즈
#   v1.11.0(개발번호): 수급 필드 investor_ 접두사 통일
#   v1.0.0: 최초 작성
#
# v1.0.0
# KIS 실시간 주식 시세 Sensor Entity
# ─────────────────────────────────────────────────────────────────────────────
# [개요]
# KisRealtimeCoordinator에서 수신한 데이터를 HA sensor로 노출하는 파일.
# - 종목: sensor.kis_{종목코드} (단위: KRW)  예) sensor.kis_005930
# - 지수: sensor.kis_{entity}  (단위: pt)    예) sensor.kis_kospi
#
# [v1.7.0] options 우선 병합으로 종목/지수 읽기 버그 수정
# [v1.7.3] unique_id 제거, has_entity_name=False로 entity_id 고정
# [v1.7.4] unique_id 복구 + entity_id 고정 동시 해결
#   ★ 문제: v1.7.3에서 unique_id 제거 시 HA UI에서 entity 설정 불가 경고 발생
#   ★ 해결: unique_id는 유지하되, suggested_object_id로 entity_id를 종목코드로 고정
#     - unique_id = "kis_{code}" → HA가 entity 추적 가능 (UI 설정 정상)
#     - suggested_object_id = "kis_{code}" → registry 최초 등록 시 entity_id 고정
#     - self.entity_id 직접 지정 → 이미 등록된 entity도 강제 고정
#     - _attr_has_entity_name = False → friendly_name 기반 변환 차단
# [v1.8.0] 종목별 기관/외국인/개인 순매수(수급) 속성 추가
#   coordinator.py의 _run_investor_poll이 institution_buy/foreign_buy_qty/individual_buy/
#   investor_date를 기존 데이터에 병합해서 넘겨주므로, 여기서는 그 값을 속성으로 노출만 하면 됨.
# [v1.9.0] 지수(코스피/코스닥) 시장 전체 기관/외국인/개인 순매수 속성 추가
#   KIS API에는 시장 전체 기준 수급 TR_ID가 확인이 안 돼서, coordinator.py에서
#   pykrx로 대신 조회한 값을 KisIndexSensor에도 동일한 패턴으로 노출.
# [v1.10.0] 종목 Sensor 속성 순서 정리 (수급 관련 항목을 한 블록으로 모음)
#   기존에는 foreign_rate/foreign_buy가 위쪽에, institution_buy 등 나머지 수급
#   항목은 vwap 뒤(아래쪽)에 떨어져 있어서 HA 앱에서 보면 관련 항목이 여기저기
#   흩어져 보이는 문제가 있었음 → foreign_buy 바로 다음에 나머지 수급 항목을
#   전부 붙여서 하나의 블록으로 보이도록 순서만 재배치 (값 계산 로직은 그대로)
# [v1.11.0] 수급 필드명을 investor_ 접두사로 통일
#   ★ 문제: institution_buy/foreign_buy_qty/individual_buy 이름이 서로 통일이 안 돼있고,
#     (foreign_buy_qty만 "qty"가 붙어있었음) 게다가 기존 foreign_buy(현재가 API 값)랑
#     이름이 비슷해서 서로 다른 API에서 온 다른 값이라는 걸 알아채기 어려웠음
#   ★ 해결: institution_buy → investor_institution_buy / foreign_buy_qty → investor_foreign_buy /
#     individual_buy → investor_individual_buy 로 리네임. investor_ 접두사가 붙은 건 전부
#     투자자매매동향(inquire-investor) API에서 온 값이라는 걸 이름만 보고 알 수 있게 함.
#     (참고: 전부 "수량" 기준이며 금액이 아님)
# [v1.5.0] 이동평균선(MA) Sensor 신규 (KisMovingAverageSensor)
#   coordinator.py의 _run_ma_poll()이 계산한 SMA 값을 노출. 기존 종목/지수 Sensor와
#   같은 register_callback 패턴을 그대로 재사용 - entity_id는 sensor.kis_{code}_ma{기간}
#   형태(예: sensor.kis_069500_ma20).
# [v1.4.0] 정식 릴리즈 확정 (버전 번호 정리만, 코드 변경 없음)
# [v1.5.0 (2026-12-06)] 해외 시세 Sensor (KisOverseasSensor) 신규
#   해외주식은 sensor.kis_{티커 소문자} (예: sensor.kis_nvda, 단위=거래소 통화 USD 등),
#   해외지수/환율/금은 sensor.kis_{코드 정리값} (예: .DJI → sensor.kis_dji).
#   속성 이름(change/change_rate/sign/prev_close)을 국내 센서와 똑같이 맞춰서, SmallTV 화면과
#   기존 자동화가 국내/해외 구분 없이 같은 방식으로 읽을 수 있게 함.
# ─────────────────────────────────────────────────────────────────────────────

from __future__ import annotations
from datetime import datetime
import logging

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    DOMAIN, CONF_STOCKS, CONF_INDEXES, CONF_MAS,
    CONF_OVERSEAS, OVERSEAS_EXCHANGES, OVERSEAS_CHART_DIVS,  # v1.5.0(2026-12)
)
from .coordinator import KisRealtimeCoordinator

log = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Config Entry에서 sensor 엔티티 생성.
    v1.7.0: entry.options 우선 병합 (종목은 options_flow에서 options에 저장됨)
    """
    coordinator: KisRealtimeCoordinator = hass.data[DOMAIN][entry.entry_id]

    cfg = {**entry.data, **entry.options}

    entities = []

    for stock in cfg.get(CONF_STOCKS, []):
        entities.append(
            KisStockSensor(
                coordinator,
                stock["code"],
                stock["entity"],
                stock.get("friendly_name", ""),
            )
        )

    for index in cfg.get(CONF_INDEXES, []):
        entities.append(
            KisIndexSensor(
                coordinator,
                index["code"],
                index["entity"],
                index.get("friendly_name", ""),
            )
        )

    # v1.5.0: 이동평균선(MA) 센서
    for ma in cfg.get(CONF_MAS, []):
        entities.append(
            KisMovingAverageSensor(
                coordinator,
                ma["code"],
                ma["market_type"],
                ma["period"],
                ma["entity"],
                ma.get("friendly_name", ""),
            )
        )

    # v1.5.0(2026-12): 해외 시세 센서
    for item in cfg.get(CONF_OVERSEAS, []):
        entities.append(
            KisOverseasSensor(
                coordinator,
                item["kind"],
                item["market"],
                item["code"],
                item["entity"],
                item.get("friendly_name", ""),
            )
        )

    if entities:
        log.info(
            f"sensor 생성: {len(entities)}개 "
            f"(종목 {len(cfg.get(CONF_STOCKS,[]))}개 / 지수 {len(cfg.get(CONF_INDEXES,[]))}개 / "
            f"MA {len(cfg.get(CONF_MAS,[]))}개 / 해외 {len(cfg.get(CONF_OVERSEAS,[]))}개)"
        )
    else:
        log.warning("생성할 sensor가 없습니다. 종목/지수를 먼저 추가해주세요.")

    async_add_entities(entities, update_before_add=True)


class KisStockSensor(SensorEntity):
    """KIS 종목 실시간 시세 Sensor (ETF / 개별주)"""

    _attr_state_class                = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "KRW"
    _attr_icon                       = "mdi:chart-line"
    _attr_should_poll                = False
    # friendly_name 기반 entity_id 자동 변환 차단
    _attr_has_entity_name            = False

    def __init__(
        self,
        coordinator: KisRealtimeCoordinator,
        code: str,
        entity_name: str,
        friendly_name: str = "",
    ):
        self._coordinator = coordinator
        self._code        = code
        self._entity_name = entity_name
        self._data: dict  = {}

        # unique_id 유지 → HA UI에서 entity 설정 가능
        self._attr_unique_id = f"kis_{code}"

        # suggested_object_id → registry 최초 등록 시 entity_id를 kis_{code}로 고정
        self._attr_suggested_object_id = f"kis_{code}"

        # entity_id 직접 지정 → 이미 등록된 entity도 강제 고정
        self.entity_id = f"sensor.kis_{code}"

        # 표시 이름: friendly_name 우선, 없으면 종목코드
        self._attr_name = friendly_name if friendly_name else f"[KIS] {code}"

    async def async_added_to_hass(self):
        """HA에 등록될 때 coordinator 콜백 연결"""
        self._coordinator.register_callback(self._entity_name, self._on_data)
        if self._entity_name in self._coordinator.data:
            self._data = self._coordinator.data[self._entity_name]

    async def async_will_remove_from_hass(self):
        """HA에서 제거될 때 콜백 해제"""
        self._coordinator.unregister_callback(self._entity_name, self._on_data)

    @callback
    def _on_data(self, data: dict):
        """Coordinator에서 데이터 수신 시 HA 상태 갱신"""
        self._data = data
        self.async_write_ha_state()

    @property
    def native_value(self):
        return self._data.get("price")

    @property
    def extra_state_attributes(self):
        if not self._data:
            return {}
        t = self._data.get("time", "")
        time_fmt = f"{t[0:2]}:{t[2:4]}:{t[4:6]}" if len(t) >= 6 else t
        return {
            "symbol":        self._data.get("symbol"),
            "time":          time_fmt,
            "change":        self._data.get("change"),
            "change_rate":   self._data.get("change_rate"),
            "sign":          self._data.get("sign"),
            "open":          self._data.get("open"),
            "high":          self._data.get("high"),
            "low":           self._data.get("low"),
            "ask1":          self._data.get("ask1"),
            "bid1":          self._data.get("bid1"),
            "volume":        self._data.get("volume"),
            "acc_volume":    self._data.get("acc_volume"),
            "acc_amount":    self._data.get("acc_amount"),
            "strength":      self._data.get("strength"),
            "buy_ratio":     self._data.get("buy_ratio"),
            "week52_high":   self._data.get("week52_high", 0),
            "week52_low":    self._data.get("week52_low", 0),
            "per":           self._data.get("per", "0"),
            "pbr":           self._data.get("pbr", "0"),
            "eps":           self._data.get("eps", "0"),
            "bps":           self._data.get("bps", "0"),
            "foreign_rate":  self._data.get("foreign_rate", "0"),
            # ── 수급(외국인/기관/개인) 관련 항목을 한 블록으로 모음 [v1.10.0 정리] ──
            # foreign_buy: 현재가 조회(inquire-price) API에 같이 딸려오는 값 (기존부터 있던 필드)
            # investor_* 4개: 투자자매매동향(inquire-investor) API에서 별도 조회한 값
            # → 소스가 달라서 foreign_buy와 investor_foreign_buy 값이 100% 같지는 않을 수 있음
            # [v1.11.0] institution_buy/foreign_buy_qty/individual_buy → investor_ 접두사로 리네임
            #   (foreign_buy와 이름이 비슷해서 서로 다른 API 값인 게 헷갈린다는 피드백 반영)
            "foreign_buy":                self._data.get("foreign_buy", "0"),
            "investor_institution_buy":   self._data.get("investor_institution_buy", 0),
            "investor_foreign_buy":       self._data.get("investor_foreign_buy", 0),
            "investor_individual_buy":    self._data.get("investor_individual_buy", 0),
            "investor_date":    self._data.get("investor_date", ""),
            # ── 여기까지 수급 블록 ──
            "listed_shares": self._data.get("listed_shares", "0"),
            "market_cap":    self._data.get("market_cap", 0),
            "vol_rate":      self._data.get("vol_rate", "0"),
            "vwap":          self._data.get("vwap", "0"),
            "last_updated":  datetime.now().isoformat(),
        }


class KisIndexSensor(SensorEntity):
    """KIS 지수 Sensor (코스피 / 코스닥)"""

    _attr_state_class                = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "pt"
    _attr_icon                       = "mdi:chart-areaspline"
    _attr_should_poll                = False
    # friendly_name 기반 entity_id 자동 변환 차단
    _attr_has_entity_name            = False

    def __init__(
        self,
        coordinator: KisRealtimeCoordinator,
        code: str,
        entity_name: str,
        friendly_name: str = "",
    ):
        self._coordinator = coordinator
        self._code        = code
        self._entity_name = entity_name
        self._data: dict  = {}

        # unique_id 유지 → HA UI에서 entity 설정 가능
        self._attr_unique_id = f"kis_{entity_name}"

        # suggested_object_id → registry 최초 등록 시 entity_id 고정
        self._attr_suggested_object_id = f"kis_{entity_name}"

        # entity_id 직접 지정 → sensor.kis_kospi / sensor.kis_kosdaq
        self.entity_id = f"sensor.kis_{entity_name}"

        # 표시 이름: friendly_name 우선
        self._attr_name = friendly_name if friendly_name else f"[KIS] {entity_name}"

    async def async_added_to_hass(self):
        """HA에 등록될 때 coordinator 콜백 연결"""
        self._coordinator.register_callback(self._entity_name, self._on_data)
        if self._entity_name in self._coordinator.data:
            self._data = self._coordinator.data[self._entity_name]

    async def async_will_remove_from_hass(self):
        """HA에서 제거될 때 콜백 해제"""
        self._coordinator.unregister_callback(self._entity_name, self._on_data)

    @callback
    def _on_data(self, data: dict):
        """Coordinator에서 데이터 수신 시 HA 상태 갱신"""
        self._data = data
        self.async_write_ha_state()

    @property
    def native_value(self):
        return self._data.get("price")

    @property
    def extra_state_attributes(self):
        if not self._data:
            return {}
        t = self._data.get("time", "")
        time_fmt = f"{t[0:2]}:{t[2:4]}:{t[4:6]}" if len(t) >= 6 else t
        return {
            "symbol":       self._data.get("symbol"),
            "time":         time_fmt,
            "change":       self._data.get("change"),
            "change_rate":  self._data.get("change_rate"),
            "sign":         self._data.get("sign"),
            "open":         self._data.get("open"),
            "high":         self._data.get("high"),
            "low":          self._data.get("low"),
            "acc_volume":   self._data.get("acc_volume"),
            "acc_amount":   self._data.get("acc_amount"),
            # v1.9.0: 시장 전체(코스피/코스닥) 기관/외국인/개인 순매수 - KIS REST/pykrx 기반
            # [v1.11.0] institution_buy/foreign_buy_qty/individual_buy → investor_ 접두사로 리네임
            "investor_institution_buy": self._data.get("investor_institution_buy", 0),
            "investor_foreign_buy":     self._data.get("investor_foreign_buy", 0),
            "investor_individual_buy":  self._data.get("investor_individual_buy", 0),
            "investor_date":            self._data.get("investor_date", ""),
            "last_updated": datetime.now().isoformat(),
        }


class KisMovingAverageSensor(SensorEntity):
    """[v1.5.0 신규] 이동평균선(MA) Sensor - 종목/지수의 실시간 가격과는 별개로,
    사용자가 지정한 기간(예: 10일/30일/200일)의 단순이동평균(SMA)을 노출.
    값은 coordinator._run_ma_poll()이 국내주식기간별시세 API로 받은 일별 종가
    히스토리를 바탕으로 직접 계산해서 채워줌 - KIS/Yahoo 둘 다 이동평균 자체를
    제공하는 API는 없어서(원본 가격만 줌), 계산은 항상 클라이언트(이 통합) 몫."""

    _attr_state_class     = SensorStateClass.MEASUREMENT
    _attr_icon            = "mdi:chart-bell-curve-cumulative"
    _attr_should_poll     = False
    _attr_has_entity_name = False

    def __init__(
        self,
        coordinator: KisRealtimeCoordinator,
        code: str,
        market_type: str,
        period: int,
        entity_name: str,
        friendly_name: str = "",
    ):
        self._coordinator = coordinator
        self._code        = code
        self._market_type = market_type
        self._period      = period
        self._entity_name = entity_name
        self._data: dict  = {}

        self._attr_unique_id           = f"kis_{entity_name}"
        self._attr_suggested_object_id = f"kis_{entity_name}"
        self.entity_id                 = f"sensor.kis_{entity_name}"
        self._attr_name = friendly_name if friendly_name else f"[KIS] {code} {period}일선"
        # 종목은 원화(KRW), 지수는 포인트(pt) - 기존 KisStockSensor/KisIndexSensor와 단위를 맞춤
        self._attr_native_unit_of_measurement = "KRW" if market_type == "stock" else "pt"

    async def async_added_to_hass(self):
        """HA에 등록될 때 coordinator 콜백 연결"""
        self._coordinator.register_callback(self._entity_name, self._on_data)
        if self._entity_name in self._coordinator.data:
            self._data = self._coordinator.data[self._entity_name]

    async def async_will_remove_from_hass(self):
        """HA에서 제거될 때 콜백 해제"""
        self._coordinator.unregister_callback(self._entity_name, self._on_data)

    @callback
    def _on_data(self, data: dict):
        """Coordinator에서 데이터 수신 시 HA 상태 갱신"""
        self._data = data
        self.async_write_ha_state()

    @property
    def native_value(self):
        return self._data.get("price")

    @property
    def extra_state_attributes(self):
        if not self._data:
            return {}
        return {
            "base_code":   self._data.get("base_code", self._code),
            "market_type": self._data.get("market_type", self._market_type),
            "period":      self._data.get("period", self._period),
            # 실제로 평균에 쓰인 일수 - period보다 적으면 아직 데이터가 부족해서
            # 계산이 스킵됐다는 뜻(coordinator 로그에 경고가 남음)
            "data_points": self._data.get("data_points", 0),
            "last_calc":   self._data.get("last_calc", ""),
        }
class KisOverseasSensor(SensorEntity):
    """[v1.5.0 (2026-12) 신규] 해외 시세 Sensor - 해외주식(kind="stock") 또는
    해외지수/환율/금(kind="chart"). 값은 coordinator._run_overseas_poll()이 채워줌.
    등록/콜백 구조는 기존 국내 Sensor와 동일(register_callback 패턴 재사용)."""

    _attr_state_class     = SensorStateClass.MEASUREMENT
    _attr_should_poll     = False
    _attr_has_entity_name = False

    def __init__(
        self,
        coordinator: KisRealtimeCoordinator,
        kind: str,
        market: str,
        code: str,
        entity_name: str,
        friendly_name: str = "",
    ):
        self._coordinator = coordinator
        self._kind        = kind
        self._market      = market
        self._code        = code
        self._entity_name = entity_name
        self._data: dict  = {}

        # 국내 Sensor와 같은 entity_id 고정 방식 (unique_id + suggested_object_id + entity_id)
        self._attr_unique_id           = f"kis_{entity_name}"
        self._attr_suggested_object_id = f"kis_{entity_name}"
        self.entity_id                 = f"sensor.kis_{entity_name}"
        self._attr_name = friendly_name if friendly_name else f"[KIS] {code}"

        if kind == "stock":
            # 거래소별 통화 (NAS/NYS/AMS → USD, HKS → HKD ...)
            self._attr_native_unit_of_measurement = OVERSEAS_EXCHANGES.get(market, ("", "USD"))[1]
            self._attr_icon = "mdi:earth"
        else:
            # 지수=pt, 환율/금=단위 미확정이라 None (잘못된 단위가 통계에 박히는 것 방지)
            self._attr_native_unit_of_measurement = OVERSEAS_CHART_DIVS.get(market, ("", None))[1]
            self._attr_icon = "mdi:chart-areaspline"

    async def async_added_to_hass(self):
        """HA에 등록될 때 coordinator 콜백 연결"""
        self._coordinator.register_callback(self._entity_name, self._on_data)
        if self._entity_name in self._coordinator.data:
            self._data = self._coordinator.data[self._entity_name]

    async def async_will_remove_from_hass(self):
        """HA에서 제거될 때 콜백 해제"""
        self._coordinator.unregister_callback(self._entity_name, self._on_data)

    @callback
    def _on_data(self, data: dict):
        """Coordinator에서 데이터 수신 시 HA 상태 갱신"""
        self._data = data
        self.async_write_ha_state()

    @property
    def native_value(self):
        return self._data.get("price")

    @property
    def extra_state_attributes(self):
        if not self._data:
            return {}
        t = self._data.get("time", "")
        time_fmt = f"{t[0:2]}:{t[2:4]}:{t[4:6]}" if len(t) >= 6 else t
        attrs = {
            "symbol":      self._data.get("symbol", self._code),
            "kind":        self._kind,
            "market":      self._market,
            "time":        time_fmt,          # 이 통합이 마지막으로 받은 시각(KST)
            "change":      self._data.get("change"),
            "change_rate": self._data.get("change_rate"),
            "sign":        self._data.get("sign"),
            "prev_close":  self._data.get("prev_close"),
            "acc_volume":  self._data.get("acc_volume"),
            "market_open": self._data.get("market_open", False),
            "is_overseas": True,
        }
        if self._kind == "stock":
            attrs.update({
                "currency":   self._data.get("currency"),
                "acc_amount": self._data.get("acc_amount"),
                "orderable":  self._data.get("orderable"),
            })
        else:
            attrs.update({
                "name": self._data.get("name", ""),
                "open": self._data.get("open"),
                "high": self._data.get("high"),
                "low":  self._data.get("low"),
            })
        attrs["last_updated"] = datetime.now().isoformat()
        return attrs
