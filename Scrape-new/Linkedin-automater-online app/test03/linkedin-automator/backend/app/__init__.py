# app/__init__.py
from flask import Flask
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from .models import db
from .models.user import User
from .models.credit import Credit
from .models.connection_log import ConnectionLog
from .models.target import TargetProfile
from .models.search_criteria import SearchCriteria

jwt = JWTManager()

def create_app():
    app = Flask(__name__)
    
    # Enable CORS
    CORS(app)
    
    # Config
    app.config.update(
        SECRET_KEY='your-secret-key',
        SQLALCHEMY_DATABASE_URI='sqlite:///linkedin_automator.db',
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JWT_SECRET_KEY='jwt-secret-key',
        JWT_ACCESS_TOKEN_EXPIRES=24*3600,
        WTF_CSRF_ENABLED=False
    )
    
    # Initialize extensions
    db.init_app(app)
    jwt.init_app(app)
    
    with app.app_context():
        # Import routes
        from .routes.auth import bp as auth_bp
        from .routes.credit import bp as credit_bp
        from .routes.linkedin import bp as linkedin_bp
        from .routes.target import bp as target_bp
        from .routes.automation import bp as automation_bp
        from .routes.admin import bp as admin_bp  # Make sure this is imported
        from .routes.dashboard import bp as dashboard_bp
        
        # Register blueprints
        app.register_blueprint(auth_bp)
        app.register_blueprint(credit_bp)
        app.register_blueprint(linkedin_bp)
        app.register_blueprint(target_bp)
        app.register_blueprint(automation_bp)
        app.register_blueprint(admin_bp)  # Make sure this is registered
        app.register_blueprint(dashboard_bp)
        
        # Create database tables
        db.create_all()
        
        # Create admin user if doesn't exist
        admin_email = "admin@example.com"
        admin_user = User.query.filter_by(email=admin_email).first()
        if not admin_user:
            admin_user = User(
                email=admin_email,
                name="Admin User",
                phone="1234567890",
                organization="Admin Org",
                designation="Administrator",
                purpose="System Administration",
                is_admin=True
            )
            admin_user.set_password("admin123")
            db.session.add(admin_user)
            db.session.commit()
        
        print("\nRegistered Routes:")
        for rule in app.url_map.iter_rules():
            print(f"{rule.endpoint}: {rule.rule}")
            
    return app