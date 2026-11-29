"""
Camarines Norte Climate–Palay Simulator
Flask entry point: creates the app, registers the API routes and serves the page.

Run:
    python app.py
Then open http://127.0.0.1:5000 in your browser.
"""

import os

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

# API route blueprints (one per file in routes/)
from routes.simulate import bp as simulate_bp     # POST /api/simulate
from routes.history import bp as history_bp       # GET  /api/history
from routes.weather import bp as weather_bp       # POST /api/weather
from routes.data_edit import bp as data_edit_bp   # POST /api/data, POST /api/data/restore

# Shared model state (built once from the paper data when the app starts)
from simulator import model


def create_app() -> Flask:
    """Application factory: builds and configures the Flask app."""
    app = Flask(__name__, static_folder="static", template_folder="templates")

    # ---------- configuration ----------
    app.config.update(
        JSON_SORT_KEYS=False,                       # keep result order as built
        SEND_FILE_MAX_AGE_DEFAULT=0,                # no stale CSS/JS while developing
        MC_DRAWS=int(os.getenv("MC_DRAWS", 10000)),        # Monte Carlo draws (K)
        MC_DRAWS_DRAG=int(os.getenv("MC_DRAWS_DRAG", 2000)),  # lighter draws while dragging a slider
        MC_SEED=int(os.getenv("MC_SEED", 2026)),           # fixed seed, same as the HTML version
        WEATHER_TIMEOUT=int(os.getenv("WEATHER_TIMEOUT", 20)),  # seconds for Open-Meteo requests
    )

    # Build the regression models and baseline simulations once at start-up
    model.build(seed=app.config["MC_SEED"], draws=app.config["MC_DRAWS"])

    # ---------- page ----------
    @app.route("/")
    def index():
        """Serves the single page with the three tabs."""
        return render_template("index.html")

    @app.route("/api/health")
    def health():
        """Quick check that the server and the model are ready."""
        return jsonify(status="ok", draws=app.config["MC_DRAWS"], seed=model.current_seed())

    # ---------- API routes ----------
    app.register_blueprint(simulate_bp, url_prefix="/api")
    app.register_blueprint(history_bp, url_prefix="/api")
    app.register_blueprint(weather_bp, url_prefix="/api")
    app.register_blueprint(data_edit_bp, url_prefix="/api")

    # ---------- errors ----------
    @app.errorhandler(HTTPException)
    def http_error(e: HTTPException):
        """API calls get JSON errors; normal pages get the default HTML error."""
        if request.path.startswith("/api/"):
            return jsonify(error=e.name, message=e.description), e.code
        return e

    @app.errorhandler(ValueError)
    def bad_value(e: ValueError):
        """Bad input from the sliders, boxes or data table (e.g. text instead of a number)."""
        return jsonify(error="Invalid input", message=str(e)), 400

    @app.errorhandler(Exception)
    def server_error(e: Exception):
        """Anything unexpected: log it and return a readable message."""
        app.logger.exception(e)
        if request.path.startswith("/api/"):
            return jsonify(error="Server error", message="Something went wrong on the server."), 500
        return "Server error", 500

    return app


app = create_app()

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_DEBUG", "1") == "1"
    print(f"\n  Camarines Norte simulator running at http://{host}:{port}\n")
    app.run(host=host, port=port, debug=debug)
