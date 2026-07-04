# app/routes/admin.py
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timedelta
from ..models import db
from ..models.user import User
from ..models.credit import Credit
from ..models.connection_log import ConnectionLog
from ..models.search_criteria import SearchCriteria

bp = Blueprint('admin', __name__, url_prefix='/admin')

def is_admin():
    """Check if current user is admin"""
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        return current_user and current_user.is_admin
    except Exception as e:
        print(f"Admin check error: {str(e)}")
        return False

@bp.route('/test', methods=['GET'])
@jwt_required()
def test():
    print("Admin test route hit")
    return jsonify({"message": "Admin routes working"}), 200

@bp.route('/users', methods=['GET'])
@jwt_required()
def get_users():
    if not is_admin():
        return jsonify({'error': 'Unauthorized access'}), 403
        
    try:
        users = User.query.filter_by(is_admin=False).all()
        return jsonify({
            'users': [user.to_dict() for user in users]
        }), 200
    except Exception as e:
        print(f"Error getting users: {str(e)}")
        return jsonify({'error': str(e)}), 500

@bp.route('/user/<int:user_id>/activities', methods=['GET'])
@jwt_required()
def get_user_activities(user_id):
    if not is_admin():
        return jsonify({'error': 'Unauthorized access'}), 403
        
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
            
        # Get user's connections
        connections = ConnectionLog.query.filter_by(user_id=user_id)\
            .order_by(ConnectionLog.created_at.desc()).all()
            
        # Get user's credits
        credits = Credit.query.filter_by(user_id=user_id)\
            .order_by(Credit.purchased_at.desc()).all()
            
        # Get user's search criteria
        search_criteria = SearchCriteria.query.filter_by(user_id=user_id).all()
        
        return jsonify({
            'user': user.to_dict(),
            'connections': [conn.to_dict() for conn in connections],
            'credits': [credit.to_dict() for credit in credits],
            'search_criteria': [criteria.to_dict() for criteria in search_criteria]
        }), 200
        
    except Exception as e:
        print(f"Error getting user activities: {str(e)}")
        return jsonify({'error': str(e)}), 500

@bp.route('/credits/purchases', methods=['GET'])
@jwt_required()
def get_credit_purchases():
    if not is_admin():
        return jsonify({'error': 'Unauthorized access'}), 403
        
    try:
        # Get all credit purchases with user info
        purchases = db.session.query(
            Credit, User.email, User.name
        ).join(User).order_by(Credit.purchased_at.desc()).all()
        
        return jsonify({
            'purchases': [{
                **credit.to_dict(),
                'user_email': email,
                'user_name': name
            } for credit, email, name in purchases]
        }), 200
        
    except Exception as e:
        print(f"Error getting credit purchases: {str(e)}")
        return jsonify({'error': str(e)}), 500

@bp.route('/connections/logs', methods=['GET'])
@jwt_required()
def get_connection_logs():
    if not is_admin():
        return jsonify({'error': 'Unauthorized access'}), 403
        
    try:
        # Get query parameters
        days = request.args.get('days', type=int)
        user_id = request.args.get('user_id', type=int)
        
        # Base query
        query = db.session.query(
            ConnectionLog, User.email, User.name
        ).join(User)
        
        # Apply filters
        if days:
            time_ago = datetime.utcnow() - timedelta(days=days)
            query = query.filter(ConnectionLog.created_at >= time_ago)
            
        if user_id:
            query = query.filter(ConnectionLog.user_id == user_id)
            
        # Get results ordered by date
        logs = query.order_by(ConnectionLog.created_at.desc()).all()
        
        return jsonify({
            'logs': [{
                **log.to_dict(),
                'user_email': email,
                'user_name': name
            } for log, email, name in logs]
        }), 200
        
    except Exception as e:
        print(f"Error getting connection logs: {str(e)}")
        return jsonify({'error': str(e)}), 500

@bp.route('/stats', methods=['GET'])
@jwt_required()
def get_admin_stats():
    if not is_admin():
        return jsonify({'error': 'Unauthorized access'}), 403
        
    try:
        # Overall statistics
        total_users = User.query.filter_by(is_admin=False).count()
        total_connections = ConnectionLog.query.count()
        total_credits_sold = db.session.query(db.func.sum(Credit.amount)).scalar() or 0
        
        # Today's statistics
        today = datetime.utcnow().date()
        today_connections = ConnectionLog.query.filter(
            db.func.date(ConnectionLog.created_at) == today
        ).count()
        
        today_credits = Credit.query.filter(
            db.func.date(Credit.purchased_at) == today
        ).count()
        
        # Active users (last 7 days)
        week_ago = datetime.utcnow() - timedelta(days=7)
        active_users = User.query.filter(
            User.last_login >= week_ago,
            User.is_admin == False
        ).count()
        
        return jsonify({
            'total_stats': {
                'users': total_users,
                'connections': total_connections,
                'credits_sold': total_credits_sold
            },
            'today_stats': {
                'connections': today_connections,
                'credits_purchased': today_credits
            },
            'active_users': active_users
        }), 200
        
    except Exception as e:
        print(f"Error getting admin stats: {str(e)}")
        return jsonify({'error': str(e)}), 500