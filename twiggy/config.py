import os,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load_dotenv():
    f=ROOT/".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line=line.strip()
            if line and not line.startswith("#") and "=" in line:
                k,v=line.split("=",1);os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))
load_dotenv()
CONFIG=json.loads((ROOT/"contracts/simulation-config.json").read_text(encoding="utf-8"))
DB_PATH=os.environ.get("TWIGGY_DB",str(ROOT/"state/twiggy.sqlite3"))
DATABASE_URL=os.environ.get("DATABASE_URL","").strip()
DB_BACKEND="postgresql" if DATABASE_URL else "sqlite"
if os.getenv("TWIGGY_REQUIRE_DATABASE")=="1" and not DATABASE_URL:raise RuntimeError("DATABASE_URL is required for hosted persistent PostgreSQL.")
PORT=int(os.environ.get("PORT","8000"))
MCP_URL=os.environ.get("MCP_INTERNAL_URL",f"http://127.0.0.1:{PORT}/mcp")
PUBLIC_ORIGIN=(os.environ.get("PUBLIC_ORIGIN") or os.environ.get("RENDER_EXTERNAL_URL") or f"http://localhost:{PORT}").rstrip("/")
COOKIE_SECURE=os.environ.get("COOKIE_SECURE","1" if PUBLIC_ORIGIN.startswith("https://") else "0")=="1"
SIM_SPEED=max(0.01,float(os.environ.get("SIM_SPEED","1")))
LLM_KEY=os.environ.get("LLM_API_KEY","")
LLM_MODEL=os.environ.get("LLM_MODEL","")
LLM_BASE=os.environ.get("LLM_BASE_URL","https://api.openai.com/v1").rstrip("/")
MODE="llm" if LLM_KEY and LLM_MODEL else "deterministic"
