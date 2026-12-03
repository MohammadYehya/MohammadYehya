# Site data

Everything [my portfolio](https://mohammadyehya.github.io) shows comes from here. Edit a file, push to `main`, and the site picks it up in a minute or two. No rebuild needed.

| File | What's in it |
| --- | --- |
| `profile.json` | Intro, availability, email and links |
| `projects.json` | All projects |
| `experience.json` | Jobs, education, awards and certifications |
| `skills.json` | Skills by group. `core` is shown big, `more` is the rest |

Projects with `"featured": true` go on the homepage, in file order. Add a short `figure` (like `98.7%`) and a `caption` that carries on from it to make one huge. Two extras for the dots:

- `before`: what they spell first, like `40 hours` before `8 hours`
- `effect`: `write` spells it left to right, `detect` drops a few and boxes the gaps, `traffic` drives them in along lanes

The CV comes from the `latest` release, so pushing a change to `main.tex` is enough.

If there's a typo in a file the publish fails and the site keeps the old version.
