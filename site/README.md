# Site data

Everything [my portfolio](https://mohammadyehya.github.io) shows comes from here. Edit a file, push to `main`, and the site picks it up in a minute or two. No rebuild needed.

| File | What's in it |
| --- | --- |
| `profile.json` | Intro, availability, email and links |
| `projects.json` | All projects |
| `experience.json` | Jobs, education, awards and certifications |
| `skills.json` | Skills by group. `core` is the big line, `more` is the small one |
| `media/` | Pictures and videos the other files mention by name |

**Projects** show in file order. The ones with `"featured": true` come first and can have `media` (a picture, or a video with a `poster`) or `compare` (numbers drawn as lines). The rest are a list.

The CV comes from the `latest` release, so pushing a change to `main.tex` is enough.

If there's a typo in a file the publish fails and the site keeps the old version.
