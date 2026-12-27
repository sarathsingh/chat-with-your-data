-- The clean data layer. Business rules live here, so every question uses the same ones.

-- The two source files both contain 1 to 9 December 2010. Keep one copy of those invoices.
CREATE TEMP TABLE one_copy AS
SELECT * FROM read_parquet($path) AS t
WHERE NOT (
    t.source_file = 'Year 2010-2011'
    AND t.invoice IN (
        SELECT invoice FROM read_parquet($path) WHERE source_file = 'Year 2009-2010'
    )
);

-- Real products have a five-digit code or belong to these ranges. Everything else is a charge,
-- a gift voucher, a test or an adjustment.
CREATE TEMP TABLE labelled AS
SELECT
    *,
    upper(stock_code) AS code,
    regexp_matches(upper(stock_code), '^([0-9]{5}|DCGS|SP[0-9]|PADS)') AS is_product
FROM one_copy;

-- Descriptions vary for the same code, so use the most common one.
CREATE TEMP TABLE names AS
SELECT code, mode(trim(description)) AS product_name
FROM labelled
WHERE is_product AND price > 0 AND description IS NOT NULL
GROUP BY code;

CREATE TABLE sales AS
SELECT
    invoice AS order_id,
    CASE WHEN invoice LIKE 'C%' THEN 'return' ELSE 'sale' END AS kind,
    invoice_date AS sold_at,
    CAST(date_trunc('month', invoice_date) AS DATE) AS month,
    -- True on dates that exist in both 2010 and 2011, because the data stops on 9 December 2011.
    strftime(invoice_date, '%m-%d') <= '12-09' AS comparable,
    code AS product_code,
    product_name,
    quantity,
    price AS unit_price,
    CAST(round(quantity * price, 2) AS DOUBLE) AS amount,
    customer_id,
    CASE country WHEN 'EIRE' THEN 'Ireland' WHEN 'RSA' THEN 'South Africa' ELSE country END
        AS country
FROM labelled
JOIN names USING (code)
-- Zero-price rows are stock corrections and giveaways, not sales.
WHERE is_product AND price > 0;

CREATE TABLE charges AS
SELECT
    invoice,
    invoice_date AS charged_at,
    CASE
        WHEN code IN ('POST', 'DOT', 'C2') THEN 'postage'
        WHEN code IN ('AMAZONFEE', 'BANK CHARGES', 'CRUK') THEN 'fees'
        WHEN code = 'D' THEN 'discount'
        WHEN code = 'B' THEN 'bad debt'
        WHEN code LIKE 'GIFT%' THEN 'gift voucher'
        ELSE 'manual or other'
    END AS charge_type,
    CAST(round(quantity * price, 2) AS DOUBLE) AS amount
FROM labelled
WHERE NOT is_product AND price <> 0 AND code NOT LIKE 'TEST%';
