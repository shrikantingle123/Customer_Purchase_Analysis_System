# Customer Purchase Analysis System

A beginner-friendly Flask web application for MCA Project 15. It analyses customer purchases using Python and CSV files.

## Features in this starter version
- Dashboard with total customers, orders, revenue and average order value
- Customer-wise spending and order counts
- Repeat vs one-time customer identification
- Top five customers by spending
- Add purchase records through a web form
- CSV data storage

## Run in VS Code (Windows)
1. Extract this ZIP file.
2. Open the extracted `Customer_Purchase_Analysis_System` folder in VS Code.
3. Open Terminal > New Terminal.
4. Create a virtual environment:
   ```bash
   py -m venv venv
   ```
5. Activate it:
   ```bash
   venv\Scripts\activate
   ```
6. Install Flask:
   ```bash
   pip install -r requirements.txt
   ```
7. Start the website:
   ```bash
   py app.py
   ```
8. Open the local address shown in the terminal (usually http://127.0.0.1:5000).

## Project structure
- `app.py` — Flask application and analysis logic
- `data/customers.csv` — sample customer records
- `data/purchases.csv` — sample purchase records
- `templates/` — HTML pages
- `static/style.css` — website styling

The included records are sample/demo data. Replace them with your own permitted project dataset before final submission.
