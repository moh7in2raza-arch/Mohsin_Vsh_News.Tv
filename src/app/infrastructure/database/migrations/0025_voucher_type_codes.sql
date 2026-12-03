ALTER TABLE voucher_headers
    ALTER COLUMN voucher_type SET DEFAULT 'RV';

ALTER TABLE voucher_headers
    DROP CONSTRAINT IF EXISTS voucher_type_valid;

ALTER TABLE voucher_headers
    ADD CONSTRAINT voucher_type_valid
    CHECK (voucher_type IN (
        'RV','PV','JV','CV',
        'Receipt','Payment','Journal','Contra',
        'Sales','Purchase'
    ));

UPDATE voucher_headers SET voucher_type = 'RV' WHERE voucher_type = 'Receipt';
UPDATE voucher_headers SET voucher_type = 'PV' WHERE voucher_type = 'Payment';
UPDATE voucher_headers SET voucher_type = 'JV' WHERE voucher_type = 'Journal';
UPDATE voucher_headers SET voucher_type = 'CV' WHERE voucher_type = 'Contra';

CREATE SEQUENCE IF NOT EXISTS voucher_no_rv_seq;
CREATE SEQUENCE IF NOT EXISTS voucher_no_pv_seq;
CREATE SEQUENCE IF NOT EXISTS voucher_no_jv_seq;
CREATE SEQUENCE IF NOT EXISTS voucher_no_cv_seq;
