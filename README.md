📈 Stocker – Virtual Stock Trading Simulator

About the Project

Stocker is a web-based virtual stock trading simulator developed using Python and Flask. It allows users to learn and practice stock market trading without investing real money.

Users receive virtual cash after registration and can buy or sell stocks, monitor their portfolio, and view their transaction history.

This project is developed as a college project to demonstrate web development, database integration, and stock market simulation.

🚀 Features

- User Registration and Login
- Secure password handling
- Virtual starting balance of ₹1,00,000
- Buy and Sell Stocks
- Automatically updating simulated stock prices
- Portfolio management
- Real-time calculation of portfolio market value
- Profit and Loss calculation
- Transaction history
- AWS DynamoDB database integration

🛠️ Technologies Used

Technology| Purpose
Python| Backend programming
Flask| Web framework
HTML| Web page structure
CSS| Styling
JavaScript| Frontend functionality
AWS DynamoDB| Database
Boto3| AWS Python integration
Git & GitHub| Version control

📂 Project Structure

Stocker/
│
├── templates/
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   └── transactions.html
│
├── static/
│   ├── css/
│   └── js/
│
├── stocker_complete.py
├── aws_db.py
├── requirements.txt
├── README.md
└── .gitignore

Adjust the structure according to the actual files in your repository.

⚙️ Installation and Setup

1. Clone the Repository

git clone YOUR_GITHUB_REPOSITORY_URL

2. Open the Project Folder

cd Stocker

3. Install Dependencies

py -m pip install -r requirements.txt

4. Configure AWS DynamoDB

Create the following DynamoDB tables:

Table Name| Partition Key
StockerUsers| email
StockerStocks| symbol
StockerTransactions| email

Configure AWS credentials securely using IAM permissions.

Set the AWS region to:

ap-south-1

5. Run the Application

py stocker_complete.py

6. Open in Browser

http://127.0.0.1:5000

☁️ AWS Database Integration

Stocker uses Amazon DynamoDB to store application data.

- StockerUsers: Stores user account information.
- StockerStocks: Stores stock details and simulated prices.
- StockerTransactions: Stores users' buying and selling records.

📊 How It Works

1. Users register and receive ₹1,00,000 virtual cash.
2. Users log in to their accounts.
3. Users select a stock and enter the quantity.
4. Users can buy or sell stocks using virtual cash.
5. The dashboard displays portfolio value and unrealised profit or loss.
6. Users can view their previous transactions.

🔐 Security

- Passwords should be stored using secure password hashing.
- AWS credentials should be stored outside the source code.
- Secret keys must never be uploaded to GitHub.
- Database access should follow IAM least-privilege permissions.

🎯 Project Objective

The main objective of Stocker is to provide students with a simple and interactive platform to understand stock market concepts, practice trading strategies, and learn portfolio management without financial risk.

👩‍💻 Project Information

Project Name: Stocker – Virtual Stock Trading Simulator

Project Type: College Academic Project

Backend: Python Flask

Database: Amazon DynamoDB

Purpose: Educational Virtual Trading

⚠️ Disclaimer

Stocker is an educational virtual trading simulator. It does not execute real stock market transactions and does not involve real-money investments.

📜 License

This project is developed for educational purposes.
