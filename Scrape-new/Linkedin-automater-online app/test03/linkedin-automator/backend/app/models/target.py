# app/models/target.py
from . import db
from datetime import datetime

class SavedSearch(db.Model):
    __tablename__ = 'saved_search'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    keywords = db.Column(db.String(255), nullable=False)
    location = db.Column(db.String(100))
    industry = db.Column(db.String(100))
    company = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'keywords': self.keywords,
            'location': self.location,
            'industry': self.industry,
            'company': self.company,
            'created_at': self.created_at.isoformat()
        }

class TargetProfile(db.Model):
    __tablename__ = 'target_profile'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    search_id = db.Column(db.Integer, db.ForeignKey('saved_search.id'))
    profile_url = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(100))
    title = db.Column(db.String(100))
    company = db.Column(db.String(100))
    location = db.Column(db.String(100))
    connection_status = db.Column(db.String(20), default='pending')  # pending, connected, failed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'profile_url': self.profile_url,
            'name': self.name,
            'title': self.title,
            'company': self.company,
            'location': self.location,
            'connection_status': self.connection_status,
            'created_at': self.created_at.isoformat()
        }