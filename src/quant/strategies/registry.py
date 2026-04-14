from __future__ import annotations

from quant.strategies.bonus_adjustment import BonusAdjustmentStrategy
from quant.strategies.lock_in_expiry import LockInExpiryStrategy
from quant.strategies.pre_book_closure import PreBookClosureStrategy
from quant.strategies.rights_dislocation import RightsDislocationStrategy


def _strategies():
    return {
        "bonus-adjustment": BonusAdjustmentStrategy(),
        "lock-in-expiry": LockInExpiryStrategy(),
        "pre-book-closure": PreBookClosureStrategy(),
        "rights-dislocation": RightsDislocationStrategy(),
    }


def get_strategy(strategy_id: str):
    strategies = _strategies()
    if strategy_id not in strategies:
        raise KeyError(strategy_id)
    return strategies[strategy_id]


def list_strategies(*, return_map: bool = False):
    strategies = _strategies()
    if return_map:
        return strategies
    return list(strategies)
