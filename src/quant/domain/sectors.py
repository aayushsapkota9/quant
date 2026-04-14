from __future__ import annotations

import re


_SECTOR_MAP = {
    "BANKING": "BANKING",
    "BANKING SUBINDEX": "BANKING",
    "COMMERCIAL BANK": "BANKING",
    "DEVELOPMENT BANK": "DEVELOPMENT BANK",
    "DEVELOPMENT BANK INDEX": "DEVELOPMENT BANK",
    "FINANCE": "FINANCE",
    "FINANCE INDEX": "FINANCE",
    "HOTELS AND TOURISM": "HOTEL & TOURISM",
    "HOTEL TOURISM": "HOTEL & TOURISM",
    "HOTEL AND TOURISM": "HOTEL & TOURISM",
    "HYDRO": "HYDRO",
    "HYDROPOWER": "HYDRO",
    "HYDRO POWER": "HYDRO",
    "HYDROPOWER INDEX": "HYDRO",
    "INVESTMENT": "INVESTMENT",
    "LIFE INSURANCE": "LIFE INSURANCE",
    "MANUFACTURING AND PROCESSING": "MANUFACTURING AND PROCESSING",
    "MICROFINANCE": "MICROFINANCE",
    "MICROFINANCE INDEX": "MICROFINANCE",
    "MUTUAL FUND": "MUTUAL FUND",
    "NON LIFE INSURANCE": "NON-LIFE INSURANCE",
    "NON-LIFE INSURANCE": "NON-LIFE INSURANCE",
    "OTHERS": "OTHERS",
    "OTHERS INDEX": "OTHERS",
    "TRADING": "TRADING",
    "TRADING INDEX": "TRADING",
}


def canonicalize_sector(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = re.sub(r"[^A-Z0-9]+", " ", value.upper()).strip()
    if not normalized:
        return None
    return _SECTOR_MAP.get(normalized, normalized)
