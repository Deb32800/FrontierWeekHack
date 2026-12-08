# The phone take: photo + message → ACT NOW

Tested on the live site on 5 December 2026. With this setup NearMiss reads the pump's tag from the photo, finds two
earlier gas reports on the same pump that were never answered, and answers **ACT NOW** (score 145).

## Before you record

1. Print `private/equipment_tag_P-101.pdf` (or show `equipment_tag_P-101.png` on a second screen) and tape it to any pipe,
   valve or machine. Good light, tag fills about a third of the photo.
2. Run `./demo_prep.sh` in the `nearmiss` folder. It resets the demo so this report becomes **NM-1001**, the
   third report on P-101, and resets Foundry memory.
3. Open the manager desk on the laptop and sign in. Open the worker link on the phone (QR poster in
   `private/site_poster.html`).

## On the phone

1. Tap the camera button and take the photo of the tag.
2. Type, or tap the microphone and say:

   > Gas smell here again. The safety valve is still off for testing and the day shift didn't know.

3. Send.

## What you will see

| Where | What appears |
|---|---|
| Phone, about 7 s | "In your photo: …P-101 condensate transfer pump A…" |
| Phone, about 15 s | Red **STOP WORK** card · NM-1001 · "Reported 3 times · 2 never answered" (38 days ago, 12 days ago, now) |
| Phone (if you used voice) | The reply is read aloud |
| Manager desk, within 10 s | NM-1001 flashes in at the top: ACT NOW · P-101 · photo |
| Manager desk, about 20 s later | "What the agents found": Piper Alpha 1988, the site rules, a notice to send, two lines from memory |
| Manager desk | **Approve stop-work** → "Stop-work is in force on P-101… Saved to Foundry memory." |
| Phone, My reports | NM-1001 · **Work stopped** · Confirmed by Maria Okafor (Safety Manager) |

If the photo is blurry and NearMiss can't read the tag, it asks "Which condensate pump: A (P-101) or B (P-102)?".
Answer "Pump A." The result is the same.

Run `./demo_prep.sh` again before every retake, or the report number and the count will change.
