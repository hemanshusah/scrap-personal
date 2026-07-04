# app/routes/auth.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from datetime import datetime, timedelta
from ..models import db
from ..models.user import User

bp = Blueprint('auth', __name__, url_prefix='/auth')

@bp.route('/login', methods=['POST', 'GET'])  # Added GET for debugging
def login():
    print("Login route hit")  # Debug print
    print("Request method:", request.method)  # Debug print
    try:
        print("Request data:", request.get_json())  # Debug print
        data = request.get_json()
        
        if not data or 'email' not in data or 'password' not in data:
            return jsonify({'error': 'Email and password are required'}), 400
            
        user = User.query.filter_by(email=data['email']).first()
        
        if not user or not user.check_password(data['password']):
            return jsonify({'error': 'Invalid email or password'}), 401
            
        if not user.is_active:
            return jsonify({'error': 'Account is deactivated'}), 401
            
        # Update last login
        user.last_login = datetime.utcnow()
        db.session.commit()
        
        # Create access token
        access_token = create_access_token(
            identity=user.id,
            expires_delta=timedelta(days=1),
            additional_claims={'is_admin': user.is_admin}
        )
        
        return jsonify({
            'message': 'Login successful',
            'access_token': access_token,
            'user': {
                'id': user.id,
                'email': user.email,
                'name': user.name,
                'is_admin': user.is_admin,
                'organization': user.organization,
                'designation': user.designation
            }
        }), 200
        
    except Exception as e:
        print("Login error:", str(e))  # Debug print
        return jsonify({'error': str(e)}), 500