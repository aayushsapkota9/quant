from __future__ import annotations

from quant.strategies.bonus_adjustment import BonusAdjustmentStrategy
from quant.strategies.lock_in_expiry import LockInExpiryStrategy
from quant.strategies.pre_book_closure import PreBookClosureStrategy
from quant.strategies.rights_dislocation import RightsDislocationStrategy


def _strategies(**kwargs):
    return {
        "bonus-adjustment": BonusAdjustmentStrategy(**kwargs),
        "lock-in-expiry": LockInExpiryStrategy(**kwargs),
        "pre-book-closure": PreBookClosureStrategy(**kwargs),
        "rights-dislocation": RightsDislocationStrategy(**kwargs),
    }


def get_strategy(strategy_id: str, **kwargs):
    strategies = _strategies(**kwargs)
    if strategy_id not in strategies:
        raise KeyError(strategy_id)
    return strategies[strategy_id]


def list_strategies(*, return_map: bool = False, **kwargs):
    strategies = _strategies(**kwargs)
    if return_map:
        return strategies
    return list(strategies)
