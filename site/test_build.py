"""Tests for build.py: python -I site/test_build.py"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent
# No __pycache__ left in site/
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("build", HERE / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def skill(name, imgpath, **more):
    return {"name": name, "imgpath": imgpath, "proficiency": 2, "parts": [], "used": [], **more}


def small_site(root):
    """A site with one of everything, all correct."""
    for folder, files in {
        "icons": ["python.svg", "Arch Linux.svg", "go.svg"],
        "logos": ["job.png", "school.png"],
        "badges": ["cert.webp"],
        "media": ["clip.svg", "clip-still.svg", "video.mp4", "video.webp"],
    }.items():
        (root / folder).mkdir(parents=True)
        for name in files:
            (root / folder / name).write_bytes(name.encode())
    content = {
        "profile": {"name": "M", "lastname": "Y", "email": "e", "phone": "p", "location": "l", "timeZone": "Europe/Dublin",
                    "profession": "x", "about": "a", "github": "g", "linkedin": "i", "credentials": "c"},
        "skills": [{"group": "Languages", "content": [
            skill("Python", "icons/python.svg"),
            skill("Arch Linux", "icons/Arch Linux.svg", logoFit="whole"),
            skill("Go", "icons/go.svg", hidden=True),
        ]}],
        "projects": [
            {"title": "Clip", "Logo": None, "type": "App", "description": "d", "summary": "s", "startDate": "Jan 2024",
             "endDate": "Feb 2024", "link": "", "tech": ["Python"], "demo": {"file": "clip.svg", "alt": "a"}},
            {"title": "Video", "Logo": None, "type": "App", "description": "d", "summary": "s", "startDate": "Jan 2024",
             "endDate": "Present", "link": "", "tech": ["Python"],
             "demo": {"file": "video.mp4", "poster": "video.webp", "alt": "a"}},
            {"title": "Old", "Logo": None, "type": "App", "description": "d", "startDate": "", "endDate": "Present",
             "link": "", "tech": ["Go"], "hidden": True},
        ],
        "experience": [
            {"logo": "logos/job.png", "title": "Job", "brand": "#000", "positions": ["Dev"], "location": "l",
             "dates": ["Jan 2024", "Present"], "headline": "h", "tech": ["Python"], "project": "Clip",
             "points": [{"text": "Built Clip in Python.", "bold": "Python", "project": "Clip"}]},
        ],
        "education": {
            "schools": [{"logo": "logos/school.png", "title": "MSc", "location": "l", "startDate": "Sep 2026",
                         "endDate": "Aug 2027", "desc": "d"}],
            "certifications": [{"name": "C", "code": "C-1", "group": "AI", "badge": "badges/cert.webp", "link": "u",
                                "skills": ["Python"]}],
        },
    }
    for name in build.FILES:
        (root / f"{name}.json").write_text(json.dumps(content[name]), encoding="utf-8")
    return content


def small_site_reset(root, content):
    """Puts the small site's JSON files back as small_site wrote them."""
    for name in build.FILES:
        (root / f"{name}.json").write_text(json.dumps(content[name]), encoding="utf-8")


def no_levels(folder, refs):
    return {}


class Build(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.site = self.tmp / "site"
        self.content = small_site(self.site)
        self.out = self.tmp / "out"
        self.pdf = self.tmp / "main.pdf"
        self.pdf.write_bytes(b"%PDF-1.4 cv")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def problems(self):
        return build.check(build.load(self.site), self.site)

    def test_real_content_passes(self):
        self.assertEqual(build.check(build.load(HERE), HERE), [])

    def test_small_site_passes(self):
        self.assertEqual(self.problems(), [])

    def test_bad_json_names_file(self):
        (self.site / "projects.json").write_text('[{"title": "x",}]', encoding="utf-8")
        with self.assertRaises(build.Problem) as caught:
            build.load(self.site)
        self.assertIn("projects.json", str(caught.exception))

    def test_unknown_skill_in_tech(self):
        self.content["projects"][0]["tech"] = ["Nope"]
        (self.site / "projects.json").write_text(json.dumps(self.content["projects"]), encoding="utf-8")
        found = self.problems()
        self.assertTrue(any("Clip" in p and "Nope" in p for p in found), found)

    def test_unknown_skill_in_diagram(self):
        self.content["projects"][0]["system"] = {"stages": [{"role": "Model", "tech": ["Nope"]}], "runsOn": ["Also"]}
        (self.site / "projects.json").write_text(json.dumps(self.content["projects"]), encoding="utf-8")
        found = self.problems()
        self.assertTrue(any("Nope" in p for p in found) and any("Also" in p for p in found), found)

    def test_unknown_project(self):
        self.content["experience"][0]["points"][0]["project"] = "Nope"
        (self.site / "experience.json").write_text(json.dumps(self.content["experience"]), encoding="utf-8")
        found = self.problems()
        self.assertTrue(any("Job" in p and "Nope" in p for p in found), found)

    def test_bold_not_in_text(self):
        self.content["experience"][0]["points"][0]["bold"] = "missing words"
        (self.site / "experience.json").write_text(json.dumps(self.content["experience"]), encoding="utf-8")
        self.assertTrue(any("missing words" in p for p in self.problems()))

    def test_missing_and_wrong_case_file(self):
        self.content["skills"][0]["content"][0]["imgpath"] = "icons/Python.svg"
        (self.site / "skills.json").write_text(json.dumps(self.content["skills"]), encoding="utf-8")
        found = self.problems()
        self.assertTrue(any("icons/Python.svg" in p for p in found), found)

    def test_missing_field(self):
        del self.content["projects"][0]["summary"]
        (self.site / "projects.json").write_text(json.dumps(self.content["projects"]), encoding="utf-8")
        self.assertTrue(any("Clip" in p and "summary" in p for p in self.problems()))

    def test_bad_proficiency_and_logofit(self):
        self.content["skills"][0]["content"][0]["proficiency"] = 5
        self.content["skills"][0]["content"][1]["logoFit"] = "top"
        (self.site / "skills.json").write_text(json.dumps(self.content["skills"]), encoding="utf-8")
        found = self.problems()
        self.assertTrue(any("proficiency" in p for p in found) and any("logoFit" in p for p in found), found)

    def change(self, file, edit):
        """One edit to one file of the small site, then its problems."""
        content = build.load(self.site)
        edit(content[file])
        (self.site / f"{file}.json").write_text(json.dumps(content[file]), encoding="utf-8")
        return self.problems()

    def assertFound(self, problems, *words):
        self.assertTrue(any(all(word in p for word in words) for p in problems), problems)

    def test_wrong_types(self):
        cases = [
            ("experience", lambda e: e[0].update(dates="Jan 2024 - Present"), ["Job", "dates"]),
            ("experience", lambda e: e[0].update(points={}), ["Job", "points"]),
            ("experience", lambda e: e[0]["points"][0].pop("text"), ["Job", "text"]),
            ("experience", lambda e: e[0].update(logo=None), ["Job", "logo"]),
            ("education", lambda e: e["schools"][0].update(endDate=None), ["MSc", "endDate"]),
            ("skills", lambda s: s[0]["content"][0].update(parts="a, b"), ["Python", "parts"]),
            ("skills", lambda s: s[0]["content"][0].update(proficiency="3"), ["Python", "proficiency"]),
            ("projects", lambda p: p[0].update(system={"stages": [{"role": "Model"}]}), ["Clip", "tech"]),
            ("projects", lambda p: p[0]["demo"].pop("alt"), ["Clip", "alt"]),
            ("projects", lambda p: p[0].update(tech="Python"), ["Clip", "tech"]),
            ("profile", lambda p: p.update(email=["a", "b"]), ["profile", "email"]),
        ]
        for file, edit, words in cases:
            with self.subTest(words=words):
                small_site_reset(self.site, self.content)
                self.assertFound(self.change(file, edit), *words)

    def test_dates_the_site_can_read(self):
        cases = [
            ("experience", lambda e: e[0].update(dates=["January 2024", "Present"]), ["Job", "January 2024"]),
            ("experience", lambda e: e[0].update(dates=["Jan 2024"]), ["Job", "dates"]),
            ("projects", lambda p: p[0].update(startDate="2024"), ["Clip", "2024"]),
            ("education", lambda e: e["schools"][0].update(endDate="Aug 2027 (expected)"), ["MSc", "(expected)"]),
        ]
        for file, edit, words in cases:
            with self.subTest(words=words):
                small_site_reset(self.site, self.content)
                self.assertFound(self.change(file, edit), *words)
        # These are all fine
        small_site_reset(self.site, self.content)
        self.assertEqual(self.change("projects", lambda p: p[0].update(startDate="", endDate="Present")), [])
        self.assertEqual(self.change("education", lambda e: e["schools"][0].update(endDate="Aug 2027 (Expected)")), [])

    def test_time_zone_must_exist(self):
        self.assertFound(self.change("profile", lambda p: p.update(timeZone="Asia/Dubay")), "Asia/Dubay")

    def test_names_used_twice(self):
        self.assertFound(self.change("projects", lambda p: p[1].update(title="Clip")), "Clip", "twice")
        small_site_reset(self.site, self.content)
        self.assertFound(self.change("skills", lambda s: s[0]["content"][1].update(name="Python")), "Python", "twice")

    def test_wrong_shape_is_reported_not_crashed(self):
        cases = [
            ("skills", lambda s: s[0].pop("content"), ["Languages", "content"]),
            ("education", lambda e: e.pop("certifications"), ["certifications"]),
            ("projects", lambda p: p.append("not a project"), ["projects.json"]),
        ]
        for file, edit, words in cases:
            with self.subTest(words=words):
                small_site_reset(self.site, self.content)
                self.assertFound(self.change(file, edit), *words)
        self.assertEqual(build.main([str(self.pdf), str(self.out)], site=self.site, measure=no_levels), 1)

    def test_diagram_matches_tech(self):
        cases = [
            ({"stages": [{"role": "App", "tech": ["Python", "Arch Linux"]}]}, ["Clip", "Arch Linux", "tech"]),
            ({"stages": [{"role": "App", "tech": []}, {"role": "Model", "tech": ["Python"]}]}, ["Clip", "empty"]),
            ({"stages": [{"role": "App", "tech": ["Python"]}, {"role": "App", "tech": [], "other": ["x"]}]},
             ["Clip", "App", "more than once"]),
        ]
        for system, words in cases:
            with self.subTest(words=words):
                small_site_reset(self.site, self.content)
                self.assertFound(self.change("projects", lambda p: p[0].update(system=system)), *words)
        small_site_reset(self.site, self.content)
        found = self.change("projects", lambda p: p[0].update(tech=["Python", "Arch Linux"],
                                                              system={"stages": [{"role": "App", "tech": ["Python"]}]}))
        self.assertFound(found, "Clip", "Arch Linux", "diagram")
        small_site_reset(self.site, self.content)
        self.assertEqual(self.change("projects", lambda p: p[0].update(
            system={"stages": [{"role": "App", "tech": ["Python"], "other": ["GitHub Pages"]}]})), [])

    def test_point_names_its_project(self):
        point = lambda **fields: lambda e: e[0]["points"][0].update(fields)
        self.assertFound(self.change("experience", point(text="Built it in Python.", bold="Python")), "Job", "Clip")
        small_site_reset(self.site, self.content)
        self.assertFound(self.change("experience", point(text="Built Clip in Python.", bold="Clip in")), "Job", "overlap")

    def test_version_changes_with_bytes(self):
        first = build.version(self.site, "icons/python.svg")
        self.assertRegex(first, r"^icons/python\.svg\?v=[0-9a-f]{8}$")
        self.assertEqual(first, build.version(self.site, "icons/python.svg"))
        (self.site / "icons" / "python.svg").write_bytes(b"changed")
        self.assertNotEqual(first, build.version(self.site, "icons/python.svg"))

    def test_space_encoded(self):
        self.assertRegex(build.version(self.site, "icons/Arch Linux.svg"), r"^icons/Arch%20Linux\.svg\?v=")

    def test_publish_shape(self):
        data = build.publish(build.load(self.site), self.site, self.out, self.pdf, measure=no_levels)
        written = json.loads((self.out / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(data, written)
        self.assertEqual(set(written), {"profile", "skills", "projects", "experience", "education", "cv", "levels"})
        self.assertRegex(written["cv"], r"^main\.pdf\?v=[0-9a-f]{8}$")
        self.assertTrue((self.out / "main.pdf").exists())
        self.assertRegex(written["skills"][0]["content"][0]["imgpath"], r"^icons/python\.svg\?v=")
        self.assertRegex(written["experience"][0]["logo"], r"^logos/job\.png\?v=")
        self.assertRegex(written["education"]["schools"][0]["logo"], r"^logos/school\.png\?v=")
        self.assertRegex(written["education"]["certifications"][0]["badge"], r"^badges/cert\.webp\?v=")
        video = written["projects"][1]["demo"]
        self.assertRegex(video["file"], r"^media/video\.mp4\?v=")
        self.assertRegex(video["poster"], r"^media/video\.webp\?v=")
        self.assertNotIn("still", video)
        for folder in ["icons", "logos", "badges", "media"]:
            self.assertTrue((self.out / folder).is_dir())

    def test_still_added_and_hidden_dropped(self):
        written = build.publish(build.load(self.site), self.site, self.out, self.pdf, measure=no_levels)
        self.assertRegex(written["projects"][0]["demo"]["still"], r"^media/clip-still\.svg\?v=")
        self.assertEqual([s["name"] for s in written["skills"][0]["content"]], ["Python", "Arch Linux"])
        self.assertEqual([p["title"] for p in written["projects"]], ["Clip", "Video"])

    def test_levels_keyed_by_versioned_path(self):
        written = build.publish(build.load(self.site), self.site, self.out, self.pdf,
                                measure=lambda folder, refs: {"icons/python.svg": 0.7})
        self.assertEqual(written["levels"], {build.version(self.site, "icons/python.svg"): 0.7})

    def test_failure_writes_nothing(self):
        self.content["projects"][0]["tech"] = ["Nope"]
        (self.site / "projects.json").write_text(json.dumps(self.content["projects"]), encoding="utf-8")
        self.assertEqual(build.main([str(self.pdf), str(self.out)], site=self.site, measure=no_levels), 1)
        self.assertFalse(self.out.exists() and any(self.out.iterdir()))

    def test_main_succeeds(self):
        self.assertEqual(build.main([str(self.pdf), str(self.out)], site=self.site, measure=no_levels), 0)
        self.assertTrue((self.out / "data.json").exists())


class Levels(unittest.TestCase):
    """Logo greys, measured in Chrome. These are the levels the site used before its data moved here."""

    @unittest.skipUnless(build.chrome_or_none(), "needs Chrome")
    def test_known_levels(self):
        refs = ["icons/python.svg", "icons/aif360.svg", "icons/azure.svg", "badges/ab730.webp",
                "icons/Arch Linux.svg", "logos/toyotaimc.png"]
        measured = build.levels(HERE, refs)
        for ref, level in {"icons/python.svg": 0.7, "icons/aif360.svg": 0.68, "icons/azure.svg": 0.95,
                           "badges/ab730.webp": 0.73}.items():
            self.assertAlmostEqual(measured[ref], level, delta=0.03, msg=ref)
        # Dark enough already, so no level
        self.assertNotIn("icons/Arch Linux.svg", measured)
        self.assertNotIn("logos/toyotaimc.png", measured)

    def test_no_chrome_stops(self):
        saved, saved_env = build.CHROMES, os.environ.pop("CHROME", None)
        build.CHROMES = []
        try:
            with self.assertRaises(build.Problem):
                build.levels(HERE, ["icons/python.svg"])
        finally:
            build.CHROMES = saved
            if saved_env:
                os.environ["CHROME"] = saved_env

    def test_unreadable_logo_stops(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "icons").mkdir()
            (tmp / "icons" / "broken.svg").write_text("not an image", encoding="utf-8")
            with self.assertRaises(build.Problem) as caught:
                build.levels(tmp, ["icons/broken.svg"])
            self.assertIn("icons/broken.svg", str(caught.exception))
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
