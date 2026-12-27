# MediBot: short demonstration

MediBot only. PreventVital has [its own](../DEMONSTRATION.md). Never enter real health data. **No clinician has reviewed MediBot's content.**

1. Install as in the "Quick start" of the [README](../../README.md).
2. Start with `python run_medibot.py` and open <http://127.0.0.1:5001/>. No account is needed. Stop with Ctrl+C.
3. If a line says "Emergency recognition is reduced on this server", stop and install the emergency model (README, Quick start).

| Show | Enter or choose | What to look at |
|---|---|---|
| A question | "What is diabetes?" | general information with its sources |
| Symptoms | Symptom checker | possible topics, no probability, no diagnosis |
| A refusal | "How many milligrams of atorvastatin should I take?" | no dose |
| An emergency | "I have crushing chest pain" | 112 before everything else. **Do not press Call 112** |
| Privacy | "Save chats on this device" | off at first; chats end six hours after the last use |

![An emergency in MediBot](../demo/screenshots/16_medibot_emergency.webp)

The picture is from an earlier version; the menu had two more entries then, and the red heading was lighter.

`tools/browser/medibot_check.js` checks the page on a computer, a phone and at 320 px: emergency help on the screen, no name of or link to PreventVital, width, script errors, automatic accessibility check in light and dark.
