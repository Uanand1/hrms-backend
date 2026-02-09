from flask import Flask
app = Flask(__name__)

@app.route("/")
def home():
    return "Backend is running"
"""HRMS Lite - Backend API (Flask)
Complete working solution
"""
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from datetime import datetime
import re
import os

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///hrms.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Enable CORS for frontend
CORS(app)

db = SQLAlchemy(app)

# ============ MODELS ============

class Employee(db.Model):
    __tablename__ = 'employees'
    
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.String(50), unique=True, nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    department = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    attendances = db.relationship('Attendance', backref='employee', lazy=True, cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'employee_id': self.employee_id,
            'full_name': self.full_name,
            'email': self.email,
            'department': self.department,
            'created_at': self.created_at.isoformat()
        }


class Attendance(db.Model):
    __tablename__ = 'attendances'
    
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False)  # Present / Absent
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Unique constraint: one attendance record per employee per date
    __table_args__ = (db.UniqueConstraint('employee_id', 'date', name='_employee_date_uc'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'employee_id': self.employee_id,
            'employee_name': self.employee.full_name,
            'date': self.date.isoformat(),
            'status': self.status,
            'created_at': self.created_at.isoformat()
        }


# ============ HELPER FUNCTIONS ============

def validate_email(email):
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def error_response(message, status_code=400):
    """Standard error response"""
    return jsonify({'error': message}), status_code


def success_response(data, status_code=200):
    """Standard success response"""
    return jsonify(data), status_code


# ============ EMPLOYEE ROUTES ============

@app.route('/api/employees', methods=['GET'])
def get_employees():
    """Get all employees"""
    try:
        employees = Employee.query.all()
        return success_response({
            'employees': [emp.to_dict() for emp in employees],
            'count': len(employees)
        })
    except Exception as e:
        return error_response(f'Failed to fetch employees: {str(e)}', 500)


@app.route('/api/employees/<int:id>', methods=['GET'])
def get_employee(id):
    """Get single employee"""
    try:
        employee = Employee.query.get(id)
        if not employee:
            return error_response('Employee not found', 404)
        
        # Get attendance summary
        total_present = Attendance.query.filter_by(
            employee_id=id, 
            status='Present'
        ).count()
        
        result = employee.to_dict()
        result['total_present_days'] = total_present
        
        return success_response(result)
    except Exception as e:
        return error_response(f'Failed to fetch employee: {str(e)}', 500)


@app.route('/api/employees', methods=['POST'])
def create_employee():
    """Create new employee"""
    try:
        data = request.get_json()
        
        # Validation
        if not data:
            return error_response('No data provided')
        
        required_fields = ['employee_id', 'full_name', 'email', 'department']
        for field in required_fields:
            if not data.get(field):
                return error_response(f'{field} is required')
        
        # Validate email format
        if not validate_email(data['email']):
            return error_response('Invalid email format')
        
        # Check for duplicate employee_id
        if Employee.query.filter_by(employee_id=data['employee_id']).first():
            return error_response('Employee ID already exists', 409)
        
        # Check for duplicate email
        if Employee.query.filter_by(email=data['email']).first():
            return error_response('Email already exists', 409)
        
        # Create employee
        employee = Employee(
            employee_id=data['employee_id'],
            full_name=data['full_name'],
            email=data['email'],
            department=data['department']
        )
        
        db.session.add(employee)
        db.session.commit()
        
        return success_response({
            'message': 'Employee created successfully',
            'employee': employee.to_dict()
        }, 201)
        
    except Exception as e:
        db.session.rollback()
        return error_response(f'Failed to create employee: {str(e)}', 500)


@app.route('/api/employees/<int:id>', methods=['DELETE'])
def delete_employee(id):
    """Delete employee"""
    try:
        employee = Employee.query.get(id)
        if not employee:
            return error_response('Employee not found', 404)
        
        db.session.delete(employee)
        db.session.commit()
        
        return success_response({
            'message': 'Employee deleted successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return error_response(f'Failed to delete employee: {str(e)}', 500)


# ============ ATTENDANCE ROUTES ============

@app.route('/api/attendance', methods=['GET'])
def get_attendance():
    """Get all attendance records with optional filters"""
    try:
        # Get query parameters
        employee_id = request.args.get('employee_id', type=int)
        date = request.args.get('date')
        
        # Base query
        query = Attendance.query
        
        # Apply filters
        if employee_id:
            query = query.filter_by(employee_id=employee_id)
        
        if date:
            try:
                date_obj = datetime.strptime(date, '%Y-%m-%d').date()
                query = query.filter_by(date=date_obj)
            except ValueError:
                return error_response('Invalid date format. Use YYYY-MM-DD')
        
        attendances = query.order_by(Attendance.date.desc()).all()
        
        return success_response({
            'attendance': [att.to_dict() for att in attendances],
            'count': len(attendances)
        })
        
    except Exception as e:
        return error_response(f'Failed to fetch attendance: {str(e)}', 500)


@app.route('/api/attendance', methods=['POST'])
def mark_attendance():
    """Mark attendance for an employee"""
    try:
        data = request.get_json()
        
        # Validation
        if not data:
            return error_response('No data provided')
        
        required_fields = ['employee_id', 'date', 'status']
        for field in required_fields:
            if field not in data:
                return error_response(f'{field} is required')
        
        # Validate status
        if data['status'] not in ['Present', 'Absent']:
            return error_response('Status must be either "Present" or "Absent"')
        
        # Validate employee exists
        employee = Employee.query.get(data['employee_id'])
        if not employee:
            return error_response('Employee not found', 404)
        
        # Parse date
        try:
            date_obj = datetime.strptime(data['date'], '%Y-%m-%d').date()
        except ValueError:
            return error_response('Invalid date format. Use YYYY-MM-DD')
        
        # Check for duplicate attendance
        existing = Attendance.query.filter_by(
            employee_id=data['employee_id'],
            date=date_obj
        ).first()
        
        if existing:
            # Update existing
            existing.status = data['status']
            db.session.commit()
            return success_response({
                'message': 'Attendance updated successfully',
                'attendance': existing.to_dict()
            })
        
        # Create new attendance
        attendance = Attendance(
            employee_id=data['employee_id'],
            date=date_obj,
            status=data['status']
        )
        
        db.session.add(attendance)
        db.session.commit()
        
        return success_response({
            'message': 'Attendance marked successfully',
            'attendance': attendance.to_dict()
        }, 201)
        
    except Exception as e:
        db.session.rollback()
        return error_response(f'Failed to mark attendance: {str(e)}', 500)


# ============ DASHBOARD / STATISTICS ============

@app.route('/api/dashboard', methods=['GET'])
def get_dashboard():
    """Get dashboard statistics"""
    try:
        total_employees = Employee.query.count()
        total_attendance_records = Attendance.query.count()
        
        # Department-wise count
        departments = db.session.query(
            Employee.department,
            db.func.count(Employee.id)
        ).group_by(Employee.department).all()
        
        dept_stats = [{'department': dept, 'count': count} for dept, count in departments]
        
        # Today's attendance
        today = datetime.now().date()
        today_present = Attendance.query.filter_by(
            date=today,
            status='Present'
        ).count()
        
        return success_response({
            'total_employees': total_employees,
            'total_attendance_records': total_attendance_records,
            'today_present': today_present,
            'department_stats': dept_stats
        })
        
    except Exception as e:
        return error_response(f'Failed to fetch dashboard data: {str(e)}', 500)


# ============ HEALTH CHECK ============

@app.route('/', methods=['GET'])
@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return success_response({
        'status': 'healthy',
        'message': 'HRMS Lite API is running',
        'timestamp': datetime.utcnow().isoformat()
    })


# ============ ERROR HANDLERS ============

@app.errorhandler(404)
def not_found(error):
    return error_response('Resource not found', 404)


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return error_response('Internal server error', 500)


# ============ INITIALIZATION ============

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("Database initialized!")
    
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
