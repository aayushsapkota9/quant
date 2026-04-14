from __future__ import annotations

from quant.domain.costs import NepseCostModel


def test_commission_uses_tiered_nepse_rates() -> None:
    model = NepseCostModel()

    assert model.broker_rate(40_000) == 0.0040
    assert model.broker_rate(100_000) == 0.0037
    assert model.broker_rate(1_000_000) == 0.0034
    assert model.broker_rate(7_000_000) == 0.0030
    assert model.broker_rate(25_000_000) == 0.0027
    assert model.broker_rate(60_000_000) == 0.0024


def test_round_trip_profit_applies_fees_and_short_term_cgt() -> None:
    model = NepseCostModel()

    result = model.round_trip(
        buy_amount=100_000,
        sell_amount=104_000,
        holding_days=30,
    )

    assert result.gross_profit == 4_000
    assert round(result.buy_cost, 2) == 410.00
    assert round(result.sell_cost, 2) == 425.40
    assert round(result.capital_gains_tax, 2) == 300.00
    assert round(result.net_profit, 2) == 2_864.60
