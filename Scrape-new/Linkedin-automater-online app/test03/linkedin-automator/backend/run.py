# run.py
from app import create_app

app = create_app()

if __name__ == '__main__':
    print("\nStarting server...")
    print("Available routes:")
    for rule in app.url_map.iter_rules():
        print(f"{rule.endpoint}: {rule.rule}")
    print("\nServer running at: http://localhost:5001")
    
    app.run(debug=True, host='0.0.0.0', port=5001)