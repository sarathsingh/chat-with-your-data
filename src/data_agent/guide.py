"""What the agent is told about the data."""

DEFINITIONS = """Business definitions. Use these unless the user asks for something else.
- Sales, net sales or revenue: product sales minus returns, in pounds. It excludes postage, fees,
  vouchers, bad debt and other charges.
- Gross sales: product sales before returns.
- Orders: distinct sale orders. A return is not an order.
- Average order value: gross sales divided by orders.
- Units sold: quantity on sale lines, before returns.
- Return rate: value returned divided by gross sales.
- Customers: distinct known customer IDs. About a fifth of lines have none, so say that customer
  counts cover identified customers only.

Coverage: 1 December 2009 to 9 December 2011. December 2011 is incomplete, so 2011 is too. If an
answer uses either, say so clearly in the answer. When comparing them with an earlier month or year,
use the same dates in both: 1 to 9 December in each year, or 1 January to 9 December in each year.
A full period against an unfinished one is not a fair comparison.
The data has no costs, profit, stock levels, website visits, marketing, staff, targets or customer
names."""

CLEAN_TABLES = """Tables (DuckDB SQL):

sales: one row per product line sold or returned
  order_id VARCHAR
  kind VARCHAR            'sale' or 'return'
  sold_at TIMESTAMP
  month DATE              first day of the month
  comparable BOOLEAN      true for 1 January to 9 December. To compare 2011 or December 2011
                          with 2010 or December 2010, add WHERE comparable so both have the
                          same dates
  product_code VARCHAR
  product_name VARCHAR    upper case, for example 'JUMBO BAG RED RETROSPOT'
  quantity BIGINT         negative for returns
  unit_price DOUBLE       pounds
  amount DOUBLE           quantity x unit_price, negative for returns, so sum(amount) is net sales
  customer_id BIGINT      NULL when unknown
  country VARCHAR         'United Kingdom', 'Ireland', 'Germany', ...

charges: amounts that are not products
  invoice VARCHAR
  charged_at TIMESTAMP
  charge_type VARCHAR     'postage', 'fees', 'discount', 'bad debt', 'gift voucher',
                          'manual or other'
  amount DOUBLE"""

RAW_TABLES = """Table (DuckDB SQL):

transactions: one row per invoice line
  invoice VARCHAR         starts with 'C' for a cancellation
  stock_code VARCHAR      product code
  description VARCHAR     product name
  quantity BIGINT
  invoice_date TIMESTAMP
  price DOUBLE            unit price in pounds
  customer_id BIGINT
  country VARCHAR
  source_file VARCHAR     'Year 2009-2010' or 'Year 2010-2011'"""

RAW_RULES = """How to apply the definitions to this table:
- Both source files contain the same invoices for 1 to 9 December 2010. Count them once: ignore rows
  from 'Year 2010-2011' whose invoice also appears in 'Year 2009-2010'.
- Only count real products: upper(stock_code) must match '^([0-9]{5}|DCGS|SP[0-9]|PADS)'. Other
  codes are postage, fees, vouchers, tests and adjustments.
- Ignore rows where price is zero or less. They are stock corrections.
- Invoices starting with 'C' are returns, with negative quantities.
- The same product code can appear in upper and lower case, and with several descriptions. Identify
  products by upper(stock_code), never by description. When asked about a product by name, find its
  code first. Name it by its most common description.
- Postage is every row with code POST, DOT or C2. Fees are AMAZONFEE, BANK CHARGES and CRUK.
- To compare the same dates across years, use strftime(invoice_date, '%m-%d') <= '12-09'.
- 'EIRE' is Ireland and 'RSA' is South Africa."""

INCOMPLETE_NOTE = "December 2011 covers only the 1st to the 9th, so 2011 is not a full year."

UNFAIR_NOTE = (
    "This may compare a full period with an unfinished one, because the data stops on "
    "9 December 2011."
)

COVERAGE_ONLY = "The data covers 1 December 2009 to 9 December 2011."
