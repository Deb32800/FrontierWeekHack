# Tester guide

The Usability score is about real people trying it and liking it. Ask 3 to 5 people to try NearMiss for 10 minutes and write
down what they say. Best testers: anyone who works in a plant, a lab, a warehouse, a port or on a construction site, or who
has ever filled in a safety report.

Run `./demo_prep.sh` before each session. It resets the demo data.

## What to send them

- **The worker link from `private/links.txt`.** Opening it on a phone is best. They can also scan `private/site_poster.html`.
- **If they will also try the manager side:** the manager link and a code of their own. To create one, run
  `.venv/bin/python infra/configure_app.py add "Their Name" "Tester"`, then `.venv/bin/python infra/configure_app.py`.
  Their decisions will carry their name.

## Tasks (say them, don't show them)

1. "You smelled gas near a pump and the safety valve was missing. Report it however you like."
2. "Now report something small: a light is out on a walkway."
3. "Send a photo of anything with a label on it and say what's wrong."
4. "Report something in another language you speak."
5. "Look at 'My reports'. Do you understand what happened to each one?"
6. (Manager side) "Open the newest warning and decide what to do."

## Questions afterwards

1. Was anything confusing? Where did you hesitate?
2. Would you use this instead of the way you report hazards now? Why or why not?
3. How long did a report take compared with what you do today?
4. Did you trust the verdict? Was anything scored too high or too low?
5. What one thing would make it better?

## What to keep

- Each tester's role. Ask before using their name.
- One or two exact quotes for the video and the written submission.
- Every problem they hit, even small ones. Fixing two of them before recording is worth it, and you can say so in the
  "refinement" part of the submission.
