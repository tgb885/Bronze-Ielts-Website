# Bronze Ielts

**Making your journey easier.** A practice website for the IELTS exam, by [Rayhan Patwary](https://github.com/tgb885).

![Home page](screenshots/1-home.png)

## What it does

- **120 full mock tests** with Listening, Reading, Writing and Speaking. A new test opens when the last band is high enough.
- **Preparatory exam** that finds a starting band, and lessons for Reading and Listening.
- **Band Vocabulary** for band 6 to 9 with Bengali meanings, British and American sound and five exercises for each word. Candidates can add their own words after a dictionary check.
- **Marking without an AI service.** Rules in Python count the right answers. A small model that learned from essays with known bands helps to estimate the Writing and Speaking bands. It is careful, so it gives a little too low rather than too high.
- **Nothing is lost on a refresh.** The open test and every written answer come back.
- **Accounts** with email OTP, automatic usernames and hashed passwords.
- **Profile** with a progress graph and a PDF of each result.
- White and dark pages, for computers and phones.

| Full mock tests | Reading |
|---|---|
| ![Full mock tests](screenshots/2-full-mock-tests.png) | ![Reading](screenshots/3-reading.png) |
| **Writing** | **Profile (example data)** |
| ![Writing](screenshots/4-writing.png) | ![Profile](screenshots/5-profile.png) |

## Built with

| Part | Tool |
|---|---|
| Server | Python, Flask |
| Database | SQL (SQLite) |
| Pages | HTML, CSS, JavaScript with no framework |
| Face position in Speaking | [pico.js](https://github.com/nenadmarkus/picojs), runs in the browser |

## Where things are

| File | Job |
|---|---|
| `app.py` | Pages, accounts, OTP and database tables |
| `engine.py` | Preparatory exam: picks questions and gives the band |
| `mocks.py` | Mock tests: locks, clock, saving and results |
| `vocab.py` | Band Vocabulary: word lists, dictionary check and exercises |
| `marking.py` | Marking rules for all four skills |
| `judge.py` | How strong the English is. Its learned data is private |
| `static/` | Everything that runs in the browser |

## Why it does not run from here

The questions, answers and recordings are private, so the tests stay fair. This repository shows the code only.

## Copyright

© 2026 Rayhan Patwary. All rights reserved. See [LICENSE](LICENSE).

IELTS is a trademark of its owners. This website is not connected with them, and its results are for practice only.
