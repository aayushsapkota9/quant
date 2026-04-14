from __future__ import annotations

from datetime import UTC, date, datetime

from quant.ingestion.api_parsers import (
    parse_company_site_notice_listing_html,
    parse_nepalipaisa_agms_json,
    parse_nepalipaisa_announcements_json,
    parse_nepalipaisa_companies_json,
    parse_nepalipaisa_dividend_rights_json,
    parse_nepalipaisa_index_history_json,
    parse_nepalipaisa_today_share_price_json,
    parse_sharehub_news_rss,
)
from quant.ingestion.html_parsers import (
    parse_sharesansar_company_profile_html,
    parse_sharesansar_company_refs_from_today_share_price_html,
    parse_sharesansar_investment_html,
    parse_nrb_notices_html,
    parse_sebon_notices_html,
    parse_sharesansar_book_closure_detail_html,
    parse_sharesansar_book_closure_listing_html,
    parse_sharesansar_today_share_price_html,
)


SHARESANSAR_PRICE_HTML = """
<div id="todayshareprice_data">
  <h5>As of : <span class="text-org">2026-04-13</span></h5>
  <table id="headFixed" class="table">
    <thead>
      <tr>
        <th>S.No</th><th>Symbol</th><th>Conf.</th><th>Open</th><th>High</th><th>Low</th>
        <th>Close</th><th>LTP</th><th>Close - LTP</th><th>Close - LTP %</th><th>VWAP</th>
        <th>Vol</th><th>Prev. Close</th><th>Turnover</th><th>Trans.</th><th>Diff</th>
        <th>Range</th><th>Diff %</th><th>Range %</th><th>VWAP %</th><th>120 Days</th>
        <th>180 Days</th><th>52 Weeks High</th><th>52 Weeks Low</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td>1</td><td><a href="https://www.sharesansar.com/company/adbl">ADBL</a></td><td>42.77</td>
        <td>317.00</td><td>318.00</td><td>313.10</td><td>315.30</td><td>315.30</td>
        <td>0.00</td><td>0.00</td><td>315.36</td><td>60,185.00</td><td>316.50</td>
        <td>18,980,234.60</td><td>204</td><td>-1.20</td><td>4.90</td><td>-0.38</td>
        <td>1.56</td><td>0.02</td><td>310.00</td><td>300.00</td><td>340.00</td><td>250.00</td>
      </tr>
    </tbody>
  </table>
</div>
"""


SHARESANSAR_BOOK_CLOSURE_LISTING_HTML = """
<div class="newslist">
  <div class="featured-news-list margin-bottom-15">
    <div class="col-md-10 col-sm-10 col-xs-12">
      <a href="https://www.sharesansar.com/newsdetail/united-modi-hydropower-limited-unveils-book-closure-date-for-its-736842-dividend-calls-agm-on-baishakh-27-2026-04-06"
         title="United Modi Hydropower Limited Unveils Book Closure Date for its 7.36842% Dividend; Calls AGM on Baishakh 27">
        <h4 class="featured-news-title">United Modi Hydropower Limited Unveils Book Closure Date for its 7.36842% Dividend; Calls AGM on Baishakh 27</h4>
      </a>
      <p><span class="text-org">Monday, April 6, 2026</span></p>
    </div>
  </div>
</div>
"""


SHARESANSAR_BOOK_CLOSURE_DETAIL_HTML = """
<html>
  <head>
    <title>United Modi Hydropower Limited Unveils Book Closure Date for its 7.36842% Dividend; Calls AGM on Baishakh 27 - || ShareSansar ||</title>
    <script>
      var cmpjson = [{"symbol":"UMHL","companyname":"United Modi Hydropower Limited"}];
    </script>
  </head>
  <body>
    <div class="news-title">United Modi Hydropower Limited Unveils Book Closure Date for its 7.36842% Dividend; Calls AGM on Baishakh 27</div>
    <div class="news-tags">
      <a class="tags">AGM/Special AGM</a>
      <a class="tags">Book Closure</a>
    </div>
    <div class="news-detail">
      <p><strong>United Modi Hydropower Limited (UMHL)</strong> has called its AGM on 27th Baisakh, 2083.</p>
      <p>Among the other agendas, the AGM will endorse a 7.36842% dividend for the fiscal year 2081/82.</p>
      <p>The book closure date is on Baishakh 04. Therefore, the shareholders who maintained before that day are entitled to dividend payout.</p>
    </div>
    <a href="https://www.sharesansar.com/company/umhl">Company</a>
  </body>
</html>
"""

SHARESANSAR_INVESTMENT_HTML = """
<div class="indices-block">
  <h5>As of 2026-04-13</h5>
  <table>
    <tbody>
      <tr><td>Banking SubIndex</td><td>1,481.50</td><td>1,481.50</td><td>1,467.11</td><td>1,468.90</td><td>467,775,997.80</td><td>-7.03</td><td>-0.47</td><td>1,576.33</td><td>1,289.59</td></tr>
      <tr><td>HydroPower Index</td><td>4,022.14</td><td>4,059.35</td><td>4,008.11</td><td>4,042.84</td><td>5,253,792,019.70</td><td>26.67</td><td>0.66</td><td>4,104.11</td><td>3,118.72</td></tr>
    </tbody>
  </table>
</div>
"""

SHARESANSAR_INVESTMENT_HTML_LIVE_SHAPE = """
<div class="indices-block">
  <h5>As of <span class="text-org">2026-04-13</span></h5>
  <table>
    <tbody>
      <tr><td>Banking SubIndex</td><td>1,481.50</td><td>1,481.50</td><td>1,467.11</td><td>1,468.90</td><td>467,775,997.80</td><td>-7.03</td><td>-0.47</td><td>1,576.33</td><td>1,289.59</td></tr>
    </tbody>
  </table>
</div>
"""

SHARESANSAR_COMPANY_PROFILE_HTML = """
<html>
  <body>
    <h1>Nabil Bank Limited ( NABIL )</h1>
    <div>#### Symbol: NABIL</div>
    <div>#### Sector: Commercial Bank</div>
    <div>#### Share Registrar: Nabil Investment Banking Limited</div>
    <div>Symbol NABIL</div>
    <div>Name Nabil Bank Limited</div>
    <div>Sector Commercial Bank</div>
    <div>Website Link https://www.nabilbank.com</div>
  </body>
</html>
"""


NRB_NOTICES_HTML = """
<div class="card-bt-section">
  <ul class="arrowed-list arrowed-list--border">
    <li>
      <div>
        <span class="text-primary">
          <a href="https://www.nrb.org.np/red/a-report-on-the-status-of-real-estate-market-in-nepal/" target="_blank">A Report on the Status of Real Estate Market in Nepal</a>
        </span>
      </div>
      <div class="font-size-xs">
        <span class="mr-3 text-muted">April 13, 2026</span>
      </div>
    </li>
  </ul>
</div>
"""


SEBON_NOTICES_HTML = """
<table class="table">
  <tbody>
    <tr>
      <td>GMW2026 Speech Competition extended</td>
      <td>2026-03-19</td>
      <td><a href="https://www.sebon.gov.np/uploads/2026/03/19/example.pdf" target="_blank">English</a></td>
    </tr>
  </tbody>
</table>
"""

NEPALIPAISA_TODAY_SHARE_PRICE_JSON = """
{"statusCode":200,"message":"Success","result":{"stocks":[
  {
    "stockSymbol":"ADBL",
    "companyName":"Agricultural Development Bank Limited",
    "noOfTransactions":204,
    "maxPrice":318.0,
    "minPrice":313.1,
    "openingPrice":317.0,
    "closingPrice":315.3,
    "amount":18980234.6,
    "previousClosing":316.5,
    "differenceRs":-1.2,
    "percentChange":-0.38,
    "volume":60185,
    "asOfDate":"2026-04-13T15:00:00",
    "asOfDateString":"Mon, 13 Apr 2026 | 03:00:00 PM",
    "tradeDate":"2026-04-13"
  }
]}}
"""

NEPALIPAISA_COMPANIES_JSON = """
{"statusCode":200,"message":"Success","result":[
  {
    "companyId":11,
    "companyName":"Everest Bank Limited",
    "stockSymbol":"EBL",
    "sectorName":"Commercial Bank"
  },
  {
    "companyId":569,
    "companyName":"Rastriya Banijya Bank Limited",
    "stockSymbol":"RBB",
    "sectorName":"Commercial Bank"
  }
]}
"""

NEPALIPAISA_INDEX_HISTORY_JSON = """
{"statusCode":200,"message":"Success","result":[
  {
    "indexName":"Banking",
    "indexValue":1468.9,
    "percentChange":-0.47,
    "difference":-7.03,
    "turnover":452949716.5,
    "tradeDate":"2026-04-13T00:00:00",
    "tradeDateString":"2026-04-13"
  },
  {
    "indexName":"Banking",
    "indexValue":1475.94,
    "percentChange":-0.74,
    "difference":-11.05,
    "turnover":711897018.3,
    "tradeDate":"2026-04-10T00:00:00",
    "tradeDateString":"2026-04-10"
  }
]}
"""

NEPALIPAISA_ANNOUNCEMENTS_JSON = """
{"statusCode":200,"message":"Success","result":{"data":[
  {
    "circularId":75719,
    "companyName":"Rastriya Banijya Bank Limited",
    "stockSymbol":"RBB",
    "title":"Rastriya Banijya Bank Limited has published a notice regarding the new interest rate for deposit and loan products and it's effective from 1st Baisakh 2082",
    "summary":"<p>Rastriya Banijya Bank Limited has published a notice regarding the new interest rate for deposit and loan products and it's effective from 1st Baisakh 2082</p>",
    "body":"<p>Rastriya Banijya Bank Limited has published a notice regarding the new interest rate for deposit and loan products and it's effective from 1st Baisakh 2082</p>",
    "source":"Company",
    "dateAD":"2026-04-13"
  }
]}}
"""

NEPALIPAISA_DIVIDEND_RIGHTS_JSON = """
{"statusCode":200,"message":"Success","result":{"data":[
  {
    "companyName":"Himalayan Power Partner Ltd.",
    "stockSymbol":"HPPL",
    "bonus":null,
    "cash":null,
    "totalDividend":null,
    "bookClosureDateAD":null,
    "bookClosureDateBS":null,
    "fiscalYearAD":"2025/2026",
    "fiscalYearBS":"2082/2083",
    "rightShare":"1:0.5",
    "rightBookCloseDateAD":"2026-03-24",
    "rightBookCloseDateBS":"2082-12-10"
  },
  {
    "companyName":"Forward Microfinance Laghubitta Bittiya Sanstha Limited",
    "stockSymbol":"FOWAD",
    "bonus":10.0,
    "cash":5.0,
    "totalDividend":15.0,
    "bookClosureDateAD":"2026-04-20",
    "bookClosureDateBS":"2083-01-07",
    "fiscalYearAD":"2025/2026",
    "fiscalYearBS":"2082/2083",
    "rightShare":null,
    "rightBookCloseDateAD":"",
    "rightBookCloseDateBS":""
  }
]}}
"""

NEPALIPAISA_AGMS_JSON = """
{"statusCode":200,"message":"Success","result":{"data":[
  {
    "agmId":5471,
    "companyName":"United Modi Hydropower Ltd.",
    "stockSymbol":"UMHL",
    "fiscalYearAD":"2024/2025",
    "fiscalYearBS":"2081/2082",
    "agmName":"12th",
    "agenda":"Cash Dividend, Bonus Share, Book Closure and Miscellaneous.",
    "venueTime":"Kalimati Banquet, Kathmandu",
    "agmDateAD":"2026-05-10",
    "agmDateBS":"2083-01-27",
    "bookCloseDateAD":"2026-04-17",
    "bookCloseDateBS":"2083-01-04"
  }
]}}
"""

SHAREHUB_NEWS_RSS = """
<rss version="2.0">
  <channel>
    <title>LATEST NEWS: Share Hub</title>
    <item>
      <title>Citizens Bank Launches Digital Month Festival with Special Discounts</title>
      <link>https://sharehubnepal.com/news/citizens-bank-launches-digital-month-festival?utm_source=rss</link>
      <description>Citizens Bank launches a new campaign.</description>
      <pubDate>Tue, 14 Apr 2026 08:59:10 GMT</pubDate>
      <author>Corporate Nepal</author>
    </item>
    <item>
      <title>Truck Seized in Sindhupalchowk Carrying Over NPR 8.6 Million in Grocery Items</title>
      <link>https://sharehubnepal.com/news/truck-seized-sindhupalchowk?utm_source=rss</link>
      <description>Non-market local news item.</description>
      <pubDate>Tue, 14 Apr 2026 08:47:10 GMT</pubDate>
      <author>Corporate Nepal</author>
    </item>
  </channel>
</rss>
"""

COMPANY_SITE_HTML = """
<html>
  <body>
    <nav>
      <a href="/investor-relations/dividend-notice">Dividend Notice for FY 2082/83</a>
      <a href="/announcements/book-closure">Book Closure Notice</a>
      <a href="/about/team">Management Team</a>
    </nav>
  </body>
</html>
"""


def test_parse_sharesansar_today_share_price_html_returns_daily_bars() -> None:
    bars = parse_sharesansar_today_share_price_html(SHARESANSAR_PRICE_HTML)

    assert len(bars) == 1
    assert bars[0].symbol == "ADBL"
    assert bars[0].trade_date == date(2026, 4, 13)
    assert bars[0].close == 315.30
    assert bars[0].metadata["prev_close"] == 316.50


def test_parse_sharesansar_today_share_price_html_returns_company_refs() -> None:
    refs = parse_sharesansar_company_refs_from_today_share_price_html(SHARESANSAR_PRICE_HTML)

    assert len(refs) == 1
    assert refs[0].symbol == "ADBL"
    assert refs[0].url.endswith("/company/adbl")


def test_parse_sharesansar_book_closure_listing_html_returns_article_refs() -> None:
    refs = parse_sharesansar_book_closure_listing_html(SHARESANSAR_BOOK_CLOSURE_LISTING_HTML)

    assert len(refs) == 1
    assert refs[0].published_date == date(2026, 4, 6)
    assert "united-modi" in refs[0].url


def test_parse_sharesansar_book_closure_detail_html_extracts_event() -> None:
    event = parse_sharesansar_book_closure_detail_html(
        SHARESANSAR_BOOK_CLOSURE_DETAIL_HTML,
        url="https://www.sharesansar.com/newsdetail/united-modi-hydropower-limited-unveils-book-closure-date-for-its-736842-dividend-calls-agm-on-baishakh-27-2026-04-06",
    )

    assert event.symbol == "UMHL"
    assert event.event_type == "BOOK_CLOSURE"
    assert event.announced_date == date(2026, 4, 6)
    assert round(event.value or 0, 5) == 7.36842
    assert event.metadata["raw_record_date_text"] == "Baishakh 04"


def test_parse_sharesansar_investment_html_extracts_sector_bars() -> None:
    bars = parse_sharesansar_investment_html(SHARESANSAR_INVESTMENT_HTML)

    assert len(bars) == 2
    assert bars[0].trade_date == date(2026, 4, 13)
    assert bars[0].sector == "BANKING"
    assert bars[1].sector == "HYDRO"
    assert bars[1].close == 4042.84


def test_parse_sharesansar_investment_html_accepts_live_page_date_markup() -> None:
    bars = parse_sharesansar_investment_html(SHARESANSAR_INVESTMENT_HTML_LIVE_SHAPE)

    assert len(bars) == 1
    assert bars[0].trade_date == date(2026, 4, 13)
    assert bars[0].sector == "BANKING"


def test_parse_sharesansar_company_profile_html_extracts_symbol() -> None:
    symbol = parse_sharesansar_company_profile_html(
        SHARESANSAR_COMPANY_PROFILE_HTML,
        url="https://www.sharesansar.com/company/nabil",
    )

    assert symbol.symbol == "NABIL"
    assert symbol.name == "Nabil Bank Limited"
    assert symbol.sector == "BANKING"
    assert symbol.metadata["website"] == "https://www.nabilbank.com"


def test_parse_official_notice_html_returns_notice_items() -> None:
    nrb_items = parse_nrb_notices_html(NRB_NOTICES_HTML)
    sebon_items = parse_sebon_notices_html(SEBON_NOTICES_HTML)

    assert len(nrb_items) == 1
    assert nrb_items[0].source == "NRB"
    assert nrb_items[0].title == "A Report on the Status of Real Estate Market in Nepal"
    assert len(sebon_items) == 1
    assert sebon_items[0].source == "SEBON"
    assert sebon_items[0].url.endswith("example.pdf")


def test_parse_nepalipaisa_today_share_price_json_returns_daily_bars() -> None:
    bars = parse_nepalipaisa_today_share_price_json(NEPALIPAISA_TODAY_SHARE_PRICE_JSON)

    assert len(bars) == 1
    assert bars[0].symbol == "ADBL"
    assert bars[0].trade_date == date(2026, 4, 13)
    assert bars[0].close == 315.30
    assert bars[0].metadata["source"] == "nepalipaisa_today_share_price"


def test_parse_nepalipaisa_companies_json_returns_symbols() -> None:
    symbols = parse_nepalipaisa_companies_json(NEPALIPAISA_COMPANIES_JSON)

    assert len(symbols) == 2
    assert symbols[0].symbol == "EBL"
    assert symbols[0].sector == "BANKING"
    assert symbols[0].metadata["source"] == "nepalipaisa_companies"


def test_parse_nepalipaisa_index_history_json_returns_sector_bars() -> None:
    bars = parse_nepalipaisa_index_history_json(NEPALIPAISA_INDEX_HISTORY_JSON)

    assert len(bars) == 2
    assert bars[0].sector == "BANKING"
    assert bars[0].trade_date == date(2026, 4, 13)
    assert bars[0].close == 1468.9
    assert bars[0].metadata["derived_ohlc"] is True


def test_parse_nepalipaisa_announcements_json_returns_notice_items() -> None:
    notices = parse_nepalipaisa_announcements_json(NEPALIPAISA_ANNOUNCEMENTS_JSON)

    assert len(notices) == 1
    assert notices[0].source == "NEPALI_PAISA"
    assert notices[0].title.startswith("Rastriya Banijya Bank Limited")
    assert notices[0].metadata["symbol"] == "RBB"


def test_parse_nepalipaisa_dividend_and_agm_json_return_corporate_events() -> None:
    dividend_events = parse_nepalipaisa_dividend_rights_json(NEPALIPAISA_DIVIDEND_RIGHTS_JSON)
    agm_events = parse_nepalipaisa_agms_json(NEPALIPAISA_AGMS_JSON)

    assert any(event.event_type == "RIGHTS_OPEN" and event.symbol == "HPPL" for event in dividend_events)
    assert any(event.event_type == "BOOK_CLOSURE" and event.symbol == "FOWAD" for event in dividend_events)
    assert agm_events[0].symbol == "UMHL"
    assert agm_events[0].record_date == date(2026, 4, 17)


def test_parse_sharehub_news_rss_filters_for_market_relevant_items() -> None:
    notices = parse_sharehub_news_rss(SHAREHUB_NEWS_RSS)

    assert len(notices) == 1
    assert notices[0].source == "SHAREHUB"
    assert "Citizens Bank" in notices[0].title


def test_parse_company_site_notice_listing_html_extracts_notice_like_links() -> None:
    notices = parse_company_site_notice_listing_html(
        COMPANY_SITE_HTML,
        url="https://www.nabilbank.com",
        symbol="NABIL",
        published_at=datetime(2026, 4, 14, tzinfo=UTC),
    )

    assert len(notices) == 2
    assert notices[0].source == "COMPANY_SITE"
    assert notices[0].metadata["symbol"] == "NABIL"
    assert notices[0].url.startswith("https://www.nabilbank.com/")
