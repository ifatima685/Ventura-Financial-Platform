# VENTURA — Know Before You Invest

A vintage-inspired financial analysis web app built with Streamlit, Python and SQLite.

## Run on Windows (quick start)

1. Install Python 3.11 or newer from https://www.python.org/downloads/
   - During installation, tick **Add Python to PATH**.
2. Extract this ZIP into a folder, for example `Desktop\VENTURA`.
3. Open that folder in File Explorer.
4. Click the address bar, type `cmd`, and press Enter.
5. Run these commands one at a time:

```bash
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
py -m streamlit run app.py
```

6. Your browser should open the website at `http://localhost:8501`.
   If it does not, copy that address into Chrome.

## Run on macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```

## What is included

- Welcome page and portfolio dashboard
- Investment profile builder and yearly cash-flow forecast
- NPV, IRR, simple payback and profitability index
- What-if scenario laboratory
- Saved investment comparison
- SQLite local database (`ventura.db`, created automatically)
- Excel and CSV exports

## Important modelling assumptions

- Initial investment occurs at Year 0.
- Annual net cash flows occur at the end of each year.
- Discount rate is annual.
- NPV is the primary value-creation measure.
- IRR is calculated numerically and may be unavailable for cash-flow patterns with no meaningful real solution.
- Payback uses undiscounted net cash flows.
- PI is the present value of positive future net cash flows divided by initial investment plus the present value of later negative net cash flows.
- The what-if expense shock is a simplified percentage reduction applied to positive annual net cash flow.
- The prototype does not currently model tax, debt financing, working capital or terminal value in detail, matching the limitations stated in the project report.

This is an educational decision-support tool, not a guarantee of investment performance or financial advice.
