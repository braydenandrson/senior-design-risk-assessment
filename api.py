from flask import Blueprint, request, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from bson.json_util import dumps
import jwt
import datetime
from functools import wraps

# Create a Blueprint
api_bp = Blueprint('api_bp', __name__)

# This is a placeholder for the database object.
# It will be initialized in the main app.py file.
db = None

def set_db(database):
    global db
    db = database

# ------------------------
# Helper: Token + Role Decorators
# ------------------------
def token_required(f):
    """Ensures that the user has a valid JWT token."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            parts = auth_header.split()
            if len(parts) == 2 and parts[0].lower() == 'bearer':
                token = parts[1]

        if not token:
            return jsonify({'error': 'Token is missing!'}), 401

        try:
            data = jwt.decode(token, current_app.config['SECRET_KEY'], algorithms=['HS256'])
            current_user = db.users.find_one({"username": data['username']})
            if not current_user:
                return jsonify({'error': 'User not found'}), 401
        except Exception as e:
            return jsonify({'error': f'Invalid or expired token: {str(e)}'}), 401

        return f(current_user, *args, **kwargs)
    return decorated

def role_required(*roles):
    """Ensures that the user has one of the allowed roles."""
    def decorator(f):
        @wraps(f)
        def wrapper(current_user, *args, **kwargs):
            if current_user.get('role') not in roles:
                return jsonify({'error': f'Access forbidden for role: {current_user.get("role")}'}), 403
            return f(current_user, *args, **kwargs)
        return wrapper
    return decorator

# ------------------------
# User CRUD Routes
# ------------------------
@api_bp.route('/register', methods=['POST'])
def register():
    """Register a new user."""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    role = data.get('role', 'student')

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400
    if role not in ['student', 'advisor']:
        return jsonify({"error": "Role must be 'student' or 'advisor'"}), 400
    if db.users.find_one({"username": username}):
        return jsonify({"error": "User already exists"}), 400

    hashed_pw = generate_password_hash(password)
    db.users.insert_one({"username": username, "password": hashed_pw, "role": role})
    return jsonify({"message": f"User {username} ({role}) registered successfully"}), 201

@api_bp.route('/login', methods=['POST'])
def login():
    """Authenticate user and issue JWT."""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    user = db.users.find_one({"username": username})
    if not user or not check_password_hash(user['password'], password):
        return jsonify({"error": "Invalid username or password"}), 401

    token = jwt.encode({
        'username': username,
        'role': user['role'],
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
    }, current_app.config['SECRET_KEY'], algorithm='HS256')

    return jsonify({'token': token, 'role': user['role']})

@api_bp.route('/users', methods=['GET'])
@token_required
@role_required('advisor')
def get_all_users(current_user):
    """Get all users (Advisor only)."""
    all_users = list(db.users.find({}, {'password': 0})) # Exclude passwords
    return dumps(all_users), 200

@api_bp.route('/users/<username>', methods=['GET', 'PUT', 'DELETE'])
@token_required
def manage_user(current_user, username):
    """Manage a specific user."""
    if current_user['role'] != 'advisor' and current_user['username'] != username:
        return jsonify({"error": "Permission denied. You can only manage your own profile."}), 403

    target_user = db.users.find_one({"username": username})
    if not target_user:
        return jsonify({"error": "User not found"}), 404

    if request.method == 'GET':
        # Exclude password from the response
        target_user.pop('password', None)
        return dumps(target_user), 200

    if request.method == 'PUT':
        data = request.get_json()
        update_data = {}
        if 'password' in data and data['password']:
            update_data['password'] = generate_password_hash(data['password'])
        if 'role' in data and current_user['role'] == 'advisor' and current_user['username'] != username:
            update_data['role'] = data['role']
        
        if not update_data:
            return jsonify({"error": "No update data provided"}), 400

        db.users.update_one({"username": username}, {"$set": update_data})
        return jsonify({"message": f"User '{username}' updated successfully"}), 200

    if request.method == 'DELETE':
        if current_user['username'] == username:
            return jsonify({"error": "You cannot delete your own account."}), 403
        
        db.users.delete_one({"username": username})
        return jsonify({"message": f"User '{username}' deleted successfully"}), 200

# ------------------------
# Class CRUD Routes
# ------------------------
@api_bp.route('/classes', methods=['POST', 'GET'])
@token_required
def manage_classes(current_user):
    """Create a new class or get all classes."""
    if request.method == 'POST':
        if current_user['role'] != 'advisor':
            return jsonify({"error": "Only advisors can create classes"}), 403
        
        data = request.get_json()
        class_name = data.get('class_name')
        class_number = data.get('class_number')
        
        if not class_name or not class_number:
            return jsonify({"error": "class_name and class_number are required"}), 400
        
        if db.classes.find_one({"class_number": class_number}):
            return jsonify({"error": f"Class with number '{class_number}' already exists"}), 400
            
        new_class = {
            "class_name": class_name,
            "class_number": class_number,
            "prerequisites": data.get('prerequisites', []),
            "tech_core": data.get('tech_core', 'General')
        }
        db.classes.insert_one(new_class)
        return jsonify({"message": "Class created successfully"}), 201

    if request.method == 'GET':
        all_classes = list(db.classes.find())
        return dumps(all_classes), 200

@api_bp.route('/classes/<class_number>', methods=['GET', 'PUT', 'DELETE'])
@token_required
def manage_class(current_user, class_number):
    """Get, update, or delete a specific class."""
    target_class = db.classes.find_one({"class_number": class_number})
    if not target_class:
        return jsonify({"error": "Class not found"}), 404

    if request.method == 'GET':
        return dumps(target_class), 200

    if current_user['role'] != 'advisor':
        return jsonify({"error": "Only advisors can modify or delete classes"}), 403

    if request.method == 'PUT':
        data = request.get_json()
        update_data = {}
        for key in ['class_name', 'prerequisites', 'tech_core']:
            if key in data:
                update_data[key] = data[key]
        
        if not update_data:
            return jsonify({"error": "No update data provided"}), 400
            
        db.classes.update_one({"class_number": class_number}, {"$set": update_data})
        return jsonify({"message": f"Class '{class_number}' updated successfully"}), 200

    if request.method == 'DELETE':
        db.classes.delete_one({"class_number": class_number})
        return jsonify({"message": f"Class '{class_number}' deleted successfully"}), 200
