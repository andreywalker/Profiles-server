import os


class Config:
    # SQLite file in instance/ by default (works on PythonAnywhere's free plan).
    # Set DATABASE_URL to use another database.
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    MAX_CONTENT_LENGTH = 5 * 1024 * 1024      # biggest request body: 5 MB
    MAX_PHOTO_BYTES = 1 * 1024 * 1024         # one compressed photo: 1 MB
    MAX_BLOCKS_PER_PUSH = 500
