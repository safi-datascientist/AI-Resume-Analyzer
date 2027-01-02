"""Run once from the project folder:  python apply_fixes.py
Edits three files and saves the originals as *.bak. Writes nothing
unless every expected piece of code is found."""
import re
import shutil
from pathlib import Path

results = {}


def load(path):
    return Path(path).read_text(encoding="utf-8")


def swap(text, old, new, path):
    if text.count(old) != 1:
        raise SystemExit(f"Nothing changed. Not found once in {path}:\n{old}")
    return text.replace(old, new)


# ---------- scoring_engine.py ----------
path = "scoring_engine.py"
s = load(path)
if "UNVERIFIABLE" in s:
    raise SystemExit("Fixes are already applied.")

# 1. Personal qualities cannot be checked from a resume: do not score them
s = swap(s, "def normalize_text(value: Any) -> str:", '''UNVERIFIABLE = re.compile(
    r"positive attitude|proactive|work ethic|professionalism|punctual|"
    r"team player|communication (?:and|&|skill)|interpersonal|"
    r"active(?:ly)? listen|listener|quick learner|willing|passion for|"
    r"multitask|meet (?:tight )?deadlines|attentively|learn about"
)


def normalize_text(value: Any) -> str:''', path)

s = swap(s, "job = normalize_items(job_skills)\n",
         "job = {x for x in normalize_items(job_skills) if not UNVERIFIABLE.search(x)}\n", path)
s = swap(s, "job = normalize_items(job_keywords)\n",
         "job = {x for x in normalize_items(job_keywords) if not UNVERIFIABLE.search(x)}\n", path)

# 2. No minimum years in the job means experience is not scored
start = s.find("    if required is None:")
end = s.find("    employment_coverage = 100.0")
if not 0 <= start < end:
    raise SystemExit(f"Nothing changed. Experience block not found in {path}")
s = s[:start] + '''    if required is None:
        result = not_assessed("The job states no minimum years of experience.")
        result["job_level_compatibility"] = job_level
        return result

''' + s[end:]

# 3. Recognise "B.S.", "BCS" and similar degrees
s = swap(s,
         "def normalize_education_level(value: Any) -> int:\n    text = normalize_text(value)\n",
         'def normalize_education_level(value: Any) -> int:\n'
         '    text = re.sub(r"(?<![a-z])([a-z])\\.(?=[a-z])", r"\\1", normalize_text(value))\n', path)
s = swap(s, "|bsc|bscs|bs|ba|", "|bsc|bscs|bcs|bsse|bsit|bsds|bsai|btech|bs|ba|", path)

# 4. Missing an optional certificate must not cost points
s = swap(s, "    cert_parts, cert_weights = [], []\n",
         '    if preferred_result["score"] == 0:\n'
         '        preferred_result["score"] = None\n'
         '    cert_parts, cert_weights = [], []\n', path)
s = swap(s, "CERTIFICATION_COMPONENT_SHARE if required_certs or preferred_certs else 0",
         "CERTIFICATION_COMPONENT_SHARE if required_certs or cert_score is not None else 0", path)
results[path] = s

# ---------- llm/matcher.py ----------
path = "llm/matcher.py"
s = load(path)
rule = "2. Do not infer one technology, qualification, or certification from another."
s = swap(s, rule, rule + """
   But a general capability is demonstrated by work that requires it: shipping
   production software demonstrates coding, and building React interfaces
   demonstrates front-end development and JavaScript.""", path)
for rule in ("7. Evaluate the actual documented work and capabilities.",
             "5. Evaluate documented responsibilities rather than assuming duties from a job title."):
    number = int(rule.split(".")[0]) + 1
    s = swap(s, rule, rule + f"""
{number}. Work in the same professional field as the job is at least transferable,
   even if the tools differ or the job is entry level.""", path)
results[path] = s

# ---------- llm/structured_extractor.py ----------
path = "llm/structured_extractor.py"
s = load(path)
anchor = "Return empty lists/null when unavailable. Return JSON matching:"
s = swap(s, anchor, """A list such as "Familiar with A, B, C or D" means any one is enough:
return ONE item "A or B or C or D". Anything marked "a plus" or "a big plus"
is preferred, and certifications go in preferred_certifications. Never list
personal qualities (attitude, work ethic, communication) as skills or
responsibilities.
""" + anchor, path)
anchor = "Do not treat not_assessed as zero or as a weakness."
s = swap(s, anchor, anchor + """
Do not list personal qualities as gaps. Do not judge eligibility from the
candidate's location.""", path)
results[path] = s

for path, text in results.items():
    compile(text, path, "exec")
for path, text in results.items():
    shutil.copy(path, path + ".bak")
    Path(path).write_text(text, encoding="utf-8")
    print("Updated", path)