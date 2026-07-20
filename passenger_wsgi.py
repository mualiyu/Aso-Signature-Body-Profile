import os
import sys

# Passenger uses the application root as the working directory; make sure it is
# importable so `app.main` resolves.
sys.path.insert(0, os.path.dirname(__file__))

from a2wsgi import ASGIMiddleware  # noqa: E402
from app.main import app  # noqa: E402

# Passenger looks for a WSGI callable named `application`.
application = ASGIMiddleware(app)
