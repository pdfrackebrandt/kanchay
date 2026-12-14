import json, os, sys, time, urllib.request
B = "http://127.0.0.1:" + open("data/portal.port").read().strip()
d = open(sys.argv[1], "rb").read()
u = json.loads(urllib.request.urlopen(urllib.request.Request(B + "/api/upload?kind=package&name=smoke.zip", data=d, method="POST")).read())
j = json.loads(urllib.request.urlopen(urllib.request.Request(B + "/api/jobs", data=json.dumps({"package": u["token"], "repair": True, "title": "Portal smoke fixture (synthetic)"}).encode(), method="POST", headers={"Content-Type": "application/json"})).read())
print("job", j["job_id"], flush=True)
while True:
    s = json.loads(urllib.request.urlopen(B + "/api/jobs/" + j["job_id"]).read())
    if s["state"] in ("done", "error"): break
    time.sleep(5)
for x in s["stages"]: print(x["key"], x["state"], x["detail"])
r = s.get("report") or {}
print("RESULT", s["state"], s.get("badge"), json.dumps(r.get("repair"))[:900], (r.get("shipped_outputs") or {}).get("numbers_compared"), (r.get("shipped_outputs") or {}).get("mismatches"))
