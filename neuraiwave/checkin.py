"""Work strain check: symptoms people who sit at computers often have.

Plain rules, all visible here. The questions are our own wording, not a
licensed or validated questionnaire. Findings are "fits a pattern like", never
"you have". Advice follows NHS pages listed in docs/RESEARCH.md.
"""

ROLES = {
    "developer": ("Developer", "Use shortcuts and a light keyboard, and stand up while code builds or tests run."),
    "writer": ("Writer", "Dictate some drafts, and edit in a different position than you write in."),
    "creator": ("Creator or designer", "Change hands or swap mouse and pen, and make cursor speed faster so "
                "your wrist travels less."),
    "researcher": ("Researcher or student", "Raise the screen or paper to eye level, and take reading away from "
                   "the desk when you can."),
    "gamer": ("Gamer", "Loosen your grip between rounds, and stand up after every match or every 45 minutes."),
    "office": ("Office work", "Take some calls standing, and put your most used tools within easy reach."),
    "other": ("Something else", "Change position often. The best posture is the next one."),
}
AGES = ("Under 18", "18 to 29", "30 to 44", "45 to 59", "60 or over")
HOURS = ("Under 4 hours", "4 to 8 hours", "8 to 12 hours", "Over 12 hours")
CHOICES = ("Never", "Sometimes", "Often", "Most days")

# id: (what to do, text). "now" is an emergency, "soon" needs a doctor quickly.
FLAGS = {
    "stroke": ("now", "Sudden weakness or numbness, a drooping face, or trouble speaking"),
    "back": ("now", "New trouble controlling your bladder or bowels, numbness around your genitals or "
                    "bottom, or weakness in both legs"),
    "chest": ("now", "Chest pain or trouble breathing"),
    "sight": ("now", "Sudden loss of vision or sudden severe eye pain"),
    "leg": ("soon", "One leg newly swollen, painful, or a different colour"),
    "hand": ("soon", "Numbness in a hand that never goes away, or a thumb muscle getting thinner"),
}

QUESTIONS = {
    "Hands and arms": {
        "thumb_tingle": "Numb or tingling thumb, index or middle finger",
        "night_hand": "Waking at night with a numb or painful hand, or shaking it for relief",
        "little_tingle": "Numb or tingling ring and little finger",
        "thumb_pain": "Pain on the thumb side of the wrist when gripping or lifting",
        "elbow_pain": "Pain at the elbow or forearm when gripping, typing or using a mouse",
        "weak_grip": "Weak grip, or dropping things",
    },
    "Eyes and head": {
        "dry_eyes": "Dry, burning, watery or tired eyes",
        "blur": "Blurred sight, or slow focus after looking away from the screen",
        "headache": "Headache after screen time",
    },
    "Neck, back and legs": {
        "neck": "Stiff or painful neck or shoulders",
        "neck_arm": "Pain or tingling that runs from the neck down an arm",
        "low_back": "Lower back pain during or after sitting",
        "back_leg": "Pain that runs from the back down a leg",
    },
    "Sleep and energy": {
        "sleep": "Trouble falling or staying asleep",
        "tired": "Waking up tired",
        "drained": "Feeling drained by work, or no longer caring about it",
    },
}
IDS = [q for group in QUESTIONS.values() for q in group]

# id: (area, name, questions, points for "some", points for "several", try, doctor)
RULES = {
    "carpal": ("Hand", "Pressed nerve at the wrist (carpal tunnel type)", ("thumb_tingle", "night_hand", "weak_grip"), 3, 5,
               "Keep the wrist straight, also at night with a splint. It can take up to 6 weeks to help.",
               "See a doctor if it is getting worse, does not go away, or your thumb feels weak."),
    "ulnar": ("Hand", "Irritated nerve at the elbow (cubital tunnel type)", ("little_tingle", "weak_grip"), 2, 4,
              "Do not lean on your elbows, and avoid keeping them sharply bent.",
              "See a doctor if numbness stays or your grip gets weaker."),
    "thumb": ("Hand", "Sore thumb tendon (De Quervain type)", ("thumb_pain",), 2, 3,
              "Rest the thumb from pinching, gripping and phone scrolling for a few days.",
              "See a doctor or physiotherapist if it is not better in a few weeks."),
    "forearm": ("Arm", "Overused forearm or elbow (repetitive strain type)", ("elbow_pain",), 2, 3,
                "Cut the task that hurts, use lighter clicks and a relaxed grip, and keep the arm moving.",
                "See a doctor or physiotherapist if it is getting worse or not going away."),
    "eyes": ("Eyes", "Digital eye strain", ("dry_eyes", "blur", "headache"), 3, 6,
             "Blink fully, look far away often, put the screen about an arm's length away and cut glare.",
             "Have an eye test, because needing new glasses causes the same symptoms."),
    "neck": ("Neck", "Neck and shoulder tension", ("neck",), 2, 3,
             "Raise the screen to eye level, drop your shoulders and move your neck gently through the day.",
             "See a doctor if it lasts more than a few weeks."),
    "neck_nerve": ("Neck", "Irritated nerve in the neck", ("neck_arm",), 2, 3,
                   "Avoid holding the head bent forward or a phone against your shoulder.",
                   "See a doctor, since pins and needles down an arm should be checked."),
    "back": ("Back", "Lower back pain from sitting", ("low_back",), 2, 3,
             "Stand and walk often, and support the lower back. Staying active helps more than rest.",
             "See a doctor if it does not improve in a few weeks or stops your daily activities."),
    "back_nerve": ("Back", "Irritated nerve in the back (sciatica type)", ("back_leg",), 2, 3,
                   "Keep moving gently and change position often.",
                   "See a doctor if it is not improving after a few weeks or is getting worse."),
    "sleep": ("Energy", "Not enough good sleep", ("sleep", "tired"), 3, 5,
              "Stop screens an hour before bed and get up at the same time every day.",
              "See a doctor if it goes on for months, or you snore loudly and wake up tired."),
    "burnout": ("Energy", "Overload (burnout type)", ("drained",), 2, 3,
                "Protect time off, and tell someone you trust how work feels.",
                "Talk to a doctor if low mood or hopelessness stays for two weeks. If you think about "
                "harming yourself, get help right away."),
}

NOTES = (
    "This is a first-level check, and it may not be accurate. It is not a diagnosis.",
    "It only suggests what your answers look like. Other conditions can feel the same, and several can "
    "happen together.",
    "The questions and cut-offs are our own and have not been tested against doctors' findings yet.",
    "If something worries you, see a doctor whatever this says.",
)


def clean(q):
    """Check answers from outside. Raises ValueError, TypeError or KeyError."""
    a, flags = q["answers"], q["flags"]
    if q["role"] not in ROLES or q["age"] not in AGES or q["hours"] not in HOURS:
        raise ValueError("choice")
    if not isinstance(a, dict) or set(a) != set(IDS) or any(type(v) is not int or not 0 <= v <= 3 for v in a.values()):
        raise ValueError("answers")
    if not isinstance(flags, list) or len(set(flags)) != len(flags) or not set(flags) <= set(FLAGS):
        raise ValueError("flags")
    return {"role": q["role"], "age": q["age"], "hours": q["hours"], "answers": a, "flags": flags}


def from_typing(facts):
    """What the app measured by itself, in plain words, with the areas it relates to."""
    out = []
    h, worn = facts.get("habits"), facts["wear"]["worn"]
    if worn:
        out.append((("Hand", "Arm", "Energy"), "Your typing gets worse during long sittings, which fits "
                    "tiredness or strain. It cannot show which."))
    if h and h["days"] >= 3:
        if h["longest"] >= 90:
            out.append((("Neck", "Back", "Eyes", "Arm"), f"Your longest sitting is usually about {h['longest']} "
                        "minutes without a 5 minute break."))
        if h["nights"] >= 3:
            out.append((("Energy", "Eyes"), f"You used the computer after midnight on {h['nights']} of the last 14 days."))
    return out


def judge(c, facts, emergency="112"):
    """Turn answers into findings. Measured facts add context but never create a finding."""
    a = c["answers"]
    measured = from_typing(facts)
    found = []
    for key, (area, name, ids, some, several, tip, doctor) in RULES.items():
        points = sum(a[i] for i in ids)
        lead = a[ids[0]] or (key == "carpal" and a["night_hand"] >= 2)
        if points < some or not lead:
            continue
        found.append({"id": key, "area": area, "name": name, "level": "several" if points >= several else "some",
                      "why": [TEXT[i] + ": " + CHOICES[a[i]].lower() for i in ids if a[i]],
                      "measured": [t for areas, t in measured if area in areas], "try": tip, "doctor": doctor})
    found.sort(key=lambda f: f["level"] != "several")
    urgent = [FLAGS[f][1] for f in c["flags"] if FLAGS[f][0] == "now"]
    soon = [FLAGS[f][1] for f in c["flags"] if FLAGS[f][0] == "soon"]
    if urgent:
        title, step = "Get emergency help now", f"Call {emergency}. You ticked: {'; '.join(urgent)}. Do not drive yourself."
    elif soon:
        title, step = "Contact a doctor today", f"You ticked: {'; '.join(soon)}. This needs a prompt check."
    elif found:
        title = "Some things to look at"
        step = "Your answers look like the patterns below. Try the tips, and repeat the check in two weeks."
    else:
        title = "Nothing stood out"
        step = "Your answers do not match a common strain pattern. That does not rule out a problem."
    return {"level": "now" if urgent else "soon" if soon else "some" if found else "none", "title": title,
            "step": step, "found": found, "measured": [t for _, t in measured], "role_tip": ROLES[c["role"]][1]}


TEXT = {k: t for g in QUESTIONS.values() for k, t in g.items()}
