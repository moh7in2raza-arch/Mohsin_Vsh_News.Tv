DO $$
DECLARE
    series RECORD;
    sequence_name TEXT;
    high_water BIGINT;
    existing_count BIGINT;
BEGIN
    FOR series IN
        SELECT * FROM (VALUES
            ('PV', 'voucher_no_pv_seq'),
            ('RV', 'voucher_no_rv_seq'),
            ('JV', 'voucher_no_jv_seq'),
            ('CV', 'voucher_no_cv_seq')
        ) AS configured(prefix, sequence_name)
    LOOP
        sequence_name := format(
            '%I.%I', current_schema(), series.sequence_name
        );

        IF to_regclass(sequence_name) IS NULL THEN
            EXECUTE format('CREATE SEQUENCE %s', sequence_name);
            EXECUTE format(
                'SELECT COUNT(*), '
                'COALESCE(MAX((regexp_match(voucher_no, '
                '''([0-9]+)$''))[1]::bigint), 0) '
                'FROM voucher_headers WHERE voucher_no ~ %L',
                '^' || series.prefix || '-[0-9]{4}-[0-9]+$'
            ) INTO existing_count, high_water;

            IF existing_count = 0 THEN
                PERFORM setval(sequence_name::regclass, 1, FALSE);
            ELSE
                PERFORM setval(
                    sequence_name::regclass,
                    GREATEST(high_water, 1),
                    TRUE
                );
            END IF;
        END IF;
    END LOOP;
END;
$$;
