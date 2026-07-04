# backend/app/routes/user.py
from flask import Blueprint, jsonify

bp = Blueprint('user', __name__, url_prefix='/user')

@bp.route('/test')
def test():
    return jsonify({"message": "User routes working"})