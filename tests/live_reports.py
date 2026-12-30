"""Opt-in Yahoo smoke run. Writes only to ignored local exports. No external AI."""

from pathlib import Path
import logging
from io import BytesIO
from time import sleep

import pandas as pd
from openpyxl import load_workbook
from pypdf import PdfReader

from equitylens.analytics.evidence import assemble
from equitylens.analytics import technical, valuation, peers
from equitylens.analytics.statements import normalize
from equitylens.data import provider, statements, news
from equitylens.data.disclosures import issuer_history
from equitylens.reports.common import prepare, filename
from equitylens.reports.workbook import workbook, SHEETS
from equitylens.reports.pdf import pdf


def observed(symbol):
    data = provider.snapshot(symbol)
    book = normalize(statements.fetch(data, "yearly"),data.info,data.daily)
    return data,book


def verify(r, folder):
    xlsx, report = workbook(r), pdf(r)
    book = load_workbook(BytesIO(xlsx))
    assert book.sheetnames == SHEETS and not book._external_links
    assert r["symbol"] in book.active["I2"].value
    pages = PdfReader(BytesIO(report)).pages
    texts = [page.extract_text() for page in pages]
    assert all(r["symbol"] in page and len(page)>120 for page in texts)
    if r["quote"]:
        price = r["quote"]["price"]
        assert abs(book.active["C8"].value-price) < .001
        assert f"₹{price:,.2f}" in texts[0]
    if r["annual"].get("Revenue") is not None:
        revenue = r["annual"]["Revenue"]
        assert f"{revenue:,.2f}" in "".join(texts)
        if r["book"].industrial:
            cached = load_workbook(BytesIO(xlsx),data_only=True)
            assert abs(cached.active["S8"].value - revenue) < .0001
    folder.mkdir(exist_ok=True, parents=True)
    for ext, content in [("xlsx",xlsx),("pdf",report)]:
        (folder/filename(r, ext)).write_bytes(content)
    print(r["symbol"], r["fy"],r["unit"], len(pages),"pages",len(book.worksheets[0]._charts),
          "charts",r["book"].sector, "model", bool(r["model"]), "peers",len(r["peers"]),flush=True)


def main():
    logging.disable(logging.WARNING)
    index, issue = provider.benchmark()
    if issue == provider.LIMIT:
        print("Provider limit reached")
        return
    for code in ("TCS","RELIANCE","INFY","HDFCBANK","SWIGGY"):
        symbol=code+".NS"
        data, b=observed(symbol)
        if provider.LIMIT in data.warnings:
            print("Provider limit reached")
            break
        name=data.info.get("longName")
        if not name:
            print(symbol,"no verified name",flush=True)
            continue
        prices=technical.indicators(data.daily)
        holdings=issuer_history(symbol,name)
        feed=news.feed(symbol,name)
        events=news.events(data,news.calendar(symbol)[0])
        matched={}
        if code=="TCS" and b.dates:
            sleep(2)
            w,other=observed("WIPRO.NS")
            day=b.dates[-1]
            if not peers.comparable(b,other,day,data.info.get("industry"),w.info.get("industry")):
                matched[w.symbol]=peers.metrics(other,day)
        args=(data,b,prices,holdings,"TCS issuer filings" if len(holdings) else "",feed,events,matched)
        base=assemble(*args,benchmark=index)
        verify(prepare(base),Path("exports/samples"))
        if code=="TCS":
            from equitylens.reports.model import model_base
            params,_=model_base(base)
            if params and None not in params.values():
                test=params | dict(wacc=11,terminal=4,cash=0,assets=0)
                result=valuation.dcf(**test)
                print("Hypothetical Python valuation",round(result["price"],6),flush=True)
                r=assemble(*args,inputs=test,benchmark=index)
                verify(prepare(r,label="HYPOTHETICAL TEST ONLY · Assumptions are illustrative"),
                       Path("exports/hypothetical"))
        sleep(3)


if __name__=="__main__":
    main()
