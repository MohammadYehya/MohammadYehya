"""Puts together everything the portfolio reads: data.json, the CV and its page images.

Usage: python site/build.py path/to/main.pdf output_folder
"""
import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

import pymupdf
from PIL import Image

HERE = Path(__file__).parent
PAGE_WIDTH = 1640

# Every entry has to have these, otherwise the publish stops and the live site keeps the old data.
REQUIRED = {
    "profile": ["name", "fullName", "role", "intro", "description", "place", "email", "links"],
    "projects": ["name", "kind", "year", "text"],
    "skills": ["group", "core", "more"],
    "jobs": ["place", "role", "start", "end", "points"],
    "education": ["place", "role", "start", "end", "points"],
    "awards": ["name", "year"],
    "certifications": ["name", "url"],
}


def load(name):
    path = HERE / f"{name}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        sys.exit(f"{path.name} is not valid JSON: line {error.lineno}, {error.msg}")


def check(name, entries):
    for entry in entries if isinstance(entries, list) else [entries]:
        missing = [key for key in REQUIRED[name] if key not in entry]
        if missing:
            label = entry.get("name") or entry.get("place") or name
            sys.exit(f"{name}: '{label}' is missing {', '.join(missing)}")


def check_media(entries):
    for entry in entries:
        media = entry.get("media", {})
        for file in [media.get("file"), media.get("poster")]:
            if file and not (HERE / "media" / file).exists():
                sys.exit(f"'{entry['name']}' uses {file}, which isn't in site/media")


def render_cv(pdf, out):
    """One image per page. The links in the PDF are kept as boxes, in percent of the page."""
    data = pdf.read_bytes()
    version = hashlib.sha256(data).hexdigest()[:8]
    pages = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        created = doc.metadata.get("creationDate", "")[2:10]
        for number, page in enumerate(doc, 1):
            width, height = page.rect.width, page.rect.height
            zoom = PAGE_WIDTH / width
            pixels = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY)
            image = Image.open(io.BytesIO(pixels.tobytes("png"))).quantize(16)
            file = f"cv-{number}.webp"
            image.convert("RGB").save(out / file, lossless=True, quality=100, method=6)
            links = [
                {
                    "url": link["uri"],
                    "box": [
                        round(100 * link["from"].x0 / width, 2),
                        round(100 * link["from"].y0 / height, 2),
                        round(100 * link["from"].width / width, 2),
                        round(100 * link["from"].height / height, 2),
                    ],
                }
                for link in page.get_links()
                if link.get("uri")
            ]
            pages.append({"file": file, "w": pixels.width, "h": pixels.height, "links": links})
    (out / "main.pdf").write_bytes(data)
    updated = f"{created[:4]}-{created[4:6]}-{created[6:]}" if len(created) == 8 else ""
    return {"version": version, "updated": updated, "pages": pages}


def main():
    pdf, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)

    profile, projects, skills, experience = map(load, ["profile", "projects", "skills", "experience"])
    check("profile", profile)
    check("projects", projects)
    check("skills", skills)
    for part in ["jobs", "education", "awards", "certifications"]:
        check(part, experience[part])
    check_media(projects)

    data = {
        "profile": profile,
        "projects": projects,
        "skills": skills,
        "experience": experience,
        "cv": render_cv(pdf, out),
    }
    shutil.copytree(HERE / "media", out / "media", dirs_exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    (out / "data.json").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
