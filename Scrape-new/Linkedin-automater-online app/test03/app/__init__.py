from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from config import Config

db = SQLAlchemy()
jwt = JWTManager()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    db.init_app(app)
    jwt.init_app(app)
    
    with app.app_context():
        # Import routes
        from app.routes import auth, user, admin
        app.register_blueprint(auth.bp)
        app.register_blueprint(user.bp)
        app.register_blueprint(admin.bp)
        
        # Create database tables
        db.create_all()
        
    return app