from __future__ import annotations
import json, os, re, sqlite3
from datetime import datetime, timezone
from pathlib import Path
import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")
DB_PATH = Path(os.getenv("OPS_PILOT_DB", BASE / "opspilot.db"))
app = Flask(__name__)
STATUSES = {"New", "In Progress", "Blocked", "Done"}
PRIORITIES = {"Low", "Medium", "High", "Critical"}
DEPARTMENTS = ["Operations", "Finance", "People", "IT", "Customer Support", "Procurement"]

def db():
    con = sqlite3.connect(DB_PATH); con.row_factory = sqlite3.Row
    return con

def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, description TEXT NOT NULL,
        department TEXT NOT NULL, owner TEXT NOT NULL, priority TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'New', due_date TEXT, workflow TEXT NOT NULL,
        summary TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
        if con.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0:
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            samples = [
             ("Reconcile vendor invoices","Three invoices have mismatched purchase-order totals; finance close is approaching.","Finance","Finance team","High","In Progress","2026-12-03"),
             ("Prepare laptop access for new joiners","Four employees start next Monday and need laptops and account access.","IT","IT service desk","High","New","2026-12-04"),
             ("Review customer refund backlog","18 refund requests have exceeded normal response time; policy clarification is pending.","Customer Support","Support lead","Critical","Blocked","2026-12-02"),
             ("Schedule quarterly safety walkthrough","Coordinate a warehouse safety walkthrough and collect observations.","Operations","Facilities coordinator","Medium","Done","2026-12-10")]
            for title,desc,dept,owner,priority,status,due in samples:
                steps = ["Confirm request details and success criteria",f"Assign an owner in {dept}","Complete the work and record blockers","Review outcome and close the task"]
                con.execute("INSERT INTO tasks(title,description,department,owner,priority,status,due_date,workflow,summary,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                  (title,desc,dept,owner,priority,status,due,json.dumps(steps),"Seeded example request.",now,now))

def rules(title, description, due_date=None):
    text = (title+" "+description).lower()
    priority = "Critical" if re.search(r"urgent|asap|immediately|today|overdue|outage|blocked|security",text) else ("High" if re.search(r"deadline|tomorrow|backlog|delay|multiple|close",text) else "Medium")
    if any(x in text for x in ["invoice","payment","budget","reconcile","refund","expense"]): dept="Finance"
    elif any(x in text for x in ["laptop","account","access","software","system","password","network"]): dept="IT"
    elif any(x in text for x in ["hire","employee","onboard","leave","payroll","training"]): dept="People"
    elif any(x in text for x in ["customer","client","complaint","ticket"]): dept="Customer Support"
    elif any(x in text for x in ["vendor","supplier","purchase order","procurement"]): dept="Procurement"
    else: dept="Operations"
    if due_date:
        try:
            if datetime.strptime(due_date,"%Y-%m-%d").date() < datetime.now().date(): priority="Critical"
        except ValueError: pass
    return {"priority":priority,"department":dept,"owner":dept+" team",
      "workflow":["Confirm request details and success criteria",f"Assign an owner in {dept}","Complete the work and record blockers","Review outcome with requester and close the task"],
      "summary":f"Suggested {priority.lower()} priority for {dept}, based on the request wording and deadline.",
      "source":"Built-in rules"}

def analyse(title, description, due_date=None):
    key=os.getenv("GROQ_API_KEY","").strip()
    if key:
        model=os.getenv("GROQ_MODEL","llama-3.3-70b-versatile")
        prompt=("Analyse this business operations request. Return only JSON with priority (Low, Medium, High, Critical), "
        "department (Operations, Finance, People, IT, Customer Support, Procurement), owner, workflow (3-5 steps), summary. "
        "Do not invent facts; this is a recommendation requiring human review.\n"
        f"Title: {title}\nDescription: {description}\nDue date: {due_date or 'Not supplied'}")
        try:
            res=requests.post("https://api.groq.com/openai/v1/chat/completions",
              headers={"Authorization":f"Bearer {key}","Content-Type":"application/json"},
              json={"model":model,"temperature":0.2,"response_format":{"type":"json_object"},"messages":[{"role":"user","content":prompt}]},timeout=15)
            res.raise_for_status(); data=json.loads(res.json()["choices"][0]["message"]["content"])
            if data.get("priority") in PRIORITIES and data.get("department") in DEPARTMENTS and isinstance(data.get("workflow"),list) and data["workflow"]:
                data["owner"]=str(data.get("owner") or data["department"]+" team")[:80]
                data["workflow"]=[str(x)[:180] for x in data["workflow"][:5]]
                data["summary"]=str(data.get("summary") or "AI recommendation generated.")[:500]
                data["source"]="Groq API ("+model+")"
                return data
        except (requests.RequestException,ValueError,KeyError,TypeError): pass
    return rules(title,description,due_date)

def as_task(row):
    item=dict(row); item["workflow"]=json.loads(item["workflow"] or "[]"); return item

@app.get("/")
def home(): return render_template("index.html")
@app.get("/api/health")
def health(): return jsonify(status="ok",ai_mode="Groq API" if os.getenv("GROQ_API_KEY") else "Local rules fallback")
@app.get("/api/dashboard")
def dashboard():
    with db() as con: tasks=[as_task(r) for r in con.execute("SELECT * FROM tasks ORDER BY CASE priority WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END, created_at DESC")]
    today=datetime.now().date().isoformat()
    return jsonify(tasks=tasks,metrics={"total":len(tasks),"open":sum(t["status"]!="Done" for t in tasks),"critical":sum(t["priority"]=="Critical" and t["status"]!="Done" for t in tasks),"blocked":sum(t["status"]=="Blocked" for t in tasks),"overdue":sum(bool(t["due_date"] and t["due_date"]<today and t["status"]!="Done") for t in tasks)})
@app.post("/api/analyse")
def analyse_api():
    p=request.get_json(silent=True) or {}; title=str(p.get("title","")).strip(); desc=str(p.get("description","")).strip()
    if len(title)<4 or len(desc)<10: return jsonify(error="Enter a title (4+ characters) and description (10+ characters)."),400
    return jsonify(analyse(title[:120],desc[:2000],p.get("due_date")))
@app.post("/api/tasks")
def create_task():
    p=request.get_json(silent=True) or {}; title=str(p.get("title","")).strip(); desc=str(p.get("description","")).strip()
    if len(title)<4 or len(desc)<10: return jsonify(error="Title or description is too short."),400
    due=str(p.get("due_date","")).strip() or None; suggestion=analyse(title,desc,due)
    priority=p.get("priority") if p.get("priority") in PRIORITIES else suggestion["priority"]
    dept=p.get("department") if p.get("department") in DEPARTMENTS else suggestion["department"]
    now=datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db() as con:
        cur=con.execute("INSERT INTO tasks(title,description,department,owner,priority,status,due_date,workflow,summary,created_at,updated_at) VALUES(?,?,?,?,?,'New',?,?,?,?,?,?)",
          (title[:120],desc[:2000],dept,str(p.get("owner") or suggestion["owner"])[:80],priority,due,json.dumps(p.get("workflow") or suggestion["workflow"]),suggestion["summary"],now,now))
        row=con.execute("SELECT * FROM tasks WHERE id=?",(cur.lastrowid,)).fetchone()
    return jsonify(task=as_task(row),analysis=suggestion),201
@app.patch("/api/tasks/<int:task_id>")
def update_task(task_id):
    p=request.get_json(silent=True) or {}; allowed={"status","priority","department","owner"}; updates={k:p[k] for k in allowed if k in p}
    if not updates:return jsonify(error="No supported fields supplied."),400
    if "status" in updates and updates["status"] not in STATUSES:return jsonify(error="Invalid status."),400
    if "priority" in updates and updates["priority"] not in PRIORITIES:return jsonify(error="Invalid priority."),400
    if "department" in updates and updates["department"] not in DEPARTMENTS:return jsonify(error="Invalid department."),400
    if "owner" in updates:updates["owner"]=str(updates["owner"])[:80]
    updates["updated_at"]=datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db() as con:
        sql=", ".join(k+"=?" for k in updates); cur=con.execute("UPDATE tasks SET "+sql+" WHERE id=?",(*updates.values(),task_id))
        if cur.rowcount==0:return jsonify(error="Task not found."),404
        row=con.execute("SELECT * FROM tasks WHERE id=?",(task_id,)).fetchone()
    return jsonify(task=as_task(row))
@app.delete("/api/tasks/<int:task_id>")
def delete_task(task_id):
    with db() as con: cur=con.execute("DELETE FROM tasks WHERE id=?",(task_id,))
    if cur.rowcount==0:return jsonify(error="Task not found."),404
    return jsonify(deleted=True)
init_db()
if __name__=="__main__": app.run(host="127.0.0.1",port=int(os.getenv("PORT","5000")),debug=False)
