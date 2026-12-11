
# GasLink AI

### Predict. Refill. Deliver.

An Intelligent LPG Ordering and Predictive Inventory Management System.

## Project Overview

GasLink AI is a Final Year Project developed to improve LPG ordering,
customer refill planning and supplier inventory management through
intelligent automation and predictive analytics.

## Key Features

### Customer Module
- Customer registration and authentication
- LPG product catalogue
- Shopping cart and checkout
- Cash on delivery and Billplz sandbox payments
- Order history and delivery tracking
- Automated email and in-app notifications

### Intelligent Features
- LPG refill date prediction
- Customer consumption analysis
- Smart Reorder recommendations
- Automated refill reminders
- AI-powered LPG chatbot
- Rule-based emergency safety guidance

### Supplier Module
- Administrative dashboard
- Order and payment management
- Inventory monitoring
- Seven-day demand forecasting
- AI Inventory Advisor
- Sales and inventory reports

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Django | Web application framework |
| PostgreSQL | Database management |
| HTML, CSS, JavaScript | Frontend development |
| Django Channels | WebSocket support |
| Groq API | AI chatbot integration |
| Billplz Sandbox | Payment integration |
| Brevo SMTP | Email notifications |
| Cloudflare Tunnel | Live demonstration access |

## System Architecture

Customer Interface
    -> Django Application
    -> PostgreSQL Database
    -> Prediction and Notification Services

## Installation

Refer to README_INSTALL.md for installation instructions.

Environment variables must be configured before running the application.

## Security

- Confidential credentials are stored in environment variables.
- Sensitive configuration files are excluded from version control.
- Online payment testing uses Billplz Sandbox only.

## Project Demonstration

Developed for MSU iReX 2026.

Live Demo and Project Portfolio:
To be added.

## Developer

Vickneswary Sannasiaiyan

Management and Science University (MSU)

Final Year Project - 2026

## Disclaimer

LPG refill predictions are estimates based on historical ordering
patterns and do not represent actual gas-level measurements.
