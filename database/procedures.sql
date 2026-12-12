CREATE OR REPLACE FUNCTION total_available_food()
RETURNS NUMERIC
LANGUAGE plpgsql
AS $$
DECLARE
    total NUMERIC;
BEGIN
    SELECT COALESCE(SUM(i.available_quantity), 0)
    INTO total
    FROM inventory i
    JOIN donations d
    ON i.donation_id = d.donation_id
    WHERE d.expiry_date >= CURRENT_DATE;

    RETURN total;
END;
$$;