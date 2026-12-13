INSERT INTO roles (role_name)
VALUES
('Admin'),
('Donor'),
('Employee'),
('Beneficiary');


INSERT INTO users
(role_id, full_name, email, password_hash)
VALUES
(1, 'System Administrator', 'admin@example.com',
 crypt(encode(gen_random_bytes(32), 'hex'), gen_salt('bf', 12))),

(2, 'John Williams', 'john@example.com',
 crypt(encode(gen_random_bytes(32), 'hex'), gen_salt('bf', 12))),

(3, 'Sarah James', 'sarah@example.com',
 crypt(encode(gen_random_bytes(32), 'hex'), gen_salt('bf', 12))),

(4, 'Mary David', 'mary@example.com',
 crypt(encode(gen_random_bytes(32), 'hex'), gen_salt('bf', 12))),

(2, 'Michael Brown', 'michael@example.com',
 crypt(encode(gen_random_bytes(32), 'hex'), gen_salt('bf', 12))),

(4, 'Grace Wilson', 'grace@example.com',
 crypt(encode(gen_random_bytes(32), 'hex'), gen_salt('bf', 12)));



INSERT INTO food_banks
(bank_name, location, phone, capacity_kg)
VALUES
('Lefkosa Food Bank', 'Lefkosa', '5550101', 1000),
('Girne Food Bank', 'Girne', '5550102', 800),
('Magusa Food Bank', 'Magusa', '5550103', 1200);

INSERT INTO food_categories
(category_name, description)
VALUES
('Grains', 'Rice, wheat and cereals'),
('Vegetables', 'Fresh vegetables'),
('Fruits', 'Fresh fruits'),
('Canned Food', 'Preserved food'),
('Dairy Products', 'Milk and cheese'),
('Bakery', 'Bread and pastries');



INSERT INTO donations
(donor_id, bank_id, category_id,
 food_name, quantity_kg, expiry_date)
VALUES
(2, 1, 1, 'Rice', 50, CURRENT_DATE + 90),
(2, 1, 2, 'Tomatoes', 20, CURRENT_DATE + 7),
(5, 2, 3, 'Apples', 30, CURRENT_DATE + 10),
(5, 2, 4, 'Canned Beans', 40, CURRENT_DATE + 180),
(2, 3, 5, 'Milk', 15, CURRENT_DATE + 5),
(5, 1, 6, 'Bread', 25, CURRENT_DATE + 3);

UPDATE donations
SET status = 'Accepted'
WHERE donation_id IN (1, 2, 3, 4, 5);




INSERT INTO food_requests
(beneficiary_id, bank_id, requested_quantity, status)
VALUES
(4, 1, 10, 'Approved'),
(6, 2, 15, 'Approved'),
(4, 3, 5, 'Pending'),
(6, 1, 8, 'Pending');




INSERT INTO distributions
(request_id, inventory_id,
 employee_id, distributed_quantity)
SELECT 1, inventory_id, 3, 10
FROM inventory
WHERE donation_id = 1;

INSERT INTO distributions
(request_id, inventory_id,
 employee_id, distributed_quantity)
SELECT 2, inventory_id, 3, 15
FROM inventory
WHERE donation_id = 3;

UPDATE users
SET phone = '5550199'
WHERE user_id = 2;

DELETE FROM donations
WHERE donation_id = 6
AND status = 'Pending';



