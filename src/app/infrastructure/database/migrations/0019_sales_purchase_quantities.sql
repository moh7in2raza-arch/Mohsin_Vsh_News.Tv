ALTER TABLE voucher_lines
    ADD COLUMN quantity NUMERIC(18, 4),
    ADD COLUMN rate NUMERIC(18, 4),
    ADD COLUMN line_amount NUMERIC(18, 2) NOT NULL DEFAULT 0,
    ADD CONSTRAINT voucher_lines_quantity_rate_pair
        CHECK ((quantity IS NULL) = (rate IS NULL)),
    ADD CONSTRAINT voucher_lines_quantity_positive
        CHECK (quantity IS NULL OR quantity > 0),
    ADD CONSTRAINT voucher_lines_rate_nonnegative
        CHECK (rate IS NULL OR rate >= 0),
    ADD CONSTRAINT voucher_lines_amount_nonnegative
        CHECK (line_amount >= 0);

ALTER TABLE journal_lines
    ADD COLUMN quantity NUMERIC(18, 4),
    ADD COLUMN rate NUMERIC(18, 4),
    ADD COLUMN line_amount NUMERIC(18, 2) NOT NULL DEFAULT 0,
    ADD CONSTRAINT journal_lines_quantity_rate_pair
        CHECK ((quantity IS NULL) = (rate IS NULL)),
    ADD CONSTRAINT journal_lines_quantity_positive
        CHECK (quantity IS NULL OR quantity > 0),
    ADD CONSTRAINT journal_lines_rate_nonnegative
        CHECK (rate IS NULL OR rate >= 0),
    ADD CONSTRAINT journal_lines_amount_nonnegative
        CHECK (line_amount >= 0);
