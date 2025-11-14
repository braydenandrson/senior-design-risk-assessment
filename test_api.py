import requests
import json

# Configuration
BASE_URL = "http://localhost:8080"
HEADERS = {"Content-Type": "application/json"}

# Test credentials
admin_credentials = {"username": "admin", "password": "admin123"}
test_student = {"username": "teststudent", "password": "testpass123", "role": "student"}
test_advisor = {"username": "testadvisor", "password": "testpass456", "role": "advisor"}

# Tokens will be stored here
admin_token = None
student_token = None
advisor_token = None

def print_result(test_name, response):
    """Helper function to print test results."""
    status = "✅ PASS" if response.status_code in [200, 201] else "❌ FAIL"
    print(f"{status} | {test_name}")
    print(f"   Status Code: {response.status_code}")
    print(f"   Response: {response.json()}")
    print("-" * 80)
    return response

def test_home():
    """Test the home endpoint."""
    print("\n🔹 Testing Home Endpoint")
    response = requests.get(f"{BASE_URL}/")
    print_result("GET /", response)

def test_admin_login():
    """Test admin login."""
    global admin_token
    print("\n🔹 Testing Admin Login")
    response = requests.post(
        f"{BASE_URL}/login",
        headers=HEADERS,
        json=admin_credentials
    )
    result = print_result("POST /login (admin)", response)
    if response.status_code == 200:
        admin_token = result.json().get("token")
        print(f"   Admin Token: {admin_token[:20]}...")

def test_register_student():
    """Test student registration."""
    print("\n🔹 Testing Student Registration")
    response = requests.post(
        f"{BASE_URL}/register",
        headers=HEADERS,
        json=test_student
    )
    print_result("POST /register (student)", response)

def test_register_advisor():
    """Test advisor registration."""
    print("\n🔹 Testing Advisor Registration")
    response = requests.post(
        f"{BASE_URL}/register",
        headers=HEADERS,
        json=test_advisor
    )
    print_result("POST /register (advisor)", response)

def test_student_login():
    """Test student login."""
    global student_token
    print("\n🔹 Testing Student Login")
    response = requests.post(
        f"{BASE_URL}/login",
        headers=HEADERS,
        json={"username": test_student["username"], "password": test_student["password"]}
    )
    result = print_result("POST /login (student)", response)
    if response.status_code == 200:
        student_token = result.json().get("token")
        print(f"   Student Token: {student_token[:20]}...")

def test_advisor_login():
    """Test advisor login."""
    global advisor_token
    print("\n🔹 Testing Advisor Login")
    response = requests.post(
        f"{BASE_URL}/login",
        headers=HEADERS,
        json={"username": test_advisor["username"], "password": test_advisor["password"]}
    )
    result = print_result("POST /login (advisor)", response)
    if response.status_code == 200:
        advisor_token = result.json().get("token")
        print(f"   Advisor Token: {advisor_token[:20]}...")

def test_get_all_users_as_advisor():
    """Test getting all users (advisor only)."""
    print("\n🔹 Testing Get All Users (Advisor)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {advisor_token}"}
    response = requests.get(f"{BASE_URL}/users", headers=auth_headers)
    print_result("GET /users (advisor)", response)

def test_get_all_users_as_student():
    """Test getting all users as student (should fail)."""
    print("\n🔹 Testing Get All Users (Student - Should Fail)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {student_token}"}
    response = requests.get(f"{BASE_URL}/users", headers=auth_headers)
    status = "✅ PASS (correctly denied)" if response.status_code == 403 else "❌ FAIL"
    print(f"{status} | GET /users (student)")
    print(f"   Status Code: {response.status_code}")
    print(f"   Response: {response.json()}")
    print("-" * 80)

def test_get_user_profile():
    """Test getting a user's own profile."""
    print("\n🔹 Testing Get User Profile (Student)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {student_token}"}
    response = requests.get(f"{BASE_URL}/users/{test_student['username']}", headers=auth_headers)
    print_result(f"GET /users/{test_student['username']}", response)

def test_update_user_password():
    """Test updating a user's password."""
    print("\n🔹 Testing Update User Password (Student)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {student_token}"}
    response = requests.put(
        f"{BASE_URL}/users/{test_student['username']}",
        headers=auth_headers,
        json={"password": "newpassword123"}
    )
    print_result(f"PUT /users/{test_student['username']}", response)

def test_create_class_as_advisor():
    """Test creating a class (advisor only)."""
    print("\n🔹 Testing Create Class (Advisor)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {advisor_token}"}
    new_class = {
        "class_name": "Introduction to Computer Science",
        "class_number": "CS 101",
        "prerequisites": [],
        "tech_core": "Software"
    }
    response = requests.post(f"{BASE_URL}/classes", headers=auth_headers, json=new_class)
    print_result("POST /classes", response)

def test_create_another_class():
    """Test creating another class."""
    print("\n🔹 Testing Create Another Class (Advisor)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {advisor_token}"}
    new_class = {
        "class_name": "Data Structures and Algorithms",
        "class_number": "CS 202",
        "prerequisites": ["CS 101"],
        "tech_core": "Software"
    }
    response = requests.post(f"{BASE_URL}/classes", headers=auth_headers, json=new_class)
    print_result("POST /classes (CS 202)", response)

def test_create_class_as_student():
    """Test creating a class as student (should fail)."""
    print("\n🔹 Testing Create Class (Student - Should Fail)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {student_token}"}
    new_class = {
        "class_name": "Unauthorized Class",
        "class_number": "CS 999",
        "prerequisites": [],
        "tech_core": "General"
    }
    response = requests.post(f"{BASE_URL}/classes", headers=auth_headers, json=new_class)
    status = "✅ PASS (correctly denied)" if response.status_code == 403 else "❌ FAIL"
    print(f"{status} | POST /classes (student)")
    print(f"   Status Code: {response.status_code}")
    print(f"   Response: {response.json()}")
    print("-" * 80)

def test_get_all_classes():
    """Test getting all classes."""
    print("\n🔹 Testing Get All Classes (Student)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {student_token}"}
    response = requests.get(f"{BASE_URL}/classes", headers=auth_headers)
    print_result("GET /classes", response)

def test_get_specific_class():
    """Test getting a specific class."""
    print("\n🔹 Testing Get Specific Class")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {student_token}"}
    response = requests.get(f"{BASE_URL}/classes/CS 101", headers=auth_headers)
    print_result("GET /classes/CS 101", response)

def test_update_class():
    """Test updating a class."""
    print("\n🔹 Testing Update Class (Advisor)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {advisor_token}"}
    update_data = {
        "class_name": "Introduction to Computer Science (Updated)",
        "tech_core": "Software Engineering"
    }
    response = requests.put(f"{BASE_URL}/classes/CS 101", headers=auth_headers, json=update_data)
    print_result("PUT /classes/CS 101", response)

def test_delete_class():
    """Test deleting a class."""
    print("\n🔹 Testing Delete Class (Advisor)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {advisor_token}"}
    response = requests.delete(f"{BASE_URL}/classes/CS 202", headers=auth_headers)
    print_result("DELETE /classes/CS 202", response)

def test_student_page():
    """Test student-only page."""
    print("\n🔹 Testing Student Page (Student)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {student_token}"}
    response = requests.get(f"{BASE_URL}/student-page", headers=auth_headers)
    print_result("GET /student-page", response)

def test_advisor_page():
    """Test advisor-only page."""
    print("\n🔹 Testing Advisor Page (Advisor)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {advisor_token}"}
    response = requests.get(f"{BASE_URL}/advisor-page", headers=auth_headers)
    print_result("GET /advisor-page", response)

def test_common_page():
    """Test common page accessible to all."""
    print("\n🔹 Testing Common Page (Student)")
    auth_headers = {**HEADERS, "Authorization": f"Bearer {student_token}"}
    response = requests.get(f"{BASE_URL}/common-page", headers=auth_headers)
    print_result("GET /common-page", response)

def run_all_tests():
    """Run all test cases."""
    print("=" * 80)
    print("🚀 STARTING API TESTS")
    print("=" * 80)
    
    # Basic tests
    test_home()
    
    # Authentication tests
    test_admin_login()
    test_register_student()
    test_register_advisor()
    test_student_login()
    test_advisor_login()
    
    # User CRUD tests
    test_get_all_users_as_advisor()
    test_get_all_users_as_student()
    test_get_user_profile()
    test_update_user_password()
    
    # Class CRUD tests
    test_create_class_as_advisor()
    test_create_another_class()
    test_create_class_as_student()
    test_get_all_classes()
    test_get_specific_class()
    test_update_class()
    test_delete_class()
    
    # Role-based page access tests
    test_student_page()
    test_advisor_page()
    test_common_page()
    
    print("\n" + "=" * 80)
    print("✅ ALL TESTS COMPLETED")
    print("=" * 80)

if __name__ == "__main__":
    print("\n⚠️  Make sure your Flask application is running at http://localhost:8080")
    print("⚠️  Run 'python app.py' in another terminal before running these tests.\n")
    
    input("Press Enter to start the tests...")
    run_all_tests()
