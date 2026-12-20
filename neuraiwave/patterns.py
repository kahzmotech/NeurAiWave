"""Patterns described in research, as weights. See docs/EVIDENCE.md.

direction: +1 rises, 0 either way. The weights are engineering choices and have
not been clinically validated.
"""

PATTERNS = {
    "motor": {
        "name": "Movement change (Parkinson's-type)",
        "evidence": "Moderate evidence: 41 studies reviewed in 2022",
        "weights": {"hold": (.30, 1), "hold_var": (.25, 1), "asym": (.20, 0),
                    "latency": (.15, 1), "gap_var": (.10, 1)},
        "needs": ("hold", "hold_var"),
        "about": "Keys held longer and less evenly, often more on one side.",
        "next": "Ask a GP for a movement check, and mention any tremor, stiffness, "
                "smaller handwriting or loss of smell. They can refer you to a neurologist.",
    },
    "cognitive": {
        "name": "Memory and thinking change (MCI-type)",
        "evidence": "Limited evidence: 6 studies",
        "weights": {"pause": (.35, 1), "latency": (.25, 1), "rhythm": (.20, 1), "gap": (.20, 1)},
        "needs": ("pause", "rhythm"),
        "about": "More pauses and slower, less even typing.",
        "next": "Ask a GP for a short memory and thinking check. Blood tests can find "
                "treatable causes such as thyroid or vitamin B12 problems.",
    },
    "ms": {
        "name": "Hand function and fatigue (MS-type)",
        "evidence": "Limited evidence: smartphone studies only",
        "weights": {"latency": (.35, 1), "gap": (.30, 1), "hold": (.15, 1),
                    "fix": (.10, 1), "double": (.10, 1)},
        "needs": ("latency",),
        "about": "Slower movement between keys, with more slips.",
        "next": "See a GP, sooner if you also notice numbness, weakness, blurred or "
                "double vision, or trouble with balance.",
    },
    "mood": {
        "name": "Low mood or heavy stress",
        "evidence": "Limited evidence: mostly smartphone studies",
        "weights": {"rhythm": (.35, 1), "fix": (.30, 1), "latency": (.20, 1), "pause": (.15, 1)},
        "needs": ("rhythm",),
        "about": "Uneven speed and more corrections.",
        "next": "Think about how the past two weeks have felt. If low mood or worry "
                "has stayed with you, talk to a GP or someone you trust.",
    },
}

EVERYDAY = ["poor sleep", "alcohol", "a sore hand, wrist or shoulder", "cold hands",
            "a new keyboard, desk or chair", "new or changed medicine", "stress",
            "a different kind of typing, such as another language"]

LEVELS = ["learning", "steady", "watch", "doctor", "urgent"]

LEVEL_TEXT = {
    "learning": ("Learning how you type", "No conclusions yet. Keep typing as usual."),
    "steady": ("Steady", "Your typing matches your usual pattern. Nothing to do."),
    "watch": ("A mild change", "Think about the everyday causes first. If it is still here in "
              "two weeks, or you feel unwell, talk to a doctor."),
    "doctor": ("A clear, lasting change", "Book a routine doctor's visit and bring the report. "
               "It may have an everyday cause, and it is worth checking."),
    "urgent": ("A sudden change", "Do the quick check now."),
}

# BE-FAST stroke signs
SIGNS = {
    "balance": "Sudden dizziness, or trouble walking or balancing",
    "eyes": "Sudden blurred, double or lost vision",
    "face": "One side of the face droops when smiling",
    "arm": "One arm drifts down when both are raised, or feels weak or numb",
    "speech": "Slurred or muddled speech, or trouble understanding",
    "head": "A sudden, very severe headache, or confusion",
}
