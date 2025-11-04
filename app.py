from flask import Flask, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import jwt
import datetime
from functools import wraps

# ------------------------
# App Setup
# ------------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = 'supersecretkey'  # change this later for production

# Temporary in-memory user store
users = [
    {
        "username": "admin",
        "password": generate_password_hash("admin123"),
        "role": "advisor"
    }
]

# ------------------------
# Helper: Token + Role Decorators
# ------------------------
def token_required(f):
    """Ensures that the user has a valid JWT token."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None

        if 'Authorization' in request.headers:
            parts = request.headers['Authorization'].split()
            if len(parts) == 2 and parts[0] == 'Bearer':
                token = parts[1]

        if not token:
            return jsonify({'error': 'Token is missing!'}), 401

        try:
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
            current_user = next((u for u in users if u['username'] == data['username']), None)
            if not current_user:
                raise Exception("User not found")
        except Exception as e:
            return jsonify({'error': f'Invalid or expired token: {str(e)}'}), 401

        return f(current_user, *args, **kwargs)
    return decorated


def role_required(*roles):
    """Ensures that the user has one of the allowed roles."""
    def decorator(f):
        @wraps(f)
        def wrapper(current_user, *args, **kwargs):
            if current_user['role'] not in roles:
                return jsonify({
                    'error': f'Access forbidden for role: {current_user["role"]}'
                }), 403
            return f(current_user, *args, **kwargs)
        return wrapper
    return decorator


# ------------------------
# Routes
# ------------------------
@app.route('/')
def home():
    return jsonify({"message": "Risk Assessment Backend API with Role-Based Auth"})


@app.route('/register', methods=['POST'])
def register():
    """Register a new user (in-memory)."""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    role = data.get('role', 'student')  # default role is student

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    if role not in ['student', 'advisor']:
        return jsonify({"error": "Role must be 'student' or 'advisor'"}), 400

    if any(u['username'] == username for u in users):
        return jsonify({"error": "User already exists"}), 400

    hashed_pw = generate_password_hash(password)
    users.append({"username": username, "password": hashed_pw, "role": role})
    return jsonify({"message": f"User {username} ({role}) registered successfully"}), 201


@app.route('/login', methods=['POST'])
def login():
    """Authenticate user and issue JWT."""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    user = next((u for u in users if u['username'] == username), None)
    if not user or not check_password_hash(user['password'], password):
        return jsonify({"error": "Invalid username or password"}), 401

    token = jwt.encode({
        'username': username,
        'role': user['role'],
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=1)
    }, app.config['SECRET_KEY'], algorithm='HS256')

    return jsonify({'token': token, 'role': user['role']})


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
