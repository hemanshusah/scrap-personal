# app/routes/target.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime
from ..models import db
import time
import random
from ..models.target import SavedSearch, TargetProfile
from ..utils.linkedin_automation import LinkedInAutomation

bp = Blueprint('target', __name__, url_prefix='/target')

linkedin_automation = LinkedInAutomation()

@bp.route('/search', methods=['POST'])
@jwt_required()
def save_search():
    try:
        data = request.get_json()
        user_id = get_jwt_identity()
        
        if not data or 'keywords' not in data:
            return jsonify({'error': 'Keywords are required'}), 400
            
        # Save the search criteria
        search = SavedSearch(
            user_id=user_id,
            keywords=data.get('keywords'),
            location=data.get('location'),
            industry=data.get('industry'),
            company=data.get('company')
        )
        
        db.session.add(search)
        db.session.commit()
        
        return jsonify({
            'message': 'Search saved successfully',
            'search': search.to_dict(),
            'search_id': search.id
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@bp.route('/search/<int:search_id>/find-profiles', methods=['POST'])
@jwt_required()
def find_profiles(search_id):
    try:
        user_id = get_jwt_identity()
        
        # Get saved search
        search = SavedSearch.query.filter_by(id=search_id, user_id=user_id).first()
        if not search:
            return jsonify({'error': 'Search not found'}), 404
            
        # Start the search
        try:
            profiles = linkedin_automation.search_profiles(
                keywords=search.keywords,
                location=search.location
            )
            
            # Save profiles
            saved_profiles = []
            for profile_data in profiles:
                # Check if profile already exists
                existing = TargetProfile.query.filter_by(
                    user_id=user_id,
                    profile_url=profile_data['profile_url']
                ).first()
                
                if not existing:
                    profile = TargetProfile(
                        user_id=user_id,
                        search_id=search_id,
                        profile_url=profile_data['profile_url'],
                        name=profile_data.get('name', ''),
                        title=profile_data.get('title', ''),
                        company=profile_data.get('company', ''),
                        location=profile_data.get('location', ''),
                        connection_status='pending'
                    )
                    db.session.add(profile)
                    saved_profiles.append(profile)
            
            db.session.commit()
            
            return jsonify({
                'message': f'Found {len(profiles)} profiles, saved {len(saved_profiles)} new ones',
                'total_found': len(profiles),
                'new_saved': len(saved_profiles),
                'profiles': [p.to_dict() for p in saved_profiles]
            }), 200
            
        except Exception as e:
            return jsonify({'error': f'Search failed: {str(e)}'}), 500
            
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@bp.route('/profiles/pending', methods=['GET'])
@jwt_required()
def get_pending_profiles():
    try:
        user_id = get_jwt_identity()
        
        # Get pending connection profiles
        pending_profiles = TargetProfile.query.filter_by(
            user_id=user_id,
            connection_status='pending'
        ).order_by(TargetProfile.created_at.desc()).all()
        
        return jsonify({
            'pending_profiles': [profile.to_dict() for profile in pending_profiles]
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/connect-all', methods=['POST'])
@jwt_required()
def connect_to_saved_profiles():
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        
        if not data or 'message_template' not in data:
            return jsonify({'error': 'Message template is required'}), 400
            
        # Get pending profiles
        pending_profiles = TargetProfile.query.filter_by(
            user_id=user_id,
            connection_status='pending'
        ).order_by(TargetProfile.created_at.asc()).limit(30).all()  # Limit to LinkedIn's daily limit
        
        if not pending_profiles:
            return jsonify({'message': 'No pending profiles to connect'}), 200
            
        connected = []
        failed = []
        
        for profile in pending_profiles:
            try:
                # Get detailed profile info
                profile_info = linkedin_automation.get_profile_info(profile.profile_url)
                if not profile_info:
                    profile.connection_status = 'failed'
                    failed.append(profile.profile_url)
                    continue
                
                # Format connection message
                message = data['message_template'].replace('{name}', profile_info['name'])
                
                # Send connection request
                if linkedin_automation.send_connection_request(profile.profile_url, message):
                    profile.connection_status = 'requested'
                    connected.append(profile.to_dict())
                else:
                    profile.connection_status = 'failed'
                    failed.append(profile.profile_url)
                
                # Add some delay between requests
                time.sleep(random.uniform(30, 60))  # Random delay between 30-60 seconds
                
            except Exception as e:
                print(f"Error connecting to profile {profile.profile_url}: {str(e)}")
                profile.connection_status = 'failed'
                failed.append(profile.profile_url)
        
        db.session.commit()
        
        return jsonify({
            'message': f'Connection process completed',
            'connected': len(connected),
            'failed': len(failed),
            'successful_connections': connected,
            'failed_profiles': failed
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500