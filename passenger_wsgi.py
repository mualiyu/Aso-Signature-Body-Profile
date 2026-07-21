import os
import sys

# Passenger/lswsgi runs from the application root; make it importable so
# `app.main` resolves regardless of the current working directory.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.main import app  # noqa: E402
from app.asgi_wsgi import to_wsgi  # noqa: E402

# lswsgi (cPanel/LiteSpeed) expects a plain, blocking WSGI callable named
# `application`. `to_wsgi` runs the ASGI (FastAPI) app to completion per request
# with no persistent event loop, which lswsgi handles cleanly (a2wsgi did not).
application = to_wsgi(app)
