import os, re, base64, ipaddress, socket, sqlite3, secrets, json
from urllib.parse import urlparse
from contextlib import closing
import httpx
from fastapi import FastAPI, HTTPException, Header, Depends, Query
from fastapi.responses import PlainTextResponse, HTMLResponse
from pydantic import BaseModel, HttpUrl

APP_NAME = "JVC Multi-Server Subscription"
DB_PATH = os.getenv("DB_PATH", "data.db")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
app = FastAPI(title=APP_NAME)

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.on_event("startup")
def startup():
    with closing(db()) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS sources(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, url TEXT NOT NULL, country TEXT DEFAULT '',
            tier TEXT DEFAULT 'Free', enabled INTEGER DEFAULT 1
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS subscriptions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT NOT NULL, token TEXT UNIQUE NOT NULL,
            tier TEXT DEFAULT 'Free', enabled INTEGER DEFAULT 1
        )""")
        c.commit()

def admin_auth(x_admin_token: str = Header(default="")):
    if not ADMIN_TOKEN or not secrets.compare_digest(x_admin_token, ADMIN_TOKEN):
        raise HTTPException(401, "Admin token មិនត្រឹមត្រូវ")

class SourceIn(BaseModel):
    name: str
    url: HttpUrl
    country: str = ""
    tier: str = "Free"

class SubIn(BaseModel):
    label: str
    tier: str = "Free"

def validate_public_url(url: str):
    p = urlparse(url)
    if p.scheme != "https" or not p.hostname:
        raise HTTPException(400, "ត្រូវប្រើ URL HTTPS")
    try:
        infos = socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if not ip.is_global:
                raise HTTPException(400, "URL ទៅកាន់ private/local network មិនអនុញ្ញាត")
    except socket.gaierror:
        raise HTTPException(400, "មិនអាចស្វែងរក Domain បាន")

def decode_feed(raw: str):
    raw = raw.strip().lstrip("\\ufeff")
    if not raw:
        return []
    # Feed may be plain links or a Base64-encoded list.
    candidates = [raw]
    compact = re.sub(r"\s+", "", raw)
    if compact and re.fullmatch(r"[A-Za-z0-9_+/=-]+", compact):
        try:
            decoded = base64.b64decode(compact + "=" * (-len(compact) % 4)).decode("utf-8", "ignore")
            if decoded.strip():
                candidates.insert(0, decoded)
        except Exception:
            pass
    for candidate in candidates:
        lines = [x.strip() for x in candidate.splitlines() if x.strip()]
        links = [x for x in lines if re.match(r"^(vless|vmess|trojan|ss|socks|http)://", x, re.I)]
        if links:
            return links
    return []

async def fetch_source(url: str):
    validate_public_url(url)
    async with httpx.AsyncClient(timeout=15, follow_redirects=False, headers={"User-Agent":"JVC-Subscription/1.0"}) as client:
        response = await client.get(url)
        response.raise_for_status()
        if len(response.content) > 2_000_000:
            raise HTTPException(413, "Source ធំពេក")
        return decode_feed(response.text)

def unique_links(links):
    seen, out = set(), []
    for link in links:
        key = link.strip()
        if key and key not in seen:
            seen.add(key)
            out.append(key)
    return out

@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse("""<!doctype html><html lang="km"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>JVC Subscription</title><style>
body{font-family:system-ui;background:#0b1020;color:#eef2ff;margin:0;padding:22px}main{max-width:850px;margin:auto}
.card{background:#151d32;padding:18px;border-radius:15px;margin:14px 0}input,select,button{box-sizing:border-box;width:100%;padding:12px;margin:6px 0;border-radius:9px;border:1px solid #35415d;background:#0c1427;color:white}
button{background:#7048e8;border:0;font-weight:bold}small{color:#aab5ce}.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}@media(max-width:600px){.grid{grid-template-columns:1fr}}
pre{white-space:pre-wrap;overflow-wrap:anywhere}
</style><main><h1>JVC Multi-Server Subscription</h1><p>គ្រប់គ្រង Source URL និងបង្កើត Subscription សម្រាប់ V2BOX</p>
<div class="card"><h2>Admin Login</h2><input id="token" placeholder="ADMIN_TOKEN" type="password"><button onclick="login()">ចូលប្រើ</button><small id="status">Token រក្សាទុកតែក្នុង browser នេះ</small></div>
<div id="panel" hidden>
<div class="card"><h2>បន្ថែម Source URL</h2><input id="sname" placeholder="ឈ្មោះ Source"><input id="surl" placeholder="https://.../subscription.txt"><div class="grid"><input id="country" placeholder="ប្រទេស ឧ. KH / SG"><select id="stier"><option>Free</option><option>Premium</option></select></div><button onclick="addSource()">បន្ថែម URL</button></div>
<div class="card"><h2>បង្កើត Subscription</h2><input id="label" placeholder="ឈ្មោះ Subscription"><select id="tier"><option>Free</option><option>Premium</option></select><button onclick="createSub()">បង្កើត Subscription URL</button><pre id="created"></pre></div>
<div class="card"><h2>Sources</h2><button onclick="loadSources()">Refresh</button><div id="sources"></div></div>
<div class="card"><h2>Subscriptions</h2><button onclick="loadSubs()">Refresh</button><div id="subs"></div></div>
</div></main><script>
let admin="";
async function api(path,method="GET",body=null){let r=await fetch(path,{method,headers:{"Content-Type":"application/json","X-Admin-Token":admin},body:body?JSON.stringify(body):null});let d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.detail||"Request error");return d}
async function login(){admin=document.getElementById("token").value;try{await loadSources();document.getElementById("panel").hidden=false;document.getElementById("status").textContent="បានចូល Admin";}catch(e){document.getElementById("status").textContent=e.message}}
async function addSource(){try{await api("/api/sources","POST",{name:sname.value,url:surl.value,country:country.value,tier:stier.value});sname.value="";surl.value="";await loadSources()}catch(e){alert(e.message)}}
async function loadSources(){let a=await api("/api/sources");sources.innerHTML=a.map(x=>`<p>${x.id}. ${esc(x.name)} — ${esc(x.country)} / ${esc(x.tier)} <button onclick="delSource(${x.id})">លុប</button></p>`).join("")||"គ្មាន Source"}
async function delSource(id){try{await api("/api/sources/"+id,"DELETE");await loadSources()}catch(e){alert(e.message)}}
async function createSub(){try{let x=await api("/api/subscriptions","POST",{label:label.value,tier:tier.value});created.textContent=x.url;await loadSubs()}catch(e){alert(e.message)}}
async function loadSubs(){let a=await api("/api/subscriptions");subs.innerHTML=a.map(x=>`<p>${esc(x.label)} (${esc(x.tier)}) — ${x.enabled?"Active":"Disabled"} <button onclick="delSub(${x.id})">លុប</button></p>`).join("")||"គ្មាន Subscription"}
async function delSub(id){try{await api("/api/subscriptions/"+id,"DELETE");await loadSubs()}catch(e){alert(e.message)}}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
</script></html>""")

@app.get("/health")
def health():
    return {"status":"ok","app":APP_NAME}

@app.get("/api/sources")
def list_sources(_: None = Depends(admin_auth)):
    with closing(db()) as c:
        rows = c.execute("SELECT id,name,country,tier,enabled FROM sources ORDER BY id DESC").fetchall()
    return [dict(x) for x in rows]

@app.post("/api/sources")
def add_source(data: SourceIn, _: None = Depends(admin_auth)):
    validate_public_url(str(data.url))
    with closing(db()) as c:
        cur = c.execute("INSERT INTO sources(name,url,country,tier) VALUES(?,?,?,?)",
                        (data.name.strip(),str(data.url),data.country.strip(),data.tier))
        c.commit()
        return {"id":cur.lastrowid,"message":"បានបន្ថែម Source"}

@app.delete("/api/sources/{source_id}")
def delete_source(source_id: int, _: None = Depends(admin_auth)):
    with closing(db()) as c:
        c.execute("DELETE FROM sources WHERE id=?",(source_id,))
        c.commit()
    return {"message":"បានលុប"}

@app.get("/api/subscriptions")
def list_subscriptions(_: None = Depends(admin_auth)):
    with closing(db()) as c:
        rows = c.execute("SELECT id,label,tier,enabled FROM subscriptions ORDER BY id DESC").fetchall()
    return [dict(x) for x in rows]

@app.post("/api/subscriptions")
def create_subscription(data: SubIn, _: None = Depends(admin_auth)):
    token = secrets.token_urlsafe(24)
    with closing(db()) as c:
        cur = c.execute("INSERT INTO subscriptions(label,token,tier) VALUES(?,?,?)",
                        (data.label.strip(),token,data.tier))
        c.commit()
    base = PUBLIC_BASE_URL or "https://YOUR-DOMAIN"
    return {"id":cur.lastrowid,"url":f"{base}/sub/{token}","warning":"កំណត់ PUBLIC_BASE_URL ក្នុង Secrets មុនចែក URL"}

@app.delete("/api/subscriptions/{sub_id}")
def delete_subscription(sub_id: int, _: None = Depends(admin_auth)):
    with closing(db()) as c:
        c.execute("DELETE FROM subscriptions WHERE id=?",(sub_id,))
        c.commit()
    return {"message":"បានលុប"}

@app.get("/sub/{token}", response_class=PlainTextResponse)
async def subscription(token: str, country: str = Query(default="", max_length=12)):
    with closing(db()) as c:
        sub = c.execute("SELECT * FROM subscriptions WHERE token=? AND enabled=1",(token,)).fetchone()
        if not sub:
            raise HTTPException(404,"Subscription មិនមាន ឬត្រូវបានបិទ")
        if sub["tier"] == "Premium":
            tier_clause = "tier IN ('Free','Premium','All')"
        else:
            tier_clause = "tier IN ('Free','All')"
        if country.strip():
            sources = c.execute(f"SELECT url FROM sources WHERE enabled=1 AND {tier_clause} AND upper(country)=upper(?) ORDER BY country,id",(country.strip(),)).fetchall()
        else:
            sources = c.execute(f"SELECT url FROM sources WHERE enabled=1 AND {tier_clause} ORDER BY country,id").fetchall()
    links=[]
    for src in sources:
        try:
            links.extend(await fetch_source(src["url"]))
        except Exception:
            # A failed upstream is skipped; do not expose its URL to clients.
            continue
    links = unique_links(links)
    if not links:
        raise HTTPException(503,"មិនមាន Server Link ដែលអាចប្រើបាន")
    payload = base64.b64encode("\\n".join(links).encode()).decode()
    return PlainTextResponse(payload,headers={
        "Cache-Control":"no-store",
        "Profile-Title":sub["label"],
        "profile-update-interval":"6",
        "Subscription-Userinfo":"upload=0; download=0; total=0; expire=0"
    })
