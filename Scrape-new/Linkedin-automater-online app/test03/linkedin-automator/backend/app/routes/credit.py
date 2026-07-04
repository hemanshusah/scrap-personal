# app/routes/credit.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime
from ..models import db
from ..models.credit import Credit
from ..models.user import User

bp = Blueprint('credit', __name__, url_prefix='/credit')

@bp.route('/test', methods=['GET'])
def test():
    return jsonify({"message": "Credit routes working"})

@bp.route('/purchase', methods=['POST'])
@jwt_required()
def purchase_credits():
    try:
        data = request.get_json()
        user_id = get_jwt_identity()
        
        if not data or 'amount' not in data:
            return jsonify({'error': 'Credit amount is required'}), 400
            
        amount = int(data['amount'])
        
        if amount not in [1000, 2000, 5000, 10000]:
            return jsonify({'error': 'Invalid credit amount. Choose from: 1000, 2000, 5000, 10000'}), 400
            
        price = (amount / 1000) * 500
        
        credit = Credit(user_id=user_id, amount=amount, price=price)
        db.session.add(credit)
        db.session.commit()
        
        return jsonify({
            'message': 'Credits purchased successfully',
            'credits': credit.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@bp.route('/balance', methods=['GET'])
@jwt_required()
def get_credit_balance():
    try:
        user_id = get_jwt_identity()
        
        active_credits = Credit.query.filter_by(
            user_id=user_id,
            status='active'
        ).all()
        
        total_remaining = 0
        credits_details = []
        
        for credit in active_credits:
            if datetime.utcnow() > credit.expires_at:
                credit.status = 'expired'
                continue
                
            total_remaining += credit.remaining
            credits_details.append(credit.to_dict())
        
        db.session.commit()
        
        return jsonify({
            'total_remaining': total_remaining,
            'credits_details': credits_details
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/history', methods=['GET'])
@jwt_required()
def get_credit_history():
    try:
        user_id = get_jwt_identity()
        all_credits = Credit.query.filter_by(user_id=user_id).order_by(Credit.purchased_at.desc()).all()
        
        return jsonify({
            'credit_history': [credit.to_dict() for credit in all_credits]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/credits/use', methods=['POST'])  # Changed route to be more explicit
@jwt_required()
def use_credits():
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        if not data or 'credits_to_use' not in data:
            return jsonify({'error': 'Credits amount to use is required'}), 400
            
        credits_to_use = int(data['credits_to_use'])
        
        # Get active credits
        active_credits = Credit.query.filter_by(
            user_id=user_id,
            status='active'
        ).filter(Credit.expires_at > datetime.utcnow()).order_by(Credit.expires_at.asc()).all()
        
        total_available = sum(credit.remaining for credit in active_credits)
        
        if total_available < credits_to_use:
            return jsonify({
                'error': 'Insufficient credits',
                'available': total_available,
                'required': credits_to_use
            }), 400
        
        remaining_to_use = credits_to_use
        
        for credit in active_credits:
            if remaining_to_use <= 0:
                break
                
            use_from_this = min(remaining_to_use, credit.remaining)
            credit.remaining -= use_from_this
            remaining_to_use -= use_from_this
            
            if credit.remaining == 0:
                credit.status = 'depleted'
        
        db.session.commit()
        
        return jsonify({
            'message': 'Credits used successfully',
            'credits_used': credits_to_use,
            'remaining_total': total_available - credits_to_use
        }), 200
        
    except Exception as e:
        db.session.rollback()
        print(f"Error using credits: {str(e)}")  # Debug print
        return jsonify({'error': str(e)}), 500

@bp.route('/check', methods=['POST'])
@jwt_required()
def check_credit_availability():
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        if not data or 'required_credits' not in data:
            return jsonify({'error': 'Required credits amount is needed'}), 400
            
        required_credits = int(data['required_credits'])
        
        active_credits = Credit.query.filter_by(
            user_id=user_id,
            status='active'
        ).filter(Credit.expires_at > datetime.utcnow()).all()
        
        total_available = sum(credit.remaining for credit in active_credits)
        
        return jsonify({
            'can_proceed': total_available >= required_credits,
            'credits_available': total_available,
            'credits_required': required_credits
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500