# app/models/search_criteria.py
from . import db
from datetime import datetime

class SearchCriteria(db.Model):
    __tablename__ = 'search_criteria'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    keywords = db.Column(db.String(255), nullable=False)
    location = db.Column(db.String(100))
    industry = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_run_at = db.Column(db.DateTime)

    def to_dict(self):
        return {
            'id': self.id,
            'keywords': self.keywords,
            'location': self.location,
            'industry': self.industry,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat(),
            'last_run_at': self.last_run_at.isoformat() if self.last_run_at else None
        }