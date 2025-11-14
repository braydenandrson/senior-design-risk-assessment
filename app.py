import os
from flask import Flask, jsonify
from pymongo import MongoClient
from werkzeug.security import generate_password_hash
from dotenv import load_dotenv

# Import the blueprint and the decorators from api.py
from api import api_bp, set_db, token_required, role_required

load_dotenv()

# ------------------------
# App Setup
# ------------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'default-secret-key')

# MongoDB Connection - explicitly specify database
client = MongoClient(os.getenv('MONGO_URI'))
db = client.seniordesign  # Explicitly use 'seniordesign' database

# Pass the database object to the api blueprint
set_db(db)

# Register the blueprint from api.py
app.register_blueprint(api_bp)

# ------------------------
# Original Simple Routes
# ------------------------
@app.route('/')
def home():
    return jsonify({"message": "Risk Assessment Backend API with MongoDB and Role-Based Auth"})

@app.route('/student-page', methods=['GET'])
@token_required
@role_required('student')
def student_page(current_user):
    """Page accessible only to students."""
    return jsonify({
        "message": f"Welcome, student {current_user['username']}! This is your dashboard."
    })

@app.route('/advisor-page', methods=['GET'])
@token_required
@role_required('advisor')
def advisor_page(current_user):
    """Page accessible only to advisors."""
    return jsonify({
        "message": f"Hello Advisor {current_user['username']}! You have access to advisor tools."
    })

@app.route('/common-page', methods=['GET'])
@token_required
def common_page(current_user):
    """Page accessible to both students and advisors."""
    return jsonify({
        "message": f"Hello {current_user['username']} ({current_user['role']})! This page is open to all roles."
    })

# ------------------------
# Run App
# ------------------------
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=True)
