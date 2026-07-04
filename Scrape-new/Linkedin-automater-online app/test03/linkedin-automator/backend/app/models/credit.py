# app/models/credit.py
from . import db
from datetime import datetime, timedelta

class Credit(db.Model):
    __tablename__ = 'credit'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    remaining = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    purchased_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    transaction_id = db.Column(db.String(100), unique=True)
    status = db.Column(db.String(20), default='active')

    def __init__(self, user_id, amount, price):
        self.user_id = user_id
        self.amount = amount
        self.remaining = amount
        self.price = price
        self.purchased_at = datetime.utcnow()
        self.expires_at = self.purchased_at + timedelta(days=30)
        self.transaction_id = f"TXN_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{user_id}"

    def to_dict(self):
        return {
            'id': self.id,
            'amount': self.amount,
            'remaining': self.remaining,
            'price': self.price,
            'purchased_at': self.purchased_at.isoformat(),
            'expires_at': self.expires_at.isoformat(),
            'transaction_id': self.transaction_id,
            'status': self.status
        }