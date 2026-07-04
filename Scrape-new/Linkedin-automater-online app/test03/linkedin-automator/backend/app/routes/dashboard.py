# app/routes/dashboard.py
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timedelta
from ..models import db
from ..models.user import User
from ..models.credit import Credit
from ..models.connection_log import ConnectionLog
from ..models.search_criteria import SearchCriteria

bp = Blueprint('dashboard', __name__, url_prefix='/dashboard')

@bp.route('/overview', methods=['GET'])
@jwt_required()
def get_overview():
    try:
        user_id = get_jwt_identity()
        
        # Get user details
        user = User.query.get(user_id)
        
        # Get credit information
        active_credits = Credit.query.filter_by(
            user_id=user_id,
            status='active'
        ).filter(Credit.expires_at > datetime.utcnow()).all()
        
        total_credits = sum(credit.remaining for credit in active_credits) if active_credits else 0
        
        # Get today's connections
        today = datetime.utcnow().date()
        today_connections = ConnectionLog.query.filter(
            ConnectionLog.user_id == user_id,
            db.func.date(ConnectionLog.created_at) == today
        ).count()
        
        # Get active search criteria
        search_criteria = SearchCriteria.query.filter_by(
            user_id=user_id,
            is_active=True
        ).first()

        return jsonify({
            'user': user.to_dict(),
            'credits': {
                'remaining': total_credits,
                'expires_at': min(credit.expires_at for credit in active_credits).isoformat() if active_credits else None
            },
            'connections': {
                'today': today_connections,
                'limit': 30,
                'remaining': 30 - today_connections
            },
            'search_criteria': search_criteria.to_dict() if search_criteria else None
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/connections', methods=['GET'])
@jwt_required()
def get_connections():
    try:
        user_id = get_jwt_identity()
        
        # Get all connections ordered by date
        connections = ConnectionLog.query.filter_by(
            user_id=user_id
        ).order_by(ConnectionLog.created_at.desc()).all()
        
        return jsonify({
            'connections': [conn.to_dict() for conn in connections]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/stats', methods=['GET'])
@jwt_required()
def get_stats():
    try:
        user_id = get_jwt_identity()
        
        # Calculate various statistics
        total_connections = ConnectionLog.query.filter_by(user_id=user_id).count()
        
        # Today's stats
        today = datetime.utcnow().date()
        today_connections = ConnectionLog.query.filter(
            ConnectionLog.user_id == user_id,
            db.func.date(ConnectionLog.created_at) == today
        ).count()
        
        # This week's stats
        week_ago = datetime.utcnow() - timedelta(days=7)
        weekly_connections = ConnectionLog.query.filter(
            ConnectionLog.user_id == user_id,
            ConnectionLog.created_at >= week_ago
        ).count()
        
        # Get remaining credits
        active_credits = Credit.query.filter_by(
            user_id=user_id,
            status='active'
        ).filter(Credit.expires_at > datetime.utcnow()).all()
        
        remaining_credits = sum(credit.remaining for credit in active_credits) if active_credits else 0
        
        return jsonify({
            'total_connections': total_connections,
            'today_connections': today_connections,
            'weekly_connections': weekly_connections,
            'remaining_credits': remaining_credits,
            'limits': {
                'daily_limit': 30,
                'remaining_today': 30 - today_connections,
                'cooldown_hours': 6
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500