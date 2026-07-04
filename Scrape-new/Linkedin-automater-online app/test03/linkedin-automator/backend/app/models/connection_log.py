# app/models/connection.py
from . import db
from datetime import datetime

class ConnectionLog(db.Model):
    __tablename__ = 'connection_log'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    target_name = db.Column(db.String(100), nullable=False)
    target_profile_url = db.Column(db.String(255), nullable=False)
    target_designation = db.Column(db.String(100))
    target_company = db.Column(db.String(100))
    message_sent = db.Column(db.Text)
    connection_status = db.Column(db.String(20), default='pending')  # pending, accepted, ignored
    credits_used = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'target_name': self.target_name,
            'target_profile_url': self.target_profile_url,
            'target_designation': self.target_designation,
            'target_company': self.target_company,
            'message_sent': self.message_sent,
            'connection_status': self.connection_status,
            'credits_used': self.credits_used,
            'created_at': self.created_at.isoformat()
        }