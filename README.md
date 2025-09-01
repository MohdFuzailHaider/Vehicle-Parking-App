Vehicle Parking App

A web-based vehicle parking management system built using Flask and SQLite. It supports both admin and user roles with functionality to manage parking lots, monitor parking status, and track reservation history and costs.

----------------------------------------------------------------------

Features

1. Admin
- Login with predefined credentials
- Add, edit, or delete parking lots
- Automatic generation of parking spots based on lot capacity
- View status of all parking spots (Available / Occupied)
- View and manage registered users and their bookings
- Revenue summary using dynamic charts

2. User
- Register and login securely
- Book the first available parking spot
- Occupy and release the spot
- View personal parking history
- Track duration and cost of parking
- View charts summarizing personal parking usage

----------------------------------------------------------------------

Technologies Used

- Flask (Python Web Framework)
- SQLite (Database)
- Jinja2 (Template Rendering)
- Bootstrap 5 (Responsive Design)
- Chart.js (Data Visualization)
- HTML5/CSS3 & JavaScript
- Werkzeug Security (Password Hashing)

-----------------------------------------------------------------------

Database Schema Overview

- Users – Stores user information and hashed passwords
- Admin – Predefined admin with management privileges
- Parking_Lots – Details of each lot (location, price, capacity)
- Parking_Spots – Status of each parking spot (A for Available, O for Occupied)
- Reserve_Spots – Stores reservation and cost data with timestamps


----------------------------------------------------------------------------

Cost Calculation Logic

Parking cost is calculated using: Cost = Duration × Price per unit time

- Duration is the difference between occupying and releasing timestamps
- Displayed via flash messages and stored in DB

---------------------------------------------------------------------------

Summary Charts

- Admin: Lot-wise revenue (Doughnut Chart), status summary (Bar Chart)
- User: Parking history (Bar Chart of Active vs Released Spots)


