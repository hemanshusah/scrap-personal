# app/routes/automation.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime
from ..models import db
from ..models.user import User
from ..models.connection_log import ConnectionLog
from ..utils.credit_manager import CreditManager
from ..utils.linkedin_automation import LinkedInAutomation

bp = Blueprint('automation', __name__, url_prefix='/automation')

@bp.route('/status', methods=['GET'])
@jwt_required()
def get_automation_status():
    try:
        user_id = get_jwt_identity()
        
        # Check credits and limits
        credit_status = CreditManager.check_credit_availability(user_id)
        can_connect, next_available = CreditManager.check_cooldown(user_id)
        
        return jsonify({
            'credit_status': credit_status,
            'cooldown_status': {
                'can_connect': can_connect,
                'next_available': next_available.isoformat() if next_available else None
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/connect', methods=['POST'])
@jwt_required()
def send_connection():
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        # Check credit availability
        credit_status = CreditManager.check_credit_availability(user_id)
        if not credit_status['can_connect']:
            return jsonify({
                'error': 'Cannot send connection request',
                'credit_status': credit_status
            }), 429
            
        # Check cooldown
        can_connect, next_available = CreditManager.check_cooldown(user_id)
        if not can_connect:
            return jsonify({
                'error': 'In cooldown period',
                'next_available': next_available.isoformat()
            }), 429
            
        # Process connection
        success, message = CreditManager.use_credit(user_id)
        if not success:
            return jsonify({'error': message}), 400
            
        # Proceed with LinkedIn connection
        # ... rest of the connection code ...
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500