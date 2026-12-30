# EquityLens AI

**Akshit Kumar** · Equity research and market intelligence for Indian listed companies

EquityLens AI brings financial statements, market performance, valuation and research commentary into a Streamlit workspace. It keeps reported figures, calculated indicators and scenario assumptions separate so an analyst can trace a result back to its inputs.

## Research workflow

- Search NSE and BSE listings and explore price, volume, momentum and benchmark performance.
- Compare annual and quarterly results, margins, cash conversion, ownership disclosures and news sentiment.
- Review financial health and risk screens, model discounted cash flow and compare eligible peers.
- Ask questions using local analysis or opt into Groq commentary in a private session.
- Generate a PDF research report and a five-sheet Excel dashboard on demand from the same snapshot.

Python handles the financial calculations. Pandas and NumPy support analysis, Plotly powers the charts, and OpenPyXL and ReportLab generate the downloads.

## Run locally

Use Python 3.12 or newer in a virtual environment. From the project root, run the following commands in that environment.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

A clean checkout opens an offline demonstration at [localhost:8501](http://localhost:8501). It supports company selection and navigation without distributing provider data. See the [deployment guide](DEPLOYMENT_GUIDE.md) for private research settings and public demo restrictions.

## Test offline

```sh
python -m pip install pytest==9.2.0 pypdf==7.4.2
python -m pytest -q
```

Tests cover financial formulas, missing evidence, sector restrictions, source matching, assistant safeguards, navigation and report generation. The optional live checks are excluded from the default suite.

## Research limits

See the [financial methodology](FINANCIAL_METHODOLOGY.md) for definitions, coverage, sources and report controls. Data can be delayed, incomplete or restated. Verify findings against issuer disclosures. This project is for educational research and does not provide investment advice.
