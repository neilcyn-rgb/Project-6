"""
Flask web application for the Gray Zone Monitor dashboard.

Serves the interactive dashboard at http://localhost:5000
"""

import sys
from pathlib import Path

# Ensure project root is on the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from flask import Flask


def create_app(enable_scheduler: bool = True):
    """Flask application factory."""
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).parent / 'templates'),
        static_folder=str(Path(__file__).parent / 'static'),
    )

    app.config['SECRET_KEY'] = 'grayzone-dashboard-local'

    # Register blueprints
    from web.routes.dashboard import dashboard_bp
    from web.routes.maps import maps_bp
    from web.routes.api import api_bp

    from web.routes.events import events_bp
    from web.routes.narratives import narratives_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(maps_bp, url_prefix='/map')
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(events_bp)
    app.register_blueprint(narratives_bp)

    # Initialize APScheduler for automatic collection
    if enable_scheduler:
        try:
            from web.scheduler import init_scheduler, get_scheduler_status, get_collection_log
            scheduler = init_scheduler(app)
            if scheduler:
                print("  Automatic collection scheduler enabled")
        except ImportError:
            print("  Scheduler not available (install apscheduler)")
        except Exception as e:
            print(f"  Scheduler init error: {e}")

    # Scheduler status API endpoint
    @app.route('/api/scheduler/status')
    def scheduler_status():
        from flask import jsonify
        try:
            from web.scheduler import get_scheduler_status, get_collection_log
            status = get_scheduler_status()
            status['recent_log'] = get_collection_log(limit=10)
            return jsonify(status)
        except Exception as e:
            return jsonify({'error': str(e), 'running': False})

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(host='127.0.0.1', port=5000, debug=True)
