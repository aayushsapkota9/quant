from __future__ import annotations

from datetime import date

from quant.ingestion.html_parsers import (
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


def test_parse_sharesansar_today_share_price_html_returns_daily_bars() -> None:
    bars = parse_sharesansar_today_share_price_html(SHARESANSAR_PRICE_HTML)

    assert len(bars) == 1
    assert bars[0].symbol == "ADBL"
    assert bars[0].trade_date == date(2026, 4, 13)
    assert bars[0].close == 315.30
    assert bars[0].metadata["prev_close"] == 316.50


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


def test_parse_official_notice_html_returns_notice_items() -> None:
    nrb_items = parse_nrb_notices_html(NRB_NOTICES_HTML)
    sebon_items = parse_sebon_notices_html(SEBON_NOTICES_HTML)

    assert len(nrb_items) == 1
    assert nrb_items[0].source == "NRB"
    assert nrb_items[0].title == "A Report on the Status of Real Estate Market in Nepal"
    assert len(sebon_items) == 1
    assert sebon_items[0].source == "SEBON"
    assert sebon_items[0].url.endswith("example.pdf")
