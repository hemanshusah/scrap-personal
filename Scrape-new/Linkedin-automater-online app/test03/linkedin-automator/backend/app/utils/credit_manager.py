# app/utils/credit_manager.py
from datetime import datetime, timedelta
from ..models import db
from ..models.credit import Credit
from ..models.connection_log import ConnectionLog

class CreditManager:
    @staticmethod
    def check_credit_availability(user_id):
        """Check if user has available credits and hasn't exceeded monthly limit"""
        try:
            # Get active credits
            active_credits = Credit.query.filter_by(
                user_id=user_id,
                status='active'
            ).filter(Credit.expires_at > datetime.utcnow()).all()
            
            total_credits = sum(credit.remaining for credit in active_credits)
            
            # Check monthly limit
            month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            monthly_connections = ConnectionLog.query.filter(
                ConnectionLog.user_id == user_id,
                ConnectionLog.created_at >= month_start
            ).count()
            
            # Calculate daily limit based on remaining days in month
            days_in_month = (month_start.replace(month=month_start.month % 12 + 1) - timedelta(days=1)).day
            current_day = datetime.utcnow().day
            remaining_days = days_in_month - current_day + 1
            
            # If we have 1000 credits for the month, distribute them evenly
            daily_limit = min(30, (1000 - monthly_connections) // remaining_days if remaining_days > 0 else 0)
            
            # Get today's connections
            today = datetime.utcnow().date()
            today_connections = ConnectionLog.query.filter(
                ConnectionLog.user_id == user_id,
                db.func.date(ConnectionLog.created_at) == today
            ).count()
            
            return {
                'has_credits': total_credits > 0,
                'remaining_credits': total_credits,
                'monthly_limit': 1000,
                'monthly_used': monthly_connections,
                'daily_limit': daily_limit,
                'daily_used': today_connections,
                'can_connect': total_credits > 0 and today_connections < daily_limit
            }
            
        except Exception as e:
            print(f"Error checking credit availability: {str(e)}")
            return None

    @staticmethod
    def use_credit(user_id):
        """Use one credit for a connection"""
        try:
            # Get oldest active credit
            credit = Credit.query.filter_by(
                user_id=user_id,
                status='active'
            ).filter(Credit.expires_at > datetime.utcnow())\
              .order_by(Credit.expires_at.asc())\
              .first()
            
            if not credit or credit.remaining <= 0:
                return False, "No credits available"
                
            # Deduct credit
            credit.remaining -= 1
            if credit.remaining == 0:
                credit.status = 'depleted'
                
            db.session.commit()
            return True, "Credit used successfully"
            
        except Exception as e:
            db.session.rollback()
            return False, str(e)

    @staticmethod
    def check_cooldown(user_id):
        """Check if user is in cooldown period"""
        try:
            # Check last 12 hours
            cooldown_start = datetime.utcnow() - timedelta(hours=12)
            recent_connections = ConnectionLog.query.filter(
                ConnectionLog.user_id == user_id,
                ConnectionLog.created_at >= cooldown_start
            ).count()
            
            if recent_connections >= 30:
                next_available = cooldown_start + timedelta(hours=18)  # 6 hour cooldown
                return False, next_available
                
            return True, None
            
        except Exception as e:
            print(f"Error checking cooldown: {str(e)}")
            return False, None