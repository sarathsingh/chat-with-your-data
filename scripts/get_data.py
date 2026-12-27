"""Downloads the source data and saves it unchanged as one compact file.

Needs openpyxl. You only need this to recreate data/transactions.parquet.
Source: Chen, D. (2012). Online Retail II. UCI Machine Learning Repository. CC BY 4.0.
https://doi.org/10.24432/C5CG6D
"""

import io
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
OUT = Path(__file__).parent.parent / "data" / "transactions.parquet"


def main() -> None:
    with urllib.request.urlopen(URL, timeout=300) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    text = {"Invoice": str, "StockCode": str, "Description": str}
    sheets = pd.read_excel(archive.open(archive.namelist()[0]), sheet_name=None, dtype=text)
    rows = pd.concat([sheet.assign(source_file=name) for name, sheet in sheets.items()])
    rows = rows.rename(
        columns={
            "Invoice": "invoice",
            "StockCode": "stock_code",
            "Description": "description",
            "Quantity": "quantity",
            "InvoiceDate": "invoice_date",
            "Price": "price",
            "Customer ID": "customer_id",
            "Country": "country",
        }
    )
    rows["customer_id"] = rows["customer_id"].astype("Int64")
    rows.to_parquet(OUT, index=False, compression="zstd")
    print(f"Saved {len(rows):,} rows to {OUT}")


if __name__ == "__main__":
    main()
