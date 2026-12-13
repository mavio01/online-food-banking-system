
# FoodBank Connect
## Online Food Banking System

### Connecting Food. Changing Lives.

FoodBank Connect is a cloud-based food banking management system designed to reduce food wastage by connecting food donors, food banks, employees and beneficiaries through a centralized online platform.

##  Live Application

https://online-food-banking-system.onrender.com

##  University Information

- University: Cyprus International University
- Course Code: CMPE344
- Course Name: Database Management Systems and Programming II
- Semester: Fall 2026–2027
- Project Name: Online Food Banking System

## Project Objectives

- Reduce unnecessary food wastage.
- Improve food donation management.
- Connect donors with food banks.
- Support individuals and communities in need.
- Monitor food inventory and expiration dates.
- Improve food distribution efficiency.
- Provide statistical reports for decision-making.
- Maintain secure and organized database records.

## System Features

- Secure user authentication
- New user registration
- Role-based access control
- Interactive dashboard
- Food bank management
- Food category management
- Food donation management
- Inventory management
- Food request management
- Food distribution management
- User management
- Statistical reports and charts
- Search and filtering
- CSV report export
- Dark and light modes
- Automatic inventory updates
- Food expiration monitoring
- Cloud database integration

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| HTML | Website structure |
| CSS | User interface design |
| JavaScript | Interactive functionality |
| Chart.js | Statistical visualization |
| PostgreSQL | Relational database |
| Supabase | Cloud database hosting |
| Render | Web application hosting |
| Gunicorn | Production web server |
| Git | Version control |
| GitHub | Source code management |
| VS Code | Development environment |

## User Roles and Permissions

The system supports four different user roles.

| Feature | Admin | Employee | Donor | Beneficiary |
|---|---|---|---|---|
| Dashboard | Yes | Yes | Yes | Yes |
| Food Banks | Yes | Yes | No | No |
| Food Categories | Yes | Yes | No | No |
| Donations | Yes | Yes | Own records | No |
| Inventory | Yes | Yes | No | No |
| Food Requests | Yes | Yes | No | Own records |
| Distributions | Yes | Yes | No | No |
| User Management | Yes | No | No | No |
| Reports | Yes | Yes | No | No |

Public registration is restricted to Donors and Beneficiaries.

Administrator and Employee accounts are managed by authorized administrators.

## Database Architecture

The system uses PostgreSQL hosted on Supabase.

The database consists of eight interconnected tables:

| Table | Description |
|---|---|
| roles | Stores available user roles |
| users | Stores registered user information |
| food_banks | Stores food bank information |
| food_categories | Stores food classifications |
| donations | Stores food donation records |
| inventory | Tracks available food quantities |
| food_requests | Stores beneficiary food requests |
| distributions | Records distributed food |

### Database Design

- 8 relational tables
- 8 primary keys
- 10 foreign keys
- Unique constraints
- Check constraints
- Referential integrity
- SQL functions
- Database triggers
- Relational database relationships

## Entity Relationship Diagram

![Database ERD](documentation/ERD.png)

## Management Queries

The system includes seven management queries:

1. Accepted food donations
2. Total donations per food bank
3. Available food inventory
4. Above-average food donations
5. Food request statistics
6. Food approaching expiration
7. Beneficiary distribution history

## Database Functions and Triggers

The database implements procedural SQL using PostgreSQL PL/pgSQL.

- Calculate total available food.
- Identify food approaching expiration.
- Automatically create inventory records.
- Validate food distributions.
- Automatically deduct distributed quantities.
- Automatically complete fulfilled food requests.

## Security Features

- Hashed passwords
- Role-based access control
- Protected application routes
- Parameterized database queries
- CSRF protection
- Secure session cookies in production
- HTTPS cloud deployment
- Environment variable protection
- Database row-level security
- Restricted database function permissions

## System Testing

The application was tested locally and after cloud deployment.

Testing included:

- User authentication
- Account registration
- CRUD operations
- Database connectivity
- Inventory management
- Food distribution
- Report generation
- Administrator permissions
- Employee permissions
- Donor permissions
- Beneficiary permissions
- Unauthenticated visitor restrictions

These tests verify functional behavior and page-level access permissions.

## System Architecture

    Users
      |
      v
    Web Browser
      |
      v
    Render Cloud Server
      |
      v
    Flask Application
      |
      v
    Supabase PostgreSQL Database

## Project Structure

    online-food-banking-system/
    |
    |-- app.py
    |-- db.py
    |-- requirements.txt
    |-- README.md
    |-- .gitignore
    |
    |-- database/
    |   |-- ddl.sql
    |   |-- dml.sql
    |   |-- queries.sql
    |   |-- procedures.sql
    |
    |-- documentation/
    |   |-- ERD.png
    |   |-- Project_Report.pdf
    |
    |-- static/
    |   |-- style.css
    |   |-- login.css
    |   |-- script.js
    |
    |-- templates/
        |-- login.html
        |-- register.html
        |-- dashboard.html
        |-- food_banks.html
        |-- categories.html
        |-- donations.html
        |-- inventory.html
        |-- requests.html
        |-- distributions.html
        |-- users.html
        |-- reports.html

## Local Installation

### 1. Clone the repository

    git clone https://github.com/mavio01/online-food-banking-system.git

### 2. Open the project directory

    cd online-food-banking-system

### 3. Install dependencies

    pip install -r requirements.txt

### 4. Configure the database

Create a PostgreSQL database and execute the SQL files in the database directory.

Execute ddl.sql and procedures.sql before loading sample data with dml.sql.

Only execute sample data scripts on a fresh development database.

### 5. Configure environment variables

Create a .env file containing:

    DATABASE_URL=your_database_connection_url
    SECRET_KEY=your_generated_secret_key
    COOKIE_SECURE=false

Never upload actual credentials or the .env file to GitHub.

### 6. Run the application

    python -m flask --app app run --port 5001

Open:

http://127.0.0.1:5001

## Cloud Deployment

- Application hosting: Render
- Database hosting: Supabase
- Production server: Gunicorn
- Version control: GitHub

Live website:

https://online-food-banking-system.onrender.com

## Project Members

| Name and Surname | Student Number | Contribution |
|---|---|---|
|Oluwatosin V Ogunmola | 20160601 | Database and testing |
|Oluwatomisin Isaiah Oyedele | 22204473 | ERD and DDL |
|Winner Dawodu | 22218556  | Report and Procedures  |
| Member 4 | Pending | Pending |

## Project Status

- Database development: Completed
- Backend development: Completed
- Frontend development: Completed
- Database integration: Completed
- Authentication: Completed
- User registration: Completed
- Functional testing: Completed
- Page-level permission testing: Completed
- Cloud deployment: Completed
- Project documentation: In progress
- Final presentation: In progress

## Future Improvements

- Email verification
- Password recovery
- Automated food expiration notifications
- Multi-language support
- Mobile application
- Advanced security monitoring
- Advanced reporting and analytics

## Academic Purpose

This project was developed as part of the CMPE344 Database Management Systems and Programming II course at Cyprus International University.

---

FoodBank Connect © 2026

Connecting Food. Changing Lives.
