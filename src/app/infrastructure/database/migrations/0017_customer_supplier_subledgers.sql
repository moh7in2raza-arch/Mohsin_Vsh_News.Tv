CREATE TABLE customers (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code       TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL DEFAULT '',
    email      TEXT NOT NULL DEFAULT '',
    is_active  BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE suppliers (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code       TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL DEFAULT '',
    email      TEXT NOT NULL DEFAULT '',
    is_active  BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE voucher_headers
    ADD COLUMN customer_id BIGINT REFERENCES customers(id),
    ADD COLUMN supplier_id BIGINT REFERENCES suppliers(id);

INSERT INTO customers (code, name)
SELECT 'LEGACY-C-' || MIN(id)::TEXT, MIN(BTRIM(party_name))
FROM voucher_headers
WHERE voucher_type = 'Sales' AND BTRIM(party_name) <> ''
GROUP BY LOWER(BTRIM(party_name));

UPDATE voucher_headers h
SET customer_id = c.id
FROM customers c
WHERE h.voucher_type = 'Sales'
  AND h.customer_id IS NULL
  AND LOWER(BTRIM(h.party_name)) = LOWER(c.name)
  AND c.code LIKE 'LEGACY-C-%';

INSERT INTO suppliers (code, name)
SELECT 'LEGACY-S-' || MIN(id)::TEXT, MIN(BTRIM(party_name))
FROM voucher_headers
WHERE voucher_type = 'Purchase' AND BTRIM(party_name) <> ''
GROUP BY LOWER(BTRIM(party_name));

UPDATE voucher_headers h
SET supplier_id = s.id
FROM suppliers s
WHERE h.voucher_type = 'Purchase'
  AND h.supplier_id IS NULL
  AND LOWER(BTRIM(h.party_name)) = LOWER(s.name)
  AND s.code LIKE 'LEGACY-S-%';

CREATE INDEX voucher_headers_customer_date_idx
    ON voucher_headers (customer_id, voucher_date);
CREATE INDEX voucher_headers_supplier_date_idx
    ON voucher_headers (supplier_id, voucher_date);
