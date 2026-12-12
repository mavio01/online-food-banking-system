-- Query 1: Display accepted donations

SELECT u.full_name AS donor,
       d.food_name,
       d.quantity_kg,
       b.bank_name
FROM donations d
JOIN users u ON d.donor_id = u.user_id
JOIN food_banks b ON d.bank_id = b.bank_id
WHERE d.status = 'Accepted';


-- Query 2: Total food donated per bank

SELECT b.bank_name,
       SUM(d.quantity_kg) AS total_donated
FROM food_banks b
JOIN donations d ON b.bank_id = d.bank_id
WHERE d.status = 'Accepted'
GROUP BY b.bank_id, b.bank_name;


-- Query 3: Available inventory

SELECT d.food_name,
       i.available_quantity,
       d.expiry_date
FROM inventory i
JOIN donations d
ON i.donation_id = d.donation_id
WHERE i.available_quantity > 0
AND d.expiry_date >= CURRENT_DATE;


-- Query 4: Above average donations

SELECT food_name, quantity_kg
FROM donations
WHERE status = 'Accepted'
AND quantity_kg > (
    SELECT AVG(quantity_kg)
    FROM donations
    WHERE status = 'Accepted'
);


-- Query 5: Requests by status

SELECT status, COUNT(*) AS total_requests
FROM food_requests
GROUP BY status;


-- Query 6: Food expiring within seven days

SELECT d.food_name,
       i.available_quantity,
       d.expiry_date
FROM donations d
JOIN inventory i
ON d.donation_id = i.donation_id
WHERE d.expiry_date BETWEEN CURRENT_DATE
AND CURRENT_DATE + 7
AND i.available_quantity > 0;


-- Query 7: Total food received by beneficiaries

SELECT u.full_name,
       SUM(ds.distributed_quantity) AS total_received
FROM distributions ds
JOIN food_requests r
ON ds.request_id = r.request_id
JOIN users u
ON r.beneficiary_id = u.user_id
GROUP BY u.user_id, u.full_name
ORDER BY total_received DESC;