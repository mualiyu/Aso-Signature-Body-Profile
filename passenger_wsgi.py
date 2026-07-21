import os
import sys

# Passenger runs from the application root; make it importable so `app.main`
# resolves regardless of the current working directory.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from a2wsgi import ASGIMiddleware  # noqa: E402
from app.main import app  # noqa: E402

# Passenger looks for a WSGI callable named `application`. This service is ASGI
# (FastAPI), so we bridge ASGI -> WSGI with a2wsgi (see requirements.txt).
application = ASGIMiddleware(app)
