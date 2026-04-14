from __future__ import annotations

from datetime import date

from quant.domain.models import DailyBar, SectorBar, Symbol
from quant.rotation import SectorRotationService


def make_sector_bar(sector: str, trade_date: date, close: float) -> SectorBar:
    return SectorBar(
        trade_date=trade_date,
        sector=sector,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=1_000_000,
    )


def make_daily_bar(symbol: str, trade_date: date, close: float, sector: str | None = None) -> DailyBar:
    metadata = {"sector": sector} if sector else {}
    return DailyBar(
        trade_date=trade_date,
        symbol=symbol,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=100_000,
        metadata=metadata,
    )


def test_sector_rotation_service_ranks_sectors_and_top_stocks() -> None:
    service = SectorRotationService()
    as_of = date(2026, 4, 15)

    snapshot = service.build_snapshot(
        as_of=as_of,
        sector_bars=[
            make_sector_bar("BANKING", date(2026, 4, 10), 100),
            make_sector_bar("BANKING", date(2026, 4, 11), 102),
            make_sector_bar("BANKING", date(2026, 4, 14), 103),
            make_sector_bar("BANKING", date(2026, 4, 15), 106),
            make_sector_bar("HYDRO", date(2026, 4, 10), 100),
            make_sector_bar("HYDRO", date(2026, 4, 11), 104),
            make_sector_bar("HYDRO", date(2026, 4, 14), 109),
            make_sector_bar("HYDRO", date(2026, 4, 15), 115),
            make_sector_bar("FINANCE", date(2026, 4, 10), 100),
            make_sector_bar("FINANCE", date(2026, 4, 11), 99),
            make_sector_bar("FINANCE", date(2026, 4, 14), 98),
            make_sector_bar("FINANCE", date(2026, 4, 15), 97),
        ],
        daily_bars=[
            make_daily_bar("NABIL", date(2026, 4, 10), 500),
            make_daily_bar("NABIL", date(2026, 4, 11), 505),
            make_daily_bar("NABIL", date(2026, 4, 14), 507),
            make_daily_bar("NABIL", date(2026, 4, 15), 515),
            make_daily_bar("SBI", date(2026, 4, 10), 300),
            make_daily_bar("SBI", date(2026, 4, 11), 301),
            make_daily_bar("SBI", date(2026, 4, 14), 302),
            make_daily_bar("SBI", date(2026, 4, 15), 304),
            make_daily_bar("UMHL", date(2026, 4, 10), 250),
            make_daily_bar("UMHL", date(2026, 4, 11), 260),
            make_daily_bar("UMHL", date(2026, 4, 14), 272),
            make_daily_bar("UMHL", date(2026, 4, 15), 285),
            make_daily_bar("CHDC", date(2026, 4, 10), 400),
            make_daily_bar("CHDC", date(2026, 4, 11), 408),
            make_daily_bar("CHDC", date(2026, 4, 14), 420),
            make_daily_bar("CHDC", date(2026, 4, 15), 430),
            make_daily_bar("GUFL", date(2026, 4, 10), 200),
            make_daily_bar("GUFL", date(2026, 4, 11), 198),
            make_daily_bar("GUFL", date(2026, 4, 14), 194),
            make_daily_bar("GUFL", date(2026, 4, 15), 190),
        ],
        symbols=[
            Symbol(symbol="NABIL", name="Nabil Bank", sector="BANKING"),
            Symbol(symbol="SBI", name="Nepal SBI Bank", sector="BANKING"),
            Symbol(symbol="UMHL", name="United Modi", sector="HYDRO"),
            Symbol(symbol="CHDC", name="Chilime", sector="HYDRO"),
            Symbol(symbol="GUFL", name="Guheshwori Finance", sector="FINANCE"),
        ],
        short_window=2,
        medium_window=4,
        top_sectors=2,
        top_stocks=2,
    )

    assert [sector.sector for sector in snapshot.leading_sectors] == ["HYDRO", "BANKING"]
    assert snapshot.leading_sectors[0].leadership_label == "LEADING"
    assert snapshot.leading_sectors[0].short_return_pct > snapshot.leading_sectors[1].short_return_pct
    assert [stock.symbol for stock in snapshot.stock_leaders["HYDRO"]] == ["UMHL", "CHDC"]
    assert snapshot.stock_leaders["HYDRO"][0].return_score > snapshot.stock_leaders["HYDRO"][1].return_score


def test_sector_rotation_service_falls_back_to_daily_bar_sector_metadata() -> None:
    service = SectorRotationService()
    as_of = date(2026, 4, 15)

    snapshot = service.build_snapshot(
        as_of=as_of,
        sector_bars=[
            make_sector_bar("HYDRO", date(2026, 4, 14), 110),
            make_sector_bar("HYDRO", date(2026, 4, 15), 120),
        ],
        daily_bars=[
            make_daily_bar("UMHL", date(2026, 4, 14), 250, sector="HYDRO"),
            make_daily_bar("UMHL", date(2026, 4, 15), 275, sector="HYDRO"),
        ],
        symbols=[],
        short_window=2,
        medium_window=2,
        top_sectors=1,
        top_stocks=1,
    )

    assert snapshot.leading_sectors[0].sector == "HYDRO"
    assert [stock.symbol for stock in snapshot.stock_leaders["HYDRO"]] == ["UMHL"]
