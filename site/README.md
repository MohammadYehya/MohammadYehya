# Site data

Everything [my portfolio](https://mohammadyehya.github.io) shows comes from here, the CV included. Edit a file, push to `main`, and the site picks it up in a minute or two. The site itself never needs rebuilding for it.

| File or folder | What's in it |
| --- | --- |
| `profile.json` | Name, contact details, where I live (for the local time on Contact), the intro on Home, GitHub, LinkedIn, and `credentials`, the page where anyone can check all my certifications |
| `skills.json` | Skills in groups, in the order the Skills page shows them |
| `projects.json` | Projects, in the order the Projects page shows them |
| `experience.json` | Jobs, newest first |
| `education.json` | `schools`, newest first, and `certifications` |
| `icons/` | Skill logos |
| `logos/` | Company, school and project logos |
| `media/` | Project clips, their stills and posters |
| `badges/` | Certification badges |

Files are named in the JSON by folder and name, like `icons/python.svg`. Clips, stills and posters are named without the folder, as they're always in `media/`. Names have to match exactly, capitals too.

**Skills.** `proficiency` is how far I've taken it: 1 tried it, 2 built something with it, 3 shipped it, 4 use it daily. `parts` are the main parts of the tool and `used` the ones I've used. `note` is the line under the name. A logo is cut at the top and bottom of its tile; for one whose letters that would cut, `logoFit` sets it on the tile's bottom edge (`bottom`) or fits it whole (`whole`).

**Projects.** `summary` is the one line on its tile and `description` the text on its card. `demo` is the clip on the card: an `.mp4` with a `poster`, or an animated `.svg` with a `-still.svg` copy next to it for people who ask for less motion. Add a `credit` if someone else made what's in it. `system` is the "How it fits together" diagram: `stages`, each with a `role`, the skills in it (`tech`) and anything else (`other`), and `runsOn` for what it all runs on. Every name in `tech`, a step's `tech` and `runsOn` has to be a skill in `skills.json`, the diagram has to use the same skills as `tech`, and each step needs something in its `tech` or `other`.

**Jobs.** The tile shows the `headline`, which names everything I did there. The card shows the `points`, with the `bold` part picked out. A job that was all one project shows that project's clip (`project`); where I did several things, a point that names a project links to its card instead (`project` on the point). `brand` is the company's colour, drawn across the top of its card. `wideLogo` is for a logo that's only a wordmark, so it gets a wider box.

**Dates** are written like `Jan 2024`. A job or project still going ends `Present`, and a degree I'm still doing ends like `Aug 2027 (Expected)`. A project with no start date has `""`.

**Certifications** show on the cards of the skills they cover, and on Education in the same groups as the CV.

**Hiding something.** Add `"hidden": true` to a skill or project and the site leaves it out. Delete the line to bring it back.

The CV comes from the `latest` release, so pushing a change to `main.tex` is enough.

If something's wrong (a typo in a file, a missing logo, a project naming a skill that doesn't exist, a date the site can't read, a name used twice) the publish stops and says what and where, and the site keeps the last good version. To check before pushing, from the top of this repo: `python site/build.py main.pdf out`. It needs Python 3.9 or later, a built `main.pdf` (any PDF will do for a check) and Chrome, which it uses to measure the logos; it writes the site into `out/`, which git ignores. `python site/test_build.py` runs the tests for the checks themselves.

**One-time setup.** The publish deploys with GitHub Actions, so this repo's Settings → Pages → Source has to be "GitHub Actions".
