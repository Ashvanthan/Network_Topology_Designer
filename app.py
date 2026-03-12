import os
import json
import re
from fastapi import FastAPI, File, UploadFile, Request
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.templating import Jinja2Templates
import ollama
from GetInfo import GetInfo
from IPCalculator import SubnetCalculator, InfrastructurePlanner
app = FastAPI(title="NeuroNet Planner")
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
templates = Jinja2Templates(directory="templates")
def ask_ai(company, budget, employees, depts, infra):
    sys_msg = """
You are a senior network architect and IT infrastructure advisor.

Rules for device sizing:
- 1 router per 200 users (minimum 1)
- 1 switch (48-port) per 40 hosts (minimum 1)
- 1 firewall for internet-facing networks; 2 if redundancy needed
- 1 wireless AP per 25 users

Cost benchmarks (USD):
- Enterprise router  : $800
- 48-port switch     : $400
- Firewall appliance : $1,200
- Wireless AP        : $250
- VPN gateway        : $1,500

Your task:
1. Calculate minimum routers, switches, firewalls needed.
2. Estimate total hardware cost.
3. Decide if the budget is feasible.
4. If NOT feasible, say "This budget is NOT feasible" and give minimum required.
5. Give exactly 3 short optimisation tips.

Return ONLY valid JSON, no extra text, no markdown:
{
  "routers": <integer>,
  "switches": <integer>,
  "firewalls": <integer>,
  "estimated_cost_usd": <number>,
  "is_feasible": <true|false>,
  "minimum_budget_usd": <number>,
  "status": "<one sentence>",
  "tips": ["<tip1>", "<tip2>", "<tip3>"]
}
"""
    total_hosts = sum(d.get("hosts", 0) for d in depts)
    user_msg = f"""
Company        : {company}
Budget (USD)   : {budget}
Employees      : {employees}
Total Hosts    : {total_hosts}
Departments    : {json.dumps(depts, indent=2)}
Pre-calculated:
  Routers      : {infra.get('routers')}
  Switches     : {infra.get('switches')}
  Firewalls    : {infra.get('firewalls')}
  Access Points: {infra.get('access_points')}
  Est. Cost    : {infra.get('estimated_hardware_cost_usd')}
"""
    try:
        res = ollama.chat(
            model="llama3",
            messages=[
                {"role": "system", "content": sys_msg},
                {"role": "user",   "content": user_msg},
            ]
        )
        txt = res["message"]["content"]
        start = txt.find("{")
        end   = txt.rfind("}") + 1
        if start == -1 or end == 0:
            raise ValueError("no json found")
        return json.loads(txt[start:end])
    except Exception as e:
        cost = infra.get("estimated_hardware_cost_usd", 0)
        return {
            "routers":            infra.get("routers", 0),
            "switches":           infra.get("switches", 0),
            "firewalls":          infra.get("firewalls", 0),
            "estimated_cost_usd": cost,
            "is_feasible":        budget >= cost if budget else False,
            "minimum_budget_usd": cost,
            "status":             f"AI offline - using rule-based estimate. ({e})",
            "tips": [
                "Consider managed switches to reduce per-port cost.",
                "Use a UTM appliance to combine firewall and IDS.",
                "Virtualise servers where possible to save money.",
            ]
        }
@app.get("/", response_class=HTMLResponse)
async def home(req: Request):
    return templates.TemplateResponse(
        "index.html",
        {"request": req, "view": "home", "result": None}
    )
@app.get("/download_template")
async def download_template():
    return FileResponse(
        path="template.docx",
        filename="NeuroNet_Template.docx",
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
@app.get("/view_template")
async def view_template():
    return FileResponse("template.docx")
@app.post("/upload_template", response_class=HTMLResponse)
async def upload_template(req: Request, document: UploadFile = File(...)):
    path = os.path.join(UPLOAD_FOLDER, document.filename)
    with open(path, "wb") as f:
        f.write(await document.read())
    data = GetInfo().parse_doc(path)
    company  = data.get("company_name", "Unknown")
    budget   = data.get("budget_usd", 0)
    emp      = data.get("num_employees", 0)
    depts    = data.get("departments", [])
    infra = InfrastructurePlanner(data).calculate()
    ip_plan = SubnetCalculator(depts).calculate()
    ai = ask_ai(company, budget, emp, depts, infra)
    diagram = build_diagram(depts, infra, ip_plan)
    result = {
        "company_name":       company,
        "budget_usd":         budget,
        "num_employees":      emp,
        "num_floors":         data.get("num_floors", 1),
        "building_length":    data.get("building_length", "N/A"),
        "building_width":     data.get("building_width", "N/A"),
        "internet_bandwidth": data.get("internet_bandwidth", "N/A"),
        "vendor_preference":  data.get("vendor_preference", "N/A"),
        "device_tier":        data.get("device_tier", "N/A"),
        "departments":        depts,
        "rooms":              data.get("rooms", []),
        "infrastructure":     infra,
        "ip_plan":            ip_plan,
        "ai":                 ai,
        "mermaid":            diagram,
    }
    return templates.TemplateResponse(
        "index.html",
        {"request": req, "view": "dashboard", "result": result}
    )
@app.post("/chat")
async def chat(req: Request):
    body = await req.json()
    msg  = body.get("message", "")
    try:
        res = ollama.chat(
            model="llama3",
            messages=[{"role": "user", "content": msg}]
        )
        return JSONResponse({"response": res["message"]["content"]})
    except Exception as e:
        return JSONResponse({"response": f"AI error: {e}"})
def build_diagram(depts, infra, ip_plan):
    lines = ["graph TD"]
    lines.append('    INTERNET(("Internet"))')
    lines.append('    FW["Firewall"]')
    lines.append('    CORE["Core Router"]')
    lines.append('    INTERNET --> FW --> CORE')
    subnet_map = {
        s["department"]: s
        for s in ip_plan.get("subnets", [])
        if "network" in s
    }
    for i, dept in enumerate(depts):
        sw   = f"SW{i}"
        d    = f"DEPT{i}"
        name = dept["name"]
        h    = dept["hosts"]
        info = subnet_map.get(name, {})
        net  = info.get("network", "")
        pre  = info.get("prefix", "")
        if net:
            label = f'"{name}\\n{net}/{pre}\\n{h} hosts"'
        else:
            label = f'"{name}\\n{h} hosts"'
        lines.append(f'    {sw}["Switch {name}"]')
        lines.append(f'    {d}[{label}]')
        lines.append(f'    CORE --> {sw} --> {d}')
    if infra.get("access_points", 0) > 0:
        lines.append('    WIFI(("Wireless AP"))')
        lines.append('    CORE --> WIFI')
    return "\n".join(lines)
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)