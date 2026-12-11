"""Puts together everything the portfolio reads: data.json, every logo, clip and badge, and the CV.

Usage: python site/build.py path/to/main.pdf output_folder

If anything is wrong nothing is written, so the live site keeps what it has.
"""
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zoneinfo
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).parent
FILES = ["profile", "skills", "projects", "experience", "education"]
FOLDERS = ["icons", "logos", "badges", "media"]

class Problem(Exception):
    pass


def load(site=HERE):
    content = {}
    for name in FILES:
        try:
            content[name] = json.loads((Path(site) / f"{name}.json").read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise Problem(f"{name}.json: line {error.lineno}: {error.msg}")
        except FileNotFoundError:
            raise Problem(f"{name}.json is missing")
    return content


def shown(entries):
    return [entry for entry in entries if not entry.get("hidden")]


# What each field holds: the ones every entry needs, then the ones it can leave out. Hidden entries only need
# their files to exist
TEXT, TEXTS, NUMBER, YES_NO, OBJECT, LIST, TEXT_OR_NULL = (
    "text", "a list of text", "a whole number", "true or false", "an object", "a list", "text or null")
FIELDS = {
    "profile": ({key: TEXT for key in ["name", "lastname", "email", "phone", "location", "timeZone", "profession",
                                       "about", "github", "linkedin", "credentials"]}, {}),
    "group": ({"group": TEXT, "content": LIST}, {}),
    "skill": ({"name": TEXT, "imgpath": TEXT, "proficiency": NUMBER, "parts": TEXTS, "used": TEXTS},
              {"note": TEXT, "logoFit": TEXT, "hidden": YES_NO}),
    "project": ({"title": TEXT, "type": TEXT, "description": TEXT, "summary": TEXT, "startDate": TEXT,
                 "endDate": TEXT, "link": TEXT, "tech": TEXTS},
                {"Logo": TEXT_OR_NULL, "demo": OBJECT, "system": OBJECT, "hidden": YES_NO}),
    "demo": ({"file": TEXT, "alt": TEXT}, {"poster": TEXT, "credit": LIST}),
    "credit": ({"label": TEXT, "url": TEXT}, {}),
    "system": ({"stages": LIST}, {"runsOn": TEXTS}),
    "stage": ({"role": TEXT, "tech": TEXTS}, {"other": TEXTS}),
    "job": ({"logo": TEXT, "title": TEXT, "brand": TEXT, "positions": TEXTS, "location": TEXT, "dates": TEXTS,
             "headline": TEXT, "points": LIST},
            {"wideLogo": YES_NO, "tech": TEXTS, "project": TEXT}),
    "point": ({"text": TEXT}, {"bold": TEXT, "project": TEXT}),
    "school": ({key: TEXT for key in ["logo", "title", "location", "startDate", "endDate", "desc"]}, {}),
    "certification": ({"name": TEXT, "code": TEXT, "group": TEXT, "badge": TEXT, "link": TEXT, "skills": TEXTS}, {}),
}

# Dates the site can read: "Jan 2024". A job or project still going ends "Present"; a degree I'm still doing ends
# with its month and " (Expected)"
MONTH = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{4}"


def is_a(value, kind):
    if kind == TEXT:
        return isinstance(value, str)
    if kind == TEXTS:
        return isinstance(value, list) and all(isinstance(item, str) for item in value)
    if kind == NUMBER:
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == YES_NO:
        return isinstance(value, bool)
    if kind == OBJECT:
        return isinstance(value, dict)
    if kind == LIST:
        return isinstance(value, list)
    return value is None or isinstance(value, str)


def real_zone(name):
    try:
        zoneinfo.ZoneInfo(name)
        return True
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        # Without a time zone list on this machine there's nothing to check against
        return not zoneinfo.available_timezones()


def check(content, site=HERE):
    """Everything wrong with the content, as '<file>: <entry>: <what>'. Empty when it's fine."""
    site = Path(site)
    problems = []
    listing = {folder: set(p.name for p in (site / folder).iterdir()) if (site / folder).is_dir() else set()
               for folder in FOLDERS}

    def problem(file, label, what):
        problems.append(f"{file}: {label}: {what}")

    # True when the entry is an object with every field it needs, each holding the right kind of thing
    def fields(file, label, entry, kind):
        if not isinstance(entry, dict):
            problem(file, label, f"should be an object, not {json.dumps(entry)[:40]}")
            return False
        before = len(problems)
        required, optional = FIELDS[kind]
        missing = [key for key in required if key not in entry]
        if missing:
            problem(file, label, f"missing {', '.join(missing)}")
        for key, kind in {**required, **optional}.items():
            if key in entry and not is_a(entry[key], kind):
                problem(file, label, f"{key} should be {kind}, not {json.dumps(entry[key])[:40]}")
        return len(problems) == before

    def name(entry, key, at):
        return entry.get(key) if isinstance(entry, dict) and isinstance(entry.get(key), str) else f"entry {at + 1}"

    # Names are matched exactly, capitals too: GitHub Pages cares even when Windows doesn't
    def exists(file, label, ref):
        folder, _, file_name = ref.partition("/")
        if folder not in listing or file_name not in listing[folder]:
            problem(file, label, f"{ref} isn't in site/{folder}")

    def known(file, label, names, what):
        for skill in names:
            if skill not in skills:
                problem(file, label, f"{what} names {skill}, which isn't a skill in skills.json")

    def dated(file, label, value, pattern, example):
        if not re.fullmatch(pattern, value):
            problem(file, label, f"{value!r} isn't a date the site can read, like {example}")

    def once(file, names):
        for seen in sorted({n for n in names if names.count(n) > 1}):
            problem(file, seen, "is used twice; each one needs its own name")

    shapes = {"profile": dict, "skills": list, "projects": list, "experience": list, "education": dict}
    wrong = [file for file, shape in shapes.items() if not isinstance(content[file], shape)]
    for file in wrong:
        problem(f"{file}.json", "the whole file", f"should be {'a list' if shapes[file] is list else 'an object'}")
    if wrong:
        return problems
    education = {}
    for part in ["schools", "certifications"]:
        education[part] = content["education"].get(part)
        if not isinstance(education[part], list):
            problem("education.json", part, "missing, or not a list")
            education[part] = []

    if fields("profile.json", "profile", content["profile"], "profile"):
        if not real_zone(content["profile"]["timeZone"]):
            problem("profile.json", "profile", f"timeZone {content['profile']['timeZone']} isn't a time zone")

    skills = set()
    names = []
    for at, group in enumerate(content["skills"]):
        if not fields("skills.json", name(group, "group", at), group, "group"):
            continue
        for at, skill in enumerate(group["content"]):
            label = name(skill, "name", at)
            if isinstance(skill, dict) and skill.get("hidden"):
                if isinstance(skill.get("imgpath"), str):
                    exists("skills.json", label, skill["imgpath"])
                continue
            if not fields("skills.json", label, skill, "skill"):
                continue
            skills.add(label)
            names.append(label)
            exists("skills.json", label, skill["imgpath"])
            if skill["proficiency"] not in (1, 2, 3, 4):
                problem("skills.json", label, "proficiency has to be 1, 2, 3 or 4")
            if skill.get("logoFit") not in (None, "bottom", "whole"):
                problem("skills.json", label, "logoFit has to be bottom or whole")
    once("skills.json", names)

    titles = []
    for at, project in enumerate(content["projects"]):
        label = name(project, "title", at)
        if isinstance(project, dict) and project.get("hidden"):
            if isinstance(project.get("Logo"), str):
                exists("projects.json", label, project["Logo"])
            continue
        if not fields("projects.json", label, project, "project"):
            continue
        titles.append(label)
        if project.get("Logo"):
            exists("projects.json", label, project["Logo"])
        if project["startDate"]:
            dated("projects.json", label, project["startDate"], MONTH, '"Jan 2024", or "" if it has none')
        dated("projects.json", label, project["endDate"], f"{MONTH}|Present", '"Jan 2024" or "Present"')
        known("projects.json", label, project["tech"], "tech")
        demo = project.get("demo")
        if demo and fields("projects.json", label, demo, "demo"):
            for key in ["file", "poster"]:
                if demo.get(key):
                    exists("projects.json", label, "media/" + demo[key])
            for credit in demo.get("credit", []):
                fields("projects.json", f"{label}'s credit", credit, "credit")
        system = project.get("system")
        if system and fields("projects.json", label, system, "system"):
            drawn, roles = list(system.get("runsOn", [])), []
            for at, stage in enumerate(system["stages"]):
                if not fields("projects.json", f"{label}'s step {at + 1}", stage, "stage"):
                    continue
                known("projects.json", label, stage["tech"], f"the {stage['role']} step")
                if stage["role"] in roles:
                    problem("projects.json", label, f"the {stage['role']} step is in the diagram more than once")
                roles.append(stage["role"])
                if not stage["tech"] and not stage.get("other"):
                    problem("projects.json", label, f"step {at + 1} of the diagram is empty")
                drawn += stage["tech"]
            known("projects.json", label, system.get("runsOn", []), "runsOn")
            # The diagram and the tech list say the same thing
            for skill in drawn:
                if skill not in project["tech"]:
                    problem("projects.json", label, f"{skill} is in the diagram but not in tech")
            for skill in project["tech"]:
                if skill not in drawn:
                    problem("projects.json", label, f"{skill} is in tech but not in the diagram")
    once("projects.json", titles)

    jobs = []
    for at, job in enumerate(content["experience"]):
        label = name(job, "title", at)
        if not fields("experience.json", label, job, "job"):
            continue
        jobs.append(label)
        exists("experience.json", label, job["logo"])
        known("experience.json", label, job.get("tech", []), "tech")
        if len(job["dates"]) != 2:
            problem("experience.json", label, 'dates should be when it started and ended, like ["Jan 2024", "Present"]')
        else:
            dated("experience.json", label, job["dates"][0], MONTH, '"Jan 2024"')
            dated("experience.json", label, job["dates"][1], f"{MONTH}|Present", '"Jan 2024" or "Present"')
        if job.get("project") and job["project"] not in titles:
            problem("experience.json", label, f"project {job['project']} isn't in projects.json")
        for at, point in enumerate(job["points"]):
            if not fields("experience.json", f"{label}'s point {at + 1}", point, "point"):
                continue
            if point.get("project") and point["project"] not in titles:
                problem("experience.json", label,
                        f"a point names project {point['project']}, which isn't in projects.json")
            text, bold, named = point["text"], point.get("bold"), point.get("project")
            if bold and bold not in text:
                problem("experience.json", label, f"bold \"{bold}\" isn't in its point's text")
            # The project's name in the text is what links to its card
            if named and named not in text:
                problem("experience.json", label, f"a point links project {named} but doesn't name it in its text")
            if bold and named and bold in text and named in text:
                b, n = text.index(bold), text.index(named)
                if b < n + len(named) and n < b + len(bold):
                    problem("experience.json", label, f"a point's bold \"{bold}\" and project {named} overlap")
    once("experience.json", jobs)

    schools = []
    for at, school in enumerate(education["schools"]):
        label = name(school, "title", at)
        if not fields("education.json", label, school, "school"):
            continue
        schools.append(label)
        exists("education.json", label, school["logo"])
        dated("education.json", label, school["startDate"], MONTH, '"Sep 2026"')
        dated("education.json", label, school["endDate"], rf"{MONTH}( \(Expected\))?",
              '"Aug 2027", or "Aug 2027 (Expected)" for one I\'m still doing')
    once("education.json", schools)
    codes = []
    for at, cert in enumerate(education["certifications"]):
        label = name(cert, "name", at)
        if not fields("education.json", label, cert, "certification"):
            continue
        codes.append(cert["code"])
        exists("education.json", label, cert["badge"])
        known("education.json", label, cert["skills"], "skills")
    once("education.json", codes)

    return problems


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:8]


def version(site, ref):
    """A file's address with its fingerprint, so a changed file is fetched again and an unchanged one isn't."""
    folder, _, name = ref.partition("/")
    return f"{folder}/{quote(name)}?v={digest(Path(site) / folder / name)}"


# How the site greys a logo: it goes grey at --level 1, and one whose lighter colours (yellow, light blue) turn pale
# near the paper is darkened so its pale parts sit at about the grey of any other logo's middle. This measures that
# in Chrome, the way a browser draws it, and only the logos that need darkening get a level
MEASURE = r"""
const out = {};
function measure(img) {
  const w = img.naturalWidth || 256, h = img.naturalHeight || 256, k = 160 / Math.max(w, h);
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(w * k));
  c.height = Math.max(1, Math.round(h * k));
  const x = c.getContext("2d");
  x.drawImage(img, 0, 0, c.width, c.height);
  const d = x.getImageData(0, 0, c.width, c.height).data;
  const ls = [];
  let opaque = 0;
  for (let i = 0; i < d.length; i += 4) {
    if (d[i + 3] < 128) continue;
    opaque++;
    const L = (0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]) / 255;
    if (L < 0.93) ls.push(L);
  }
  if (ls.length < opaque * 0.05 || ls.length < 20) return (out[img.dataset.ref] = 1);
  ls.sort((a, b) => a - b);
  out[img.dataset.ref] = Math.min(1, +(0.62 / ls[Math.floor(ls.length * 0.9)]).toFixed(2));
}
function failed(img) { out[img.dataset.ref] = null; }
addEventListener("load", () => { document.getElementById("out").textContent = JSON.stringify(out); });
"""
CHROMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
           "C:/Program Files/Google/Chrome/Application/chrome.exe"]


def chrome_or_none():
    for name in [os.environ.get("CHROME"), *CHROMES]:
        if name and (shutil.which(name) or Path(name).is_file()):
            return shutil.which(name) or name
    return None


def chrome():
    found = chrome_or_none()
    if not found:
        raise Problem("Chrome isn't installed, and it's needed to measure the logos")
    return found


def levels(site, refs):
    site = Path(site).resolve()
    images = "".join(f'<img data-ref="{html.escape(ref)}" onload="measure(this)" onerror="failed(this)" '
                     f'src="{(site / ref).as_uri()}">' for ref in refs)
    with tempfile.TemporaryDirectory() as folder:
        page = Path(folder) / "levels.html"
        page.write_text(f'<!doctype html><meta charset="utf-8"><style>img{{display:none}}</style>'
                        f'<pre id="out"></pre><script>{MEASURE}</script>{images}', encoding="utf-8")
        try:
            # Only ever opens this page and the logos next to it
            done = subprocess.run([chrome(), "--headless", "--disable-gpu", "--no-sandbox",
                                   "--allow-file-access-from-files", "--dump-dom", page.as_uri()],
                                  capture_output=True, text=True, encoding="utf-8", timeout=300)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise Problem(f"Chrome couldn't measure the logos: {error}")
    found = re.search(r'<pre id="out">(.*?)</pre>', done.stdout, re.S)
    measured = json.loads(html.unescape(found.group(1))) if found and found.group(1) else {}
    unread = [ref for ref in refs if measured.get(ref) is None]
    if unread:
        raise Problem(f"Chrome couldn't open {', '.join(unread)}")
    return {ref: level for ref, level in measured.items() if level < 0.97}


def publish(content, site, out, pdf, measure=None):
    site, out = Path(site), Path(out)
    measure = measure or levels
    at = lambda ref: version(site, ref)

    skills = [{**group, "content": [{**skill, "imgpath": at(skill["imgpath"])} for skill in shown(group["content"])]}
              for group in content["skills"]]
    projects = []
    for project in shown(content["projects"]):
        project = {**project}
        if project.get("Logo"):
            project["Logo"] = at(project["Logo"])
        if project.get("demo"):
            demo = {**project["demo"], "file": at("media/" + project["demo"]["file"])}
            if demo.get("poster"):
                demo["poster"] = at("media/" + demo["poster"])
            still = project["demo"]["file"][:-4] + "-still.svg"
            if project["demo"]["file"].endswith(".svg") and (site / "media" / still).exists():
                demo["still"] = at("media/" + still)
            project["demo"] = demo
        projects.append(project)
    experience = [{**job, "logo": at(job["logo"])} for job in content["experience"]]
    education = {
        "schools": [{**school, "logo": at(school["logo"])} for school in content["education"]["schools"]],
        "certifications": [{**cert, "badge": at(cert["badge"])} for cert in content["education"]["certifications"]],
    }

    logos = [skill["imgpath"] for group in content["skills"] for skill in shown(group["content"])]
    logos += [p["Logo"] for p in shown(content["projects"]) if p.get("Logo")]
    logos += [job["logo"] for job in content["experience"]]
    logos += [school["logo"] for school in content["education"]["schools"]]
    logos += [cert["badge"] for cert in content["education"]["certifications"]]
    measured = {at(ref): level for ref, level in measure(site, sorted(set(logos))).items()}

    data = {
        "profile": content["profile"],
        "skills": skills,
        "projects": projects,
        "experience": experience,
        "education": education,
        "cv": f"main.pdf?v={digest(pdf)}",
        "levels": measured,
    }

    # Only ever clears a folder this script wrote before
    if out.exists() and any(out.iterdir()) and not (out / "data.json").exists():
        raise Problem(f"{out} isn't empty and isn't an earlier publish, so it's left alone")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for folder in FOLDERS:
        shutil.copytree(site / folder, out / folder)
    shutil.copyfile(pdf, out / "main.pdf")
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    (out / "data.json").write_text(text, encoding="utf-8", newline="\n")
    return data


def main(argv=None, site=HERE, measure=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 1
    pdf, out = Path(argv[0]), Path(argv[1])
    try:
        content = load(site)
        problems = check(content, site)
        if not pdf.exists():
            problems.append(f"{pdf} doesn't exist")
        if problems:
            for problem in problems:
                print(problem, file=sys.stderr)
            return 1
        publish(content, site, out, pdf, measure)
    except Problem as problem:
        print(problem, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
