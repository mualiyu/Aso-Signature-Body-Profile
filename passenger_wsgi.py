"""Passenger (WSGI) entry point for cPanel "Setup Python App" deployments.

cPanel/Passenger speaks WSGI, but this service is an ASGI (FastAPI) app, so we
wrap it with a2wsgi's ASGIMiddleware (a tiny pure-Python bridge, pinned in
requirements.txt). Local dev and Docker still use uvicorn directly and ignore
this file.

In the cPanel Python App form set:
    Application startup file : passenger_wsgi.py
    Application Entry point  : application
"""

import os
import sys

# Passenger uses the application root as the working directory; make sure it is
# importable so `app.main` resolves.
sys.path.insert(0, os.path.dirname(__file__))

from a2wsgi import ASGIMiddleware  # noqa: E402
from app.main import app  # noqa: E402

# Passenger looks for a WSGI callable named `application`.
application = ASGIMiddleware(app)
