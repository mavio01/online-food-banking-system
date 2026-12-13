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

CREATE OR REPLACE FUNCTION add_to_inventory()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.status = 'Accepted' THEN
        INSERT INTO inventory
        (donation_id, available_quantity)
        VALUES
        (NEW.donation_id, NEW.quantity_kg)
        ON CONFLICT (donation_id) DO NOTHING;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_add_to_inventory
AFTER INSERT OR UPDATE OF status ON donations
FOR EACH ROW
EXECUTE FUNCTION add_to_inventory();

CREATE OR REPLACE FUNCTION deduct_inventory()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE inventory
    SET available_quantity =
        available_quantity - NEW.distributed_quantity
    WHERE inventory_id = NEW.inventory_id
    AND available_quantity >= NEW.distributed_quantity;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Insufficient food in inventory';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_deduct_inventory
AFTER INSERT ON distributions
FOR EACH ROW
EXECUTE FUNCTION deduct_inventory();

CREATE OR REPLACE FUNCTION complete_food_request()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    total_distributed NUMERIC;
    total_requested NUMERIC;
BEGIN
    SELECT SUM(distributed_quantity)
    INTO total_distributed
    FROM distributions
    WHERE request_id = NEW.request_id;

    SELECT requested_quantity
    INTO total_requested
    FROM food_requests
    WHERE request_id = NEW.request_id;

    IF total_distributed >= total_requested THEN
        UPDATE food_requests
        SET status = 'Completed'
        WHERE request_id = NEW.request_id;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_complete_food_request
AFTER INSERT ON distributions
FOR EACH ROW
EXECUTE FUNCTION complete_food_request();

CREATE OR REPLACE FUNCTION validate_distribution()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    expiry DATE;
    requested NUMERIC;
    already_distributed NUMERIC;
    request_status VARCHAR(20);
    request_bank INTEGER;
    donation_bank INTEGER;
BEGIN
    SELECT requested_quantity, status, bank_id
    INTO requested, request_status, request_bank
    FROM food_requests
    WHERE request_id = NEW.request_id
    FOR UPDATE;

    IF request_status IS DISTINCT FROM 'Approved' THEN
        RAISE EXCEPTION 'Food request is not approved';
    END IF;

    SELECT d.expiry_date, d.bank_id
    INTO expiry, donation_bank
    FROM inventory i
    JOIN donations d
    ON i.donation_id = d.donation_id
    WHERE i.inventory_id = NEW.inventory_id
    AND d.status = 'Accepted';

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Invalid inventory';
    END IF;

    IF expiry < CURRENT_DATE THEN
        RAISE EXCEPTION 'Cannot distribute expired food';
    END IF;

    IF request_bank <> donation_bank THEN
        RAISE EXCEPTION 'Food bank does not match';
    END IF;

    SELECT COALESCE(SUM(distributed_quantity), 0)
    INTO already_distributed
    FROM distributions
    WHERE request_id = NEW.request_id;

    IF already_distributed + NEW.distributed_quantity
       > requested THEN
        RAISE EXCEPTION 'Requested quantity exceeded';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_validate_distribution
BEFORE INSERT ON distributions
FOR EACH ROW
EXECUTE FUNCTION validate_distribution();

CREATE OR REPLACE FUNCTION expiring_food()
RETURNS TABLE (
    food_name VARCHAR,
    bank_name VARCHAR,
    available_quantity NUMERIC,
    expiry_date DATE
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT d.food_name,
           b.bank_name,
           i.available_quantity,
           d.expiry_date
    FROM inventory i
    JOIN donations d
        ON i.donation_id = d.donation_id
    JOIN food_banks b
        ON d.bank_id = b.bank_id
    WHERE d.expiry_date BETWEEN CURRENT_DATE
        AND CURRENT_DATE + 7
    AND i.available_quantity > 0
    AND d.status = 'Accepted'
    ORDER BY d.expiry_date;
END;
$$;
