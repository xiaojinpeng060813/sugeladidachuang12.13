from flask import current_app
from werkzeug.exceptions import HTTPException


def handle_error(exc):
    if isinstance(exc, HTTPException):
        response = exc.get_response()
        response.set_data(current_app.json.dumps({"error": exc.name}))
        response.content_type = "application/json"
        return response
    current_app.logger.error("Unhandled exception %s", type(exc).__name__)
    return {"error": "Internal Server Error"}, 500
