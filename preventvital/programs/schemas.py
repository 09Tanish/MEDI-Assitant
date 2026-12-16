"""User-facing texts for preventive programs (PR 7).

No clinical content here: that comes only from approved configurations.
"""

DEMO_LABEL = "DEMONSTRATION ONLY — Synthetic program criteria, not medically validated."

UNAVAILABLE_MESSAGE = ("Preventive programs are not available: no clinically reviewed program has been configured. "
                       "This says nothing about your health.")
PRODUCTION_NOTE = ("PreventVital ships without clinical programs, eligibility criteria or prioritization policies. A "
                   "program appears only after a clinician approves a cited, versioned configuration.")
GENERAL_NOTE = ("Program suggestions are educational. Eligibility is not a diagnosis, and not being eligible is not an "
                "assessment of your health. You decide whether to join; you are never enrolled automatically.")
CRITICAL_FIRST_NOTE = ("A result below needs prompt attention. It is shown before any program suggestion. Contact your "
                       "doctor or the laboratory promptly; if you feel unwell or this is an emergency, call 112.")
PROGRESS_NOTE = ("Progress counts the activities you completed and your own goal check-ins. It does not measure or "
                 "claim any change in your health.")
LAB_HISTORY_NOTE = ("Your confirmed lab results for the tests this program's criteria read, shown for reference. "
                    "Changes in these results are not attributed to the program.")
EVIDENCE_INVALIDATED_NOTE = ("The lab evidence behind this program suggestion was deleted or withdrawn, so it is no "
                             "longer shown. Your participation and progress are kept.")
NO_PERSONALIZATION_NOTE = ("Sign in and allow lab report processing to see whether approved eligibility criteria "
                           "apply to you. Browsing programs never uses your health data.")
