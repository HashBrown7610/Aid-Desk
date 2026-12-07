"""Who handles what. Contact details come from DePaul's public pages (checked Dec 2026);
verify them before a demo, since offices move and rename (DePaul Central is now OneDePaul).

Each referral office has trigger patterns. The router counts matches; a question that
hits another office's patterns and no financial-aid patterns is referred, not answered.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Office:
    key: str
    name: str
    url: str
    handles: str
    phone: str = ""
    email: str = ""
    location: str = ""
    portal: str = ""  # online support-request form, shown as a button when set
    patterns: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict:
        return {k: getattr(self, k)
                for k in ("key", "name", "url", "handles", "phone", "email", "location", "portal")}

    def matches(self, text: str) -> list[str]:
        return [p for p in self.patterns if re.search(p, text, re.I)]


# OneDePaul is the walk-in/phone front desk for Financial Aid and the Registrar. Its current
# page lists only the Lincoln Park office (the Loop desk is no longer listed).
ONEDEPAUL_LOCATION = "OneDePaul, Lincoln Park Campus: Schmitt Academic Center (SAC) Suite 101, 2320 N Kenmore Ave"
ONEDEPAUL_PORTAL = "https://my.depaul.edu/mydepaul/s/contact-support-public"

REFUND = r"\brefunds?\b"  # shared with Student Accounts; see route()

FINANCIAL_AID = Office(
    key="finaid",
    name="Office of Financial Aid (via OneDePaul)",
    url="https://www.depaul.edu/admission-and-aid/financial-aid/Pages/contact-us.aspx",
    handles="FAFSA, aid offers, verification, grants, loans, scholarships, disbursement",
    phone="(312) 362-8610", email="OneDePaul@depaul.edu", location=ONEDEPAUL_LOCATION, portal=ONEDEPAUL_PORTAL,
    patterns=(
        r"\bfafsa\b", r"\bfinancial aid\b", r"\baid\b", r"\bgrants?\b", r"\bloans?\b", r"\bpell\b",
        r"\bscholarships?\b", r"\bdisburs", r"\bSAI\b", r"student aid index", r"\bwork[- ]?study\b",
        r"\bverification\b", r"\bMAP grant\b", r"\bSAP\b", r"satisfactory academic progress",
        r"\bcost of attendance\b", r"\bentrance counseling\b", r"\bmpn\b", r"\bplus loan\b",
        r"\bhalf[- ]time\b", r"\bfull[- ]time\b", r"\bcensus date\b", REFUND,
    ),
)

REFERRAL_OFFICES: tuple[Office, ...] = (
    Office(
        key="isss",
        name="International Student and Scholar Services (ISS)",
        url="https://offices.depaul.edu/global-engagement/student-resources/student-services/Pages/default.aspx",
        handles="F-1/J-1 immigration status, I-20/DS-2019, OPT/CPT, travel signatures, visa letters",
        phone="312-362-8376", email="iss@depaul.edu", location="DePaul Center, Suite 9300",
        patterns=(
            r"\bvisa\b", r"\bF-?1\b", r"\bJ-?1\b", r"\bI-?20\b", r"\bDS-?2019\b", r"\bOPT\b", r"\bCPT\b",
            r"\bSEVIS\b", r"\bimmigration\b", r"\btravel signature\b", r"\binternational student",
            r"\bwork authori[sz]ation\b", r"\bstatus (letter|maintenance)\b", r"\breduced course load\b",
        ),
    ),
    Office(
        key="registrar",
        name="Office of the University Registrar",
        url="https://offices.depaul.edu/university-registrar/",
        handles="transcripts, enrollment and degree verification, grades, records, name changes",
        phone="(312) 362-8610", email="OneDePaul@depaul.edu", location=ONEDEPAUL_LOCATION, portal=ONEDEPAUL_PORTAL,
        patterns=(
            r"\btranscripts?\b", r"\benrollment verification\b", r"\bdegree verification\b",
            r"\bdiploma\b", r"\bgrade change\b", r"\bchange (my|a) grade\b", r"\bdegree conferral\b",
            r"\bname change\b", r"\bFERPA\b", r"\bregister for (a )?class",
            # proof of enrollment, worded however students write it
            r"\bproof of enroll?ment\b", r"\bproof (that )?i'?m enrolled\b", r"\benroll?ment letter\b",
        ),
    ),
    Office(
        key="student_accounts",
        name="Student Financial Accounts",
        url="https://offices.depaul.edu/student-financial-accounts",
        handles="tuition bills, ePay/eBill, payment plans, late fees, financial holds, 1098-T, international payments",
        phone="(312) 362-8610", email="studentaccounts@depaul.edu",
        patterns=(
            r"\bpay (my )?(bill|tuition|balance)\b", r"\bepay\b", r"\bebill\b", r"\bpayment plan\b",
            r"\blate fee\b", r"\bflywire\b", r"\bfinancial hold\b", r"\b1098-?T\b", r"\btuition insurance\b",
            r"\bauthori[sz]ed (user|payer)\b", r"\btuition due date\b", r"\bdirect deposit\b",
            r"\bbalance due\b", r"\binternational payment\b",
        ),
    ),
)

ALL_OFFICES = {o.key: o for o in (FINANCIAL_AID, *REFERRAL_OFFICES)}


@dataclass
class Route:
    referrals: list[Office]       # other offices this question belongs to (best first)
    is_financial_aid: bool        # question also contains financial-aid topics
    aid_part: str = ""            # the financial-aid part of a two-in-one question (else the question)

    @property
    def refer_only(self) -> bool:
        """Belongs elsewhere and has no financial-aid angle: refer, do not answer."""
        return bool(self.referrals) and not self.is_financial_aid


def route(question: str) -> Route:
    scored = [(len(o.matches(question)), o) for o in REFERRAL_OFFICES]
    referrals = [o for n, o in sorted(scored, key=lambda t: -t[0]) if n > 0]
    # Remove phrases another office claimed ("enrollment verification") before checking for
    # financial-aid terms, so FA's generic "verification" doesn't steal them.
    rest = question
    for o in referrals:
        for p in o.patterns:
            rest = re.sub(p, " ", rest, flags=re.I)
    fa_hits = FINANCIAL_AID.matches(rest)
    # "refund" alone is shared with Student Accounts; when that office matched too, it should
    # not by itself mark FA. Next to another office (ISS, Registrar) it is an aid topic.
    shares_refunds = any(o.key == "student_accounts" for o in referrals)
    is_fa = any(p != REFUND or not shares_refunds for p in fa_hits)
    if not referrals and fa_hits:
        is_fa = True
    aid_part = question
    if referrals and is_fa:
        aid_part = _aid_part(question, referrals) or re.sub(r"\s+", " ", rest).strip()
    return Route(referrals=referrals, is_financial_aid=is_fa, aid_part=aid_part)


# Clause boundaries in a two-in-one question: "...my I-20 and also when do refunds come out?"
_CLAUSE_SEP = re.compile(r"(\s*(?:[?!.;,]+|\band also\b|\balso\b|\bbut\b|\bplus\b|\band\b)\s*)", re.I)


def _aid_part(question: str, referrals: list[Office]) -> str:
    """Drop the clauses that belong to another office; keep the rest in order. Returns "" if
    the question doesn't split (one clause), so the caller can fall back."""
    pieces = _CLAUSE_SEP.split(question)
    clauses, seps = pieces[0::2], pieces[1::2] + [""]
    if len([c for c in clauses if c.strip()]) < 2:
        return ""
    kept: list[str] = []
    for clause, sep in zip(clauses, seps):
        if not clause.strip() or any(o.matches(clause) for o in referrals):
            continue
        if kept:
            kept.append(" and ")
        kept.append(clause.strip())
    text = "".join(kept).strip()
    if text and question.rstrip().endswith("?"):
        text += "?"
    return text
