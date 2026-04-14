from __future__ import annotations

from collections import defaultdict
from datetime import date
from statistics import mean
from typing import Iterable

from quant.domain.models import DailyBar, SectorBar, SectorProfile, Symbol
from quant.domain.sectors import canonicalize_sector
from quant.storage.db import Database


class SectorProfileService:
    def build_profiles(
        self,
        *,
        as_of: date,
        sector_bars: Iterable[SectorBar],
        daily_bars: Iterable[DailyBar],
        symbols: Iterable[Symbol],
    ) -> list[SectorProfile]:
        symbol_sector_map: dict[str, str] = {}
        for symbol in symbols:
            if symbol.sector:
                symbol_sector_map[symbol.symbol.upper()] = canonicalize_sector(symbol.sector) or symbol.sector.upper()
        grouped_sector_bars: dict[str, list[SectorBar]] = defaultdict(list)
        for bar in sector_bars:
            if bar.trade_date <= as_of:
                grouped_sector_bars[(canonicalize_sector(bar.sector) or bar.sector.upper())].append(bar)
        grouped_daily_bars: dict[str, list[DailyBar]] = defaultdict(list)
        for bar in daily_bars:
            if bar.trade_date > as_of:
                continue
            sector = symbol_sector_map.get(bar.symbol.upper()) or canonicalize_sector(str(bar.metadata.get("sector") or ""))
            if sector:
                grouped_daily_bars[sector].append(bar)

        avg_volumes = {
            sector: mean(bar.volume for bar in rows[-20:]) if rows else 0.0
            for sector, rows in grouped_sector_bars.items()
        }
        max_avg_volume = max(avg_volumes.values(), default=1.0) or 1.0

        profiles: list[SectorProfile] = []
        for sector in sorted(set(grouped_sector_bars) | set(grouped_daily_bars)):
            sector_rows = sorted(grouped_sector_bars.get(sector, []), key=lambda row: row.trade_date)
            stock_rows = sorted(grouped_daily_bars.get(sector, []), key=lambda row: (row.trade_date, row.symbol))
            returns = _daily_returns(sector_rows)
            volatility_score = round(mean(abs(value) for value in returns), 6) if returns else 0.0
            turnover_score = round(avg_volumes.get(sector, 0.0) / max_avg_volume, 6)
            gap_score = round(max((sector_rows[-1].close / sector_rows[0].close) - 1, 0.0), 6) if len(sector_rows) >= 2 else 0.0
            holding_decay_score = round(mean(_daily_returns(stock_rows)), 6) if len(stock_rows) >= 2 else 0.0
            entry_shift = 2 if volatility_score >= 0.01 else 0
            holding_bias = 1 if gap_score > 0.03 else 0
            profiles.append(
                SectorProfile(
                    as_of=as_of,
                    sector=sector,
                    volatility_score=volatility_score,
                    turnover_score=turnover_score,
                    gap_score=gap_score,
                    holding_decay_score=holding_decay_score,
                    entry_window_shift_days=entry_shift,
                    holding_period_bias_days=holding_bias,
                    metadata={
                        "sample_size": len(sector_rows),
                        "symbol_observations": len(stock_rows),
                    },
                )
            )
        return profiles


class SectorProfileResolver:
    def __init__(self, db: Database, *, as_of: date | None = None) -> None:
        profiles = db.list_sector_profiles(as_of=as_of)
        self._profiles = {
            (canonicalize_sector(profile.sector) or profile.sector.upper()): profile
            for profile in profiles
        }

    def profile_for_sector(self, sector: str | None) -> SectorProfile | None:
        if not sector:
            return None
        return self._profiles.get(canonicalize_sector(sector) or sector.upper())

    def entry_window_shift_days(self, sector: str | None) -> int:
        profile = self.profile_for_sector(sector)
        return profile.entry_window_shift_days if profile else 0

    def holding_period_bias_days(self, sector: str | None) -> int:
        profile = self.profile_for_sector(sector)
        return profile.holding_period_bias_days if profile else 0


def _daily_returns(rows: list[SectorBar] | list[DailyBar]) -> list[float]:
    if len(rows) < 2:
        return []
    returns: list[float] = []
    previous_close = rows[0].close
    for row in rows[1:]:
        if previous_close:
            returns.append((row.close / previous_close) - 1)
        previous_close = row.close
    return returns
