"""Rebuild the offline directory with python -m equitylens.data.refresh_directory.

Only CC0 reference metadata, no quotes or statements. Review the CSV diff before release.
https://huggingface.co/datasets/kjhq/India-Stock-Symbols-and-Metadata
https://www.wikidata.org/wiki/Wikidata:Licensing
"""
import csv
import io
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

REPO = "kjhq/India-Stock-Symbols-and-Metadata"
QUERY = """SELECT ?item ?code ?ticker ?isin ?name WHERE {
 ?item p:P414 ?s . ?s ps:P414 wd:Q638398 ; pq:P249 ?code .
 FILTER NOT EXISTS { ?s pq:P582 ?end }
 OPTIONAL { ?item p:P414 ?n . ?n ps:P414 wd:Q638740; pq:P249 ?ticker . FILTER NOT EXISTS { ?n pq:P582 ?end2 } }
 OPTIONAL { ?item wdt:P946 ?isin }
 OPTIONAL { ?item rdfs:label ?name FILTER(lang(?name)="en") }
}"""
# Supplement individual identifiers from issuer disclosures. The CC0 snapshot
# predates LG India's listing. These are identifiers, never financial observations.
# tcs.com/investor-relations/investor-faqs, HDFC Bank and Swiggy exchange notices,
# Tata Technologies Reg 74(5) certificate, LG India Sep 2026 shareholding pattern.
CODES = {"TCS": ("532540", "INE467B01029"), "HDFCBANK": ("500180", ""),
         "SWIGGY": ("544285", "INE00H001014"), "TATATECH": ("544028", "INE142M01025"),
         "LGEINDIA": ("544576", "INE324D01010")}


def fetch(url):
    request = Request(url, headers={"User-Agent": "EquityLens-AI/1.0 (github.com/aksh1tkumar/EquityLens-AI)"})
    with urlopen(request, timeout=35) as response:
        return response.read(5_000_000).decode("utf-8-sig")


def key(name):
    name = re.sub(r"\b(ltd|limited)\.?$", "", name.casefold())
    return re.sub("[^a-z0-9]", "", name.replace("&", "and"))


def build(rows, wikidata, date):
    directory = {}
    for row in rows:
        ticker = row["ticker"].strip()
        if row["name"].upper().endswith(" TEMP"):
            continue
        if row["market"] not in ("NSE", "BSE") or not re.fullmatch("[A-Z0-9][A-Z0-9&_-]{0,29}", ticker):
            continue
        suffix = "NS" if row["market"] == "NSE" else "BO"
        symbol = ticker + "." + suffix
        name, sector = row["name"].strip(), row["sector"].strip()
        if symbol in directory or not name or any(
                re.search(r"[\x00-\x1f]|^[=+@-]", text) for text in (name, sector)):
            raise ValueError(f"Review unsafe or duplicate record for {symbol}")
        directory[symbol] = [name, sector, "", ""]
    directory.setdefault("LGEINDIA.NS", ["LG Electronics India Limited", "", "", ""])
    codes, isins = defaultdict(set), defaultdict(set)
    for row in wikidata:
        ticker = row.get("ticker", "")
        issuer = directory.get(ticker + ".NS")
        if not issuer or key(issuer[0]) != key(row.get("name", "")):
            continue
        if re.fullmatch(r"\d{6}", row["code"]):
            codes[ticker].add(row["code"])
        if re.fullmatch(r"INE[A-Z0-9]{8}\d", row.get("isin", "")):
            isins[ticker].add(row["isin"])
    for ticker, (code, isin) in CODES.items():
        codes[ticker].add(code)
        if isin:
            isins[ticker].add(isin)
    seen = set()
    for ticker, choices in codes.items():
        if len(choices) != 1:
            continue
        code = next(iter(choices))
        primary = directory[ticker + ".NS"]
        alternate = directory.setdefault(ticker + ".BO", primary.copy())
        if key(primary[0]) != key(alternate[0]) or code in seen:
            raise ValueError(f"Review conflicting BSE mapping for {ticker}")
        seen.add(code)
        alternate[2] = code
        if len(isins[ticker]) == 1:
            primary[3] = alternate[3] = next(iter(isins[ticker]))
    if len(directory) < 4500 or len(seen) < 20:
        raise ValueError("Incomplete source. Keeping previous directory.")
    buf = io.StringIO()
    buf.write(f"# CC0 kjhq {date} | Wikidata and issuer identifiers checked {datetime.now(timezone.utc):%Y-%m-%d}\n")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["symbol", "name", "sector", "bse_code", "isin"])
    for symbol in sorted(directory):
        writer.writerow([symbol, *directory[symbol]])
    return buf.getvalue()


def main():
    meta = json.loads(fetch("https://huggingface.co/api/datasets/" + REPO))
    if "license:cc0-1.0" not in meta["tags"] or not re.fullmatch("[a-f0-9]{40}", meta["sha"]):
        raise ValueError("Check source licence and revision before refreshing.")
    source = fetch(f"https://huggingface.co/datasets/{REPO}/resolve/{meta['sha']}/india.csv")
    url = "https://query.wikidata.org/sparql?" + urlencode({"format": "json", "query": QUERY})
    bindings = json.loads(fetch(url))["results"]["bindings"]
    records = [{k: v["value"] for k, v in row.items()} for row in bindings]
    result = build(csv.DictReader(io.StringIO(source)), records, meta["lastModified"][:10])
    path = Path(__file__).with_name("listings.csv")
    temp = path.with_suffix(".csv.tmp")
    temp.write_text(result, encoding="utf8", newline="")
    temp.replace(path)


if __name__ == "__main__":
    main()
