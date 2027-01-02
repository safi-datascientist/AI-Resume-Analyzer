import json
import requests

r = requests.post(
    "http://127.0.0.1:8000/analyze",
    files={"resume_file": open("Maya Chen resume.pdf", "rb")},
    data={"job_description": open("jd.txt", encoding="utf-8").read()},
    timeout=180,
).json()

for key in ("skills_analysis", "project_assessments", "job_information"):
    print(key, json.dumps(r.get(key), indent=2))