# app/routes/linkedin.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timedelta
from ..models import db
from ..models.connection_log import ConnectionLog
from ..utils.linkedin_automation import LinkedInAutomation, check_connection_limits, format_connection_message
from ..models.credit import Credit

bp = Blueprint('linkedin', __name__, url_prefix='/linkedin')

# Create a singleton instance
linkedin_automation = LinkedInAutomation()

@bp.route('/login', methods=['POST'])
@jwt_required()
def linkedin_login():
    try:
        data = request.get_json()
        
        if not data or 'linkedin_email' not in data or 'linkedin_password' not in data:
            return jsonify({'error': 'LinkedIn credentials required'}), 400
            
        linkedin_automation.initialize_driver()
        if linkedin_automation.login(data['linkedin_email'], data['linkedin_password']):
            return jsonify({'message': 'LinkedIn login successful'}), 200
        else:
            return jsonify({'error': 'LinkedIn login failed'}), 400
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/connect', methods=['POST'])
@jwt_required()
def send_connection():
    try:
        data = request.get_json()
        user_id = get_jwt_identity()
        
        if not data or 'profile_url' not in data:
            return jsonify({'error': 'Profile URL is required'}), 400
            
        # Check connection limits
        can_connect, cooldown_ends = check_connection_limits(user_id)
        if not can_connect:
            return jsonify({
                'error': 'Connection limit reached',
                'cooldown_ends': cooldown_ends.isoformat()
            }), 429
            
        # Check credit availability
        active_credits = Credit.query.filter_by(
            user_id=user_id,
            status='active'
        ).filter(Credit.expires_at > datetime.utcnow()).all()
        
        total_credits = sum(credit.remaining for credit in active_credits)
        
        if total_credits < 1:
            return jsonify({'error': 'Insufficient credits'}), 400
        
        # Get profile info
        profile_info = linkedin_automation.get_profile_info(data['profile_url'])
        if not profile_info:
            return jsonify({'error': 'Could not fetch profile info'}), 400
            
        # Format connection message
        message = None
        if data.get('message_template'):
            message = format_connection_message(
                data['message_template'],
                profile_info['name']
            )
            
        # Send connection request
        if not linkedin_automation.send_connection_request(data['profile_url'], message):
            return jsonify({'error': 'Failed to send connection request'}), 400
            
        # Log connection
        connection = ConnectionLog(
            user_id=user_id,
            target_name=profile_info['name'],
            target_profile_url=data['profile_url'],
            target_designation=profile_info.get('designation', ''),
            target_company=profile_info.get('company', ''),
            message_sent=message,
            credits_used=1
        )
        
        db.session.add(connection)
        
        # Use credit
        credit = active_credits[0]
        credit.remaining -= 1
        if credit.remaining == 0:
            credit.status = 'depleted'
            
        db.session.commit()
        
        return jsonify({
            'message': 'Connection request sent successfully',
            'connection': connection.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@bp.route('/close', methods=['POST'])
@jwt_required()
def close_automation():
    try:
        linkedin_automation.close()
        return jsonify({'message': 'Automation closed successfully'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500