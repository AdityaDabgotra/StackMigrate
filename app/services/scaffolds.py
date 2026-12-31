"""Fresh target workspaces. These files are deterministic and never model-written."""

_PYTHON_BOOT = '''from importlib import import_module
from pathlib import Path

'''
_PYTHON_ROUTES = '''
for path in sorted(Path(__file__).with_name("{directory}").glob("*.py")):
    if path.name != "__init__.py":
        module = import_module(f"app.{directory}.{{path.stem}}")
        app.{register}(module.{export})
'''

SCAFFOLDS = {
    "fastapi": {
        "requirements.txt": "fastapi>=0.115\nuvicorn[standard]>=0.32\npydantic>=2.9\npydantic-settings>=2.6\n"
                            "sqlalchemy>=2.0\npytest>=8.3\nhttpx>=0.27\n",
        "app/__init__.py": "",
        "app/main.py": _PYTHON_BOOT + '''from fastapi import FastAPI

app = FastAPI()


@app.get("/health")
async def health():
    return {"status": "ok"}
''' + _PYTHON_ROUTES.format(directory="routers", register="include_router", export="router"),
        "tests/__init__.py": "",
        "tests/test_health.py": '''from fastapi.testclient import TestClient

from app.main import app


def test_health():
    assert TestClient(app).get("/health").status_code == 200
''',
    },
    "flask": {
        "requirements.txt": "Flask>=3.1,<4\npytest>=8.3\n",
        "app/__init__.py": "",
        "app/main.py": _PYTHON_BOOT + '''from flask import Flask

app = Flask(__name__)


@app.get("/health")
def health():
    return {"status": "ok"}
''' + _PYTHON_ROUTES.format(directory="routes", register="register_blueprint", export="bp"),
        "tests/test_health.py": '''from app.main import app


def test_health():
    assert app.test_client().get("/health").status_code == 200
''',
    },
    "express": {
        "package.json": '{"name":"migrated-api","private":true,"scripts":{"test":"node --test",'
                        '"start":"node src/app.js"},"dependencies":{"express":"^5.1.0"}}\n',
        "src/app.js": '''const express = require("express");
const fs = require("node:fs");
const path = require("node:path");
const app = express();
app.use(express.json());
app.get("/health", (req, res) => res.json({status: "ok"}));
const routes = path.join(__dirname, "routes");
if (fs.existsSync(routes)) {
  for (const file of fs.readdirSync(routes).sort()) {
    if (file.endsWith(".js")) app.use(require(path.join(routes, file)));
  }
}
module.exports = app;
if (require.main === module) app.listen(Number(process.env.PORT || 3000));
''',
        "test/health.test.js": '''const test = require("node:test");
const assert = require("node:assert/strict");
const app = require("../src/app");

test("health", async t => {
  const server = app.listen(0, "127.0.0.1");
  t.after(() => server.close());
  await require("node:events").once(server, "listening");
  const res = await fetch("http://127.0.0.1:" + server.address().port + "/health");
  assert.equal(res.status, 200);
});
''',
    },
}
