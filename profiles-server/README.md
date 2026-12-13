# Profiles Server

Backend for the Profiles (Досье) Android app: accounts, login sessions and cloud sync of each user's data (groups, custom fields, people and their photos).

## Stack

* Flask
* Flask-SQLAlchemy
* SQLite

## How sync works

* The server is the main copy of each user's data
* A phone sends its changes as **blocks**: one block = all changes of one user action (save, delete, revert…)
* Blocks are applied **whole**, ordered by the time of their last change. If an older block arrives late, the data is rebuilt by replaying all blocks in that order
* Every accepted block raises the user's **revision**. A phone compares it with its last pulled revision to know if the server has new data
* Photos are compressed on the phone and stored by the sha256 of their bytes, so the same photo is never uploaded twice

## Endpoints

All endpoints except `health`, `register` and `login` need `Authorization: Bearer <token>`.

* `GET /api/health` – is the server alive
* `POST /api/auth/register` – create an account, returns a token
* `POST /api/auth/login` – sign in, returns a token
* `POST /api/auth/logout` – end this session
* `GET /api/auth/me` – profile and backup summary
* `GET /api/sync/status` – current revision and last update time
* `POST /api/sync/push` – send change blocks
* `GET /api/sync/pull?since=<revision>` – the whole current data (or `"changed": false`)
* `POST /api/photos/missing` – which photos the server doesn't have
* `PUT /api/photos/<sha256>` – upload a JPEG photo
* `GET /api/photos/<sha256>` – download a photo

Full reference: [docs/API.md](docs/API.md). Postman collection: `postman/Profiles-Server.postman_collection.json`.

## Running instructions

### Locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python wsgi.py
```

Open `http://localhost:8000/api/health`

Tests: `pip install pytest`, then `pytest`

### PythonAnywhere

1. Upload the project to `/home/<username>/profiles-server`
2. In a Bash console:

```bash
mkvirtualenv --python=python3.13 profiles
pip install -r ~/profiles-server/requirements.txt
```

3. **Web** tab → **Add a new web app** → **Manual configuration** → Python 3.13
4. **Virtualenv**: `/home/<username>/.virtualenvs/profiles`
5. **WSGI configuration file** – replace everything with (no spaces at the start of lines):

```python
import sys

path = "/home/<username>/profiles-server"
if path not in sys.path:
    sys.path.insert(0, path)

from wsgi import app as application
```

6. **Reload**, then open `https://<username>.pythonanywhere.com/api/health`

The database and photos are stored in `instance/` and are not in git.
