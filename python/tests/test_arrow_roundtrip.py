"""Gap 0008: Arrow bridge timestamps are ns; the store is scale 8 and exact."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from tantra import _tantra
from tantra.bar import Bar as StoreBar
from tantra.coverage import CoverageRecord, CoverageStatus, DateInterval
from tantra.data import bars_to_arrow, ticks_to_arrow
from tantra.instrument import InstrumentId
from tantra.store import ParquetBarStore
from tantra.types import ConversionError

# 2024-01-15T04:00:00Z with a sub-microsecond component.
_NS = 1_705_291_200_123_456_789
_TS_ISO = "2024-01-15T04:00:00.123456789Z"


def _compiled_inst():
    from tantra.paper import _compiled_instrument

    return _compiled_instrument(InstrumentId("RELIANCE", "NSE"))


def test_bars_export_nanosecond_utc_timestamp():
    bar = _tantra.Bar(_compiled_inst(), "10", "11", "9", "10.5", "100", _TS_ISO)
    table = bars_to_arrow([bar]).read_all()
    assert table.schema.field("ts").type == pa.timestamp("ns", tz="UTC")
    assert table.column("ts")[0].value == _NS
    assert table.schema.field("close").type == pa.decimal128(38, 8)


def test_ticks_export_nanosecond_utc_timestamps():
    tick = _tantra.Tick.ltp(_compiled_inst(), "10", "5", _TS_ISO, _TS_ISO)
    table = ticks_to_arrow([tick]).read_all()
    for col in ("exchange_ts", "receive_ts"):
        assert table.schema.field(col).type == pa.timestamp("ns", tz="UTC")
        assert table.column(col)[0].value == _NS


def test_bars_export_rejects_nine_fractional_digits():
    bar = _tantra.Bar(_compiled_inst(), "10.123456789", "11", "9", "10", "100", _TS_ISO)
    with pytest.raises(ConversionError):
        bars_to_arrow([bar])


def _record(day: int) -> CoverageRecord:
    d = dt.date(2024, 1, day)
    return CoverageRecord(
        exchange="NSE",
        symbol="RELIANCE",
        timeframe="1D",
        interval=DateInterval(d, d + dt.timedelta(days=1)),
        status=CoverageStatus.FINAL,
        source="test",
    )


def _store_bar(ts: int, close: str, volume: str = "100") -> StoreBar:
    c = Decimal(close)
    return StoreBar(
        instrument_id=InstrumentId("RELIANCE", "NSE"),
        ts=ts,
        open=c,
        high=c,
        low=c,
        close=c,
        volume=Decimal(volume),
    )


def test_store_writes_scale_8_and_round_trips(tmp_path):
    store = ParquetBarStore(tmp_path)
    ts = 1_705_276_800 * 1_000_000_000
    store.append(_record(15), [_store_bar(ts, "2450.12345678")])
    files = list(tmp_path.rglob("*.parquet"))
    assert len(files) == 1
    assert pq.read_schema(files[0]).field("close").type == pa.decimal128(38, 8)
    got = store.read(
        InstrumentId("RELIANCE", "NSE"),
        "1D",
        DateInterval(dt.date(2024, 1, 15), dt.date(2024, 1, 16)),
    )
    assert [b.close for b in got] == [Decimal("2450.12345678")]


def test_store_rejects_nine_fractional_digits(tmp_path):
    store = ParquetBarStore(tmp_path)
    ts = 1_705_276_800 * 1_000_000_000
    with pytest.raises(ConversionError, match="open"):
        store.append(_record(15), [_store_bar(ts, "1.123456789")])
    assert not list(tmp_path.rglob("*.parquet"))


def test_store_still_reads_old_scale_10_files(tmp_path):
    store = ParquetBarStore(tmp_path)
    inst = InstrumentId("RELIANCE", "NSE")
    ts = 1_705_276_800 * 1_000_000_000
    path = store._file_path(inst, "1D", 2024)
    path.parent.mkdir(parents=True, exist_ok=True)
    d = pa.decimal128(38, 10)
    table = pa.table(
        {
            "ts": pa.array([ts], pa.int64()),
            "open": pa.array([Decimal("1.1234567891")], d),
            "high": pa.array([Decimal("1.1234567891")], d),
            "low": pa.array([Decimal("1.1234567891")], d),
            "close": pa.array([Decimal("1.1234567891")], d),
            "volume": pa.array([Decimal(5)], d),
        }
    )
    pq.write_table(table, path)
    got = store.read(
        inst, "1D", DateInterval(dt.date(2024, 1, 15), dt.date(2024, 1, 16))
    )
    assert [b.close for b in got] == [Decimal("1.1234567891")]
