# extensions.py
# This file is kept simple since app.py handles most initialization directly

from flask_sqlalchemy import SQLAlchemy

# Database instance - mainly used by tasks.py
db = SQLAlchemy()
