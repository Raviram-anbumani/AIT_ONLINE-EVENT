"""Central configuration and starter templates for the Decade Dash Proctored Coding Arena."""

from typing import Final

RULES_VERSION: Final[str] = "2026.1"
MAX_EXITS_PER_CHALLENGE: Final[int] = 3
MAX_SOURCE_CODE_BYTES: Final[int] = 65536

SUPPORTED_LANGUAGES_META: Final[list[dict[str, str]]] = [
    {
        "id": "c",
        "label": "C",
        "monaco_id": "c",
        "extension": ".c",
        "starter_code": (
            "#include <stdio.h>\n\n"
            "int main(void) {\n"
            "    // Write your C solution here\n"
            "    return 0;\n"
            "}\n"
        ),
    },
    {
        "id": "cpp",
        "label": "C++",
        "monaco_id": "cpp",
        "extension": ".cpp",
        "starter_code": (
            "#include <bits/stdc++.h>\n"
            "using namespace std;\n\n"
            "class Solution {\n"
            "public:\n"
            "    // Implement your C++ solution method\n"
            "};\n"
        ),
    },
    {
        "id": "java",
        "label": "Java",
        "monaco_id": "java",
        "extension": ".java",
        "starter_code": (
            "import java.util.*;\n\n"
            "class Solution {\n"
            "    // Implement your Java solution method\n"
            "}\n"
        ),
    },
    {
        "id": "python3",
        "label": "Python 3",
        "monaco_id": "python",
        "extension": ".py",
        "starter_code": (
            "class Solution:\n"
            "    def solve(self):\n"
            "        # Write your Python 3 solution here\n"
            "        pass\n"
        ),
    },
    {
        "id": "javascript",
        "label": "JavaScript",
        "monaco_id": "javascript",
        "extension": ".js",
        "starter_code": (
            "/**\n"
            " * Implement your JavaScript solution here\n"
            " */\n"
            "var solve = function() {\n"
            "    \n"
            "};\n"
        ),
    },
]

SUPPORTED_LANGUAGE_IDS: Final[tuple[str, ...]] = tuple(
    item["id"] for item in SUPPORTED_LANGUAGES_META
)
LANGUAGE_MAP: Final[dict[str, dict[str, str]]] = {
    item["id"]: item for item in SUPPORTED_LANGUAGES_META
}
DEFAULT_ENABLED_LANGUAGES: Final[list[str]] = list(SUPPORTED_LANGUAGE_IDS)

CODING_ASSESSMENT_RULES: Final[list[str]] = [
    "Students must solve the assigned daily problem inside the Decade Dash coding arena.",
    "Students must read and accept the assessment instructions before starting.",
    "Students must remain in fullscreen during the coding assessment.",
    "Students must solve problems independently.",
    "Unauthorized external assistance and copying or pasting solutions are prohibited.",
    "Students must submit their source code through the Submit for Verification option.",
    "Latest Submission Is Considered for Review: Students may submit updated versions of their solution for the same daily challenge within the open competition window. Only the most recently submitted version will appear in the active admin review queue, while earlier versions remain stored for record-keeping.",
    "Before every submission, carefully review your code and language selection and confirm that you want to replace any previous submission for review.",
    "Submitted solutions are manually evaluated by event administrators.",
    "Submitting code or replacing a pending submission does not consume an exit attempt.",
    "An unsuccessful code submission or admin rejection does not itself consume an exit attempt.",
    "An attempt is consumed only when the student confirms exiting the coding arena without an Accepted result.",
    f"Each student is permitted a maximum of {MAX_EXITS_PER_CHALLENGE} unsuccessful coding-arena exits per daily challenge.",
    "An Accepted admin verification completes and locks the challenge.",
    "The daily challenge must be completed within its applicable competition-day window.",
]

CODING_TIME_BONUS_RULES: Final[list[str]] = [
    "Bonus points are calculated using accumulated active coding time, not the clock time at which code is submitted.",
    "Active coding time is accumulated across permitted coding sessions.",
    "Time spent outside the coding arena and time spent waiting for admin verification are excluded.",
    "The applicable bonus is awarded only after the admin accepts the submitted solution.",
    "Faster active solving time receives a higher configured bonus.",
    "The coding-time bonus tiers and points are controlled by the competition scoring configuration.",
    "The old hour-based submission bonus has been discontinued.",
]

ADMIN_VERIFICATION_RULES: Final[list[str]] = [
    "Admins review submitted student code manually in the Verification Queue.",
    "Admins copy the complete submitted source code.",
    "Admins open the configured LeetCode problem URL (admin-only verification reference).",
    "Admins execute and inspect the solution on LeetCode.",
    "Admins record Accepted or Rejected in Decade Dash with optional review feedback.",
    "Acceptance triggers the automated scoring engine (difficulty points + coding active-time bonus + streak milestones) exactly once.",
    "The admin dashboard displays active coding time, exit attempts, submission history, and full scoring breakdowns.",
    "Duplicate point awards are blocked by transactional uniqueness and idempotency keys.",
    "All admin verification actions are permanently recorded in Audit Logs.",
]

CONSENT_STATEMENT: Final[str] = (
    "I have read and understood the instructions and agree to follow the assessment rules."
)


def normalize_enabled_languages(languages: list[str] | None) -> list[str]:
    """Filter and preserve canonical order of supported languages."""
    if not languages:
        return list(DEFAULT_ENABLED_LANGUAGES)
    allowed = {lang.strip().lower() for lang in languages if isinstance(lang, str)}
    resolved = [lang for lang in SUPPORTED_LANGUAGE_IDS if lang in allowed]
    return resolved or list(DEFAULT_ENABLED_LANGUAGES)


def build_default_starter_code_map(
    overrides: dict[str, str] | None = None,
) -> dict[str, str]:
    """Merge challenge-specific starter code overrides over language defaults."""
    merged = {
        item["id"]: item["starter_code"] for item in SUPPORTED_LANGUAGES_META
    }
    if isinstance(overrides, dict):
        for lang_id, code in overrides.items():
            if lang_id in LANGUAGE_MAP and isinstance(code, str) and code.strip():
                merged[lang_id] = code
    return merged
