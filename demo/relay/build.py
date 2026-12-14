"""Writes relay.yaml, the ndemo playbook. Edit the story here, then run:
  python3 demo/relay/build.py && ~/.claude/skills/ndemo/ndemo render "$PWD/demo/relay/relay.yaml"
"""
import json
import pathlib


def wait(ms):
    return {"type": "wait", "duration": ms}


def press(key, after=0):
    return [{"type": "press", "key": key}] + ([wait(after)] if after else [])


def click(done=None, **target):
    a = {"type": "click", "target": target}
    return a | ({"done": done} if done else {})


def has(text):
    return {"text": {"selector": "body", "has": text}, "timeout": 15000}


def become(person, url):
    return [
        click(role="button", name="Account menu", done={"visible": "[role=menuitem]:has-text('Switch person')"}),
        click(role="menuitem", name="Switch person", done={"url": "**/demo"}),
        click(role="button", name=person, done={"url": url}),
    ]


def nav(name, url):
    return click(selector=f"header nav a:has-text('{name}')", done={"url": url})


SEGMENTS = [
    ("hero", "Three nights after knee surgery, something feels wrong. And nobody has called.", [wait(5200)]),
    ("problem", "The call, the note, the voicemail. Everyone is working, and no one is holding the thread.",
     sum((press("PageDown", 1500) for _ in range(3)), [])),
    ("solution", "Relay holds it. Agents watch every recovery, rules flag what's urgent, and a clinician decides.",
     sum((press("PageDown", 1250) for _ in range(5)), [])),
    ("patient", "This is Alice, home after a knee replacement, with every visit, message and check-in in one place.", [
        click(selector="header a[href='/demo']", done={"url": "**/demo"}), wait(900),
        click(role="button", name="Alice", done=has("Next visit")), wait(2000)]),
    ("checkin", "Each day, Relay asks how recovery is going. Tonight it's worse: pain at nine, and a fever.", [
        nav("Recovery", "**/recovery"), wait(900),
        click(selector="input[type=range]"),
        *sum((press("ArrowRight", 120) for _ in range(4)), []),
        click(selector="[aria-label=Fever] button:has-text('Yes')"), wait(300),
        {"type": "type", "target": {"selector": "textarea"}, "text": "It's hot and I can't sleep", "delay": 35}]),
    ("alert", "That crosses a safety rule, so Alice's care team is alerted at once. No model guesswork.", [
        click(role="button", name="Send check-in", done=has("Sent to your team")), wait(2500)]),
    ("decide", "Doctor Kim sees it right away: the reason, and Alice's own words. One click, and Kim's decision is on record.", [
        *become("Dr. Kim", "**/clinician"), wait(1800),
        {"type": "scroll", "target": {"selector": "li:has-text('Alice needs a look')"}}, wait(1600),
        click(selector="li:has-text('Alice needs a look') button:has-text('Acknowledge')",
              done={"hidden": "li:has-text('Alice needs a look')", "timeout": 10000}), wait(900)]),
    ("refer", "Kim also checks on Dev, with every answer in view, and refers Dev to orthopedics.", [
        nav("Patients", "**/patients"), wait(1400),
        click(selector="main li button:has-text('Dev')", done=has("Check-ins")), wait(2200),
        {"type": "select", "target": {"label": "Service to refer to"}, "option": "Orthopedics"}, wait(400),
        click(role="button", name="Refer", done=has("Referred to Orthopedics")), wait(900),
        *press("Escape", 300)]),
    ("book", "Now that service opens up for Dev, who books a time in seconds. No two patients can get the same slot.", [
        *become("Dev Pain", "**/patient"), nav("Book", "**/book"), wait(500),
        click(selector="button:has-text('Orthopedics')", done={"stable": 400}), wait(500),
        click(selector="main li button:has-text('Book this time') >> nth=0", done=has("Confirm booking")), wait(1300),
        click(role="button", name="Confirm booking", done=has("Booked Orthopedics")), wait(900)]),
    ("assistant", "There's also a booking assistant, held to the same rules.", [
        nav("Assistant", "**/assistant"), wait(2500)]),
    ("ops", "Behind the scenes, agents spot low stock and draft the order. Lee approves it. Above five thousand dollars, it takes two people.", [
        *become("Lee", "**/ops"), wait(2600),
        click(selector="li:has-text('masks-n95') button:has-text('Approve')", done=has("Approved: 1,000")), wait(1500)]),
    ("fleet", "Any agent can be switched off instantly.", [
        nav("Fleet", "**/fleet"), wait(1300),
        click(selector="button[aria-label='procurement agent']", done=has("switched off")), wait(1300)]),
    ("audit", "And every action, by agent or human, is on the record.", [nav("Audit", "**/audit"), wait(2500)]),
    ("outro", "Relay. Agents watch. Rules check. People decide.", [
        click(role="button", name="Account menu", done={"visible": "[role=menuitem]:has-text('Switch person')"}),
        click(role="menuitem", name="Back to the story", done={"url": "http://localhost:3101/"}),
        *press("End", 5200)]),
]

playbook = {
    "app": {
        "url": "http://localhost:3101/",
        "viewport": {"width": 1600, "height": 900},
        "scale": 1.2,
        "zoom": 1,
        "colorScheme": "light",
        "setup": [{"run": "demo/relay/serve.sh"}],  # fresh demo data for every take
    },
    "tts": {"provider": "edge", "voice": "en-US-AndrewMultilingualNeural", "speed": 1.0},
    "recording": {"outputDir": ".", "fps": 30},
    "segments": [
        {"id": i, "narration": n, "intent": i, "timing": "parallel", "actions": a} for i, n, a in SEGMENTS
    ],
}
# JSON is valid YAML, so no YAML library is needed.
pathlib.Path(__file__).with_name("relay.yaml").write_text(json.dumps(playbook, indent=1))
