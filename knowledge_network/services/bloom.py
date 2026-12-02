"""Classify each question at one Bloom's taxonomy level, using the ACM verb table.

Verb table: "Bloom's for Computing" by the ACM CCECC
(https://ccecc.acm.org/assessment/blooms-for-computing), copied from its one-page verb table.
"Translate" is listed under both Understanding and Analyzing; it counts for both.

Two rule sets, so the effect of the one refinement round can be measured:

- `classify_v1` (baseline): count every ACM verb (any inflection) in the title and the
  code-free body. The level with the most matches wins.
- `classify_v2` (refined once, after checking v1 against the 60 development labels; the 40
  test labels were scored only after the rules were frozen):
  1. Where a verb appears matters: a title verb counts 2, a body verb 0.5. The title states
     what the person wants; bodies are long and full of incidental verbs ("I used...").
  2. Words that are often nouns in this tag ("linked list", "hash map", "data structure",
     "test case", "Java programming") only count when used as a verb: the first word of the
     title or body, right after a word like "how", "I" or "can", an -ing/-ed form right after
     "am"/"is", or after "to" when "to" follows a word like "how", "want" or "trying"
     ("how to list" counts, "list to map" does not).
  3. Question phrases that carry the level but contain no table verb, such as "time
     complexity" (Analyzing), "which data structure" (Evaluating), "how does ... work"
     (Understanding), "segmentation fault" or "expected output" (debugging, which the ACM
     table puts under Evaluating) and "you are given" (a problem that needs a new algorithm,
     Creating). A phrase counts 3, doubled in the title; at most one phrase per level per text.

After the test set was scored, two code reviews found bugs in v2 (noun -ing forms such as
"programming" counted as verbs; "and", "to", "one", "first" and "is" let nouns through;
overlapping phrases counted twice; "how does ... work" could span a whole body). They were
fixed with no other tuning and both sets rescored; docs/report.md gives the scores before and
after.

Both: a tie goes to the higher level (a question is placed at the most demanding thing it
asks), and a question with no match at all gets Applying, the most common level, flagged with
`matched = False`.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

LEVELS = ["Remembering", "Understanding", "Applying", "Analyzing", "Evaluating", "Creating"]
LEVEL_INDEX = {level: i for i, level in enumerate(LEVELS)}
DEFAULT_LEVEL = "Applying"

ACM_VERBS: dict[str, list[str]] = {
    "Remembering": [
        "define", "duplicate", "enumerate", "find", "identify", "label", "list", "locate",
        "memorize", "name", "recall", "recognize", "reference", "retrieve", "select", "state",
    ],
    "Understanding": [
        "annotate", "classify", "comment", "convert", "demonstrate", "describe",
        "differentiate", "discuss", "exemplify", "explain", "infer", "interpret", "paraphrase",
        "report", "summarize", "translate",
    ],
    "Applying": [
        "apply", "backup", "build", "calculate", "carry out", "code", "compile", "compute",
        "configure", "connect", "decrypt", "deploy", "diagram", "document", "edit", "encrypt",
        "execute", "graph", "illustrate", "implement", "install", "investigate", "iterate",
        "manipulate", "map", "measure", "modify", "operate", "perform", "produce", "provision",
        "randomize", "recover", "restore", "schedule", "solve", "store", "train", "use",
        "virtualize", "write",
    ],
    "Analyzing": [
        "analyze", "articulate", "attribute", "automate", "categorize", "compare",
        "contextualize", "contrast", "correlate", "decompose", "deconstruct", "deduce",
        "detect", "discriminate", "distinguish", "examine", "generalize", "integrate", "model",
        "monitor", "organize", "outline", "predict", "simulate", "structure", "trace",
        "translate", "update",
    ],
    "Evaluating": [
        "adapt", "administer", "appraise", "argue", "assess", "choose", "critique", "debate",
        "debug", "decide", "defend", "estimate", "evaluate", "judge", "justify", "optimize",
        "prioritize", "prove", "support", "test", "validate", "value", "verify",
    ],
    "Creating": [
        "assemble", "collaborate", "compose", "construct", "create", "design", "develop",
        "devise", "formulate", "generate", "hypothesize", "invent", "make", "plan", "program",
        "script", "secure", "visualize",
    ],
}

# Irregular forms and spelling variants (British -ise, past tenses) of table verbs.
IRREGULAR = {
    "find": ["found"], "make": ["made"], "write": ["wrote", "written"],
    "choose": ["chose", "chosen"], "build": ["built"], "prove": ["proven"],
    "analyze": ["analyse", "analysed", "analyses", "analysing"],
    "optimize": ["optimise", "optimised", "optimises", "optimising"],
    "memorize": ["memorise", "memorised", "memorising"],
    "recognize": ["recognise", "recognised", "recognising"],
    "summarize": ["summarise", "summarised", "summarising"],
    "categorize": ["categorise", "categorised", "categorising"],
    "organize": ["organise", "organised", "organising"],
    "generalize": ["generalise", "generalised", "generalising"],
    "visualize": ["visualise", "visualised", "visualising"],
    "randomize": ["randomise", "randomised", "randomising"],
    "virtualize": ["virtualise", "virtualised", "virtualising"],
    "prioritize": ["prioritise", "prioritised", "prioritising"],
    "hypothesize": ["hypothesise", "hypothesised", "hypothesising"],
    "model": ["modelled", "modelling"], "label": ["labelled", "labelling"],
}
# One-syllable-stressed verbs that double the last consonant: map -> mapped, mapping.
DOUBLE_FINAL = {"map", "plan", "debug", "program", "admit", "label", "model"}

# Verbs that are also everyday nouns or adjectives in data-structures questions.
NOUN_LIKE = {
    "list", "map", "graph", "structure", "model", "program", "code", "select", "store",
    "update", "test", "trace", "name", "label", "train", "document", "use", "design", "plan",
    "script", "measure", "schedule", "value", "support", "report", "comment", "edit",
    "reference", "state", "outline", "monitor", "diagram", "find", "backup", "duplicate",
    "attribute", "secure", "make", "build", "compile",
}
# -ing/-ed forms that are usually nouns or adjectives here ("Java programming question",
# "a hash mapping", "unit testing", "structured data"). Like NOUN_LIKE base forms, they only
# count after a verb cue ("I am mapping", "how to programming" does not occur).
NOUN_LIKE_FORMS = {
    "programming", "mapping", "testing", "coding", "scheduling", "modeling", "modelling",
    "labeling", "labelling", "structured", "structuring", "listing", "graphing", "planning",
    "scripting", "designing", "monitoring", "documenting", "tracing",
}
# Words after which a NOUN_LIKE word is read as a verb ("how do I store").
VERB_CUES = {
    "how", "i", "we", "you", "can", "could", "should", "would", "will", "shall", "must",
    "do", "does", "did", "please", "not", "cannot", "can't", "don't", "doesn't", "let's",
    "lets", "also", "just", "help", "they", "efficiently", "quickly", "properly",
    "correctly",
}
# Forms of "be" mark a verb only before -ing/-ed forms ("I am mapping", "it is structured"),
# never before a base noun ("Is list faster than array?").
BE_CUES = {"am", "is", "are", "was", "were", "be", "been", "i'm", "we're", "it's"}
# "to" is a verb cue only after these words: "how to list" yes, "convert list to map" no.
TO_CUES = {
    "how", "want", "wants", "wanted", "need", "needs", "needed", "trying", "try", "tried",
    "able", "way", "going", "like", "possible", "have", "has", "had", "used", "use", "where",
    "what", "when", "order", "best", "easiest", "fastest", "better", "attempting", "tries",
}


def inflections(verb: str) -> set[str]:
    """Base form plus -s, -ed and -ing forms, with simple English spelling rules."""
    if " " in verb:  # "carry out" -> "carries out", "carried out", "carrying out"
        head, tail = verb.split(" ", 1)
        return {f"{form} {tail}" for form in inflections(head)}
    forms = {verb}
    if verb.endswith("y") and verb[-2:-1] not in "aeiou":
        forms |= {verb[:-1] + "ies", verb[:-1] + "ied", verb + "ing"}
    elif verb.endswith("e"):
        forms |= {verb + "s", verb + "d", verb[:-1] + "ing"}
    elif verb.endswith(("s", "sh", "ch", "x", "z")):
        forms |= {verb + "es", verb + "ed", verb + "ing"}
    elif verb in DOUBLE_FINAL:
        forms |= {verb + "s", verb + verb[-1] + "ed", verb + verb[-1] + "ing"}
    else:
        forms |= {verb + "s", verb + "ed", verb + "ing"}
    irregular = IRREGULAR.get(verb, [])
    if verb in {"find", "make", "build"}:  # "finded", "maked", "builded" are not words
        forms.discard(verb + "ed")
    forms.update(irregular)
    return forms


@dataclass(frozen=True)
class VerbForm:
    base: str
    levels: tuple[str, ...]
    # True when this exact word is often a noun here: a NOUN_LIKE verb's base or -s form
    # ("list", "lists"), or a form in NOUN_LIKE_FORMS ("programming").
    needs_cue: bool


def _build_lexicon() -> tuple[dict[str, VerbForm], dict[str, VerbForm]]:
    by_base: dict[str, list[str]] = {}
    for level, verbs in ACM_VERBS.items():
        for verb in verbs:
            by_base.setdefault(verb, []).append(level)
    single: dict[str, VerbForm] = {}
    phrasal: dict[str, VerbForm] = {}
    for base, levels in by_base.items():
        for form in inflections(base):
            noun_form = base in NOUN_LIKE and form in {base, base + "s", base + "es"}
            entry = VerbForm(base, tuple(levels), noun_form or form in NOUN_LIKE_FORMS)
            (phrasal if " " in form else single)[form] = entry
    return single, phrasal


LEXICON, PHRASAL = _build_lexicon()
TOKEN_RE = re.compile(r"[a-z]+(?:'[a-z]+)?")

# Refinement (v2): phrases that signal a level without using a table verb.
PHRASES: dict[str, list[str]] = {
    "Remembering": [
        r"\bis there (?:a|an|any) (?:built-?in|standard|library|existing|name|term|known)\b",
        r"\bwhat is (?:this|it|the \w+) called\b", r"\bname (?:of|for) (?:this|the|a)\b",
        r"\bdoes (?:python|java|c\+\+|c#|javascript|the stl|stl) (?:have|provide|support)\b",
        r"\bis there (?:a|an) (?:\w+ )?(?:function|method|class|module|package)\b",
    ],
    "Understanding": [
        r"\bhow (?:does|do)\b[^.?!]{0,80}?\bwork(?:s|ing)?\b",
        r"\bwhat does\b[^.?!]{0,80}?\bmean\b",
        r"\bmeaning of\b", r"\bunderstand", r"\bexplanation\b", r"\bintuition\b",
        r"\bwhy (?:is|are|does|do|would|can't|cannot|isn't|doesn't) (?!my\b)",
        r"\bwhat (?:is|are) (?:a|an|the)\b", r"\bconfus", r"\bconcept\b",
    ],
    "Applying": [
        r"\bhow (?:do|can|could|would|should) (?:i|we|you|one)\b", r"\bhow to\b",
        r"\bis it possible to\b", r"\bway to\b",
    ],
    "Analyzing": [
        r"\btime complexity\b", r"\bspace complexity\b", r"\bbig[- ]?o\b", r"\bcomplexity of\b",
        r"\bo\(\s*[a-z0-9^ log*+]+\)", r"\bdifference(?:s)? between\b", r"\bvs\.?\b",
        r"\bversus\b", r"\bwhat does (?:this|the|my) (?:code|function|program|loop)\b",
        r"\boutput of\b", r"\brunning time\b", r"\brecurrence\b", r"\bworst[- ]case\b",
    ],
    "Evaluating": [
        r"\bbest (?:way|data structure|approach|practice|option|choice|method|algorithm)\b",
        r"\bbetter\b", r"\bmost efficient\b", r"\bmore efficient\b", r"\befficient(?:ly)?\b",
        r"\bfaster\b", r"\bfastest\b", r"\bperformance\b", r"\bwhich (?:one|data structure|is|approach|should)\b",
        r"\bshould i use\b", r"\berror\b", r"\bexception\b", r"\bsegmentation fault\b",
        r"\bsegfault\b", r"\bnot working\b", r"\bdoesn't work\b", r"\bdoes not work\b",
        r"\bisn't working\b", r"\bwrong\b", r"\bbug\b", r"\bfix\b", r"\bcrash", r"\bcorrect\b",
        r"\bpros and cons\b", r"\btrade-?offs?\b", r"\bis it (?:ok|okay|good|bad|a good idea)\b",
        # Added in the refinement round (dev-set errors): debugging and choosing cues.
        r"\bexpected output\b", r"\binstead of\b", r"\bunexpected", r"\btime limit\b",
        r"\bwarning\b", r"\bwhat(?:'s| is) wrong\b", r"\bwent wrong\b", r"\bfail(?:s|ing|ed)?\b",
        r"\bnot (?:returning|printing|getting|giving)\b", r"\bincompatible\b",
        r"\b(?:data ?structures?|collections?) (?:for|to use)\b", r"\boptimal\b",
        r"\bappropriate\b", r"\brecommend",
        r"\b(?:reduce|minimi[sz]e|improve|lower) (?:the )?(?:(?:time|space) )?complexity\b",
    ],
    "Creating": [
        r"\bdesign (?:a|an)\b", r"\b(?:data structure|structure) (?:that|which) (?:supports|can)\b",
        r"\bcome up with\b", r"\bfrom scratch\b", r"\bcustom data structure\b",
        r"\bmy own (?:data structure|implementation|class)\b",
        r"\bnew data structure\b",
        # Added in the refinement round: problem statements that ask for a new algorithm.
        r"\byou are given\b", r"\bthe task is to\b",
        r"\bgiven an? (?:array|graph|tree|string|list|matrix)\b",
    ],
}
COMPILED_PHRASES = {lvl: [re.compile(p) for p in pats] for lvl, pats in PHRASES.items()}


@dataclass
class BloomResult:
    level: str
    matched: bool
    scores: dict[str, float] = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall((text or "").lower())


def _verb_hits(tokens: list[str], refined: bool) -> list[tuple[VerbForm, str]]:
    """(entry, matched text) for every table verb in the tokens."""
    hits = []
    i = 0
    while i < len(tokens):
        pair = " ".join(tokens[i:i + 2])
        if pair in PHRASAL:
            hits.append((PHRASAL[pair], pair))
            i += 2
            continue
        entry = LEXICON.get(tokens[i])
        if entry is not None and (not refined or not entry.needs_cue or _verb_position(tokens, i)):
            hits.append((entry, tokens[i]))
        i += 1
    return hits


def _verb_position(tokens: list[str], i: int) -> bool:
    """Is tokens[i] used as a verb? First word of the text, or right after a verb cue."""
    if i == 0:
        return True
    previous = tokens[i - 1]
    if previous == "to":
        return i >= 2 and tokens[i - 2] in TO_CUES
    if previous in BE_CUES:
        return tokens[i] in NOUN_LIKE_FORMS
    return previous in VERB_CUES


def _pick(scores: Counter) -> tuple[str, bool]:
    best = max(scores.values(), default=0)
    if best <= 0:
        return DEFAULT_LEVEL, False
    tied = [lvl for lvl in LEVELS if scores.get(lvl, 0) == best]
    return max(tied, key=LEVEL_INDEX.__getitem__), True


def classify_v1(title: str, body: str) -> BloomResult:
    scores: Counter = Counter()
    evidence = []
    for entry, word in _verb_hits(tokenize(f"{title} {body}"), refined=False):
        for level in entry.levels:
            scores[level] += 1
        evidence.append(word)
    level, matched = _pick(scores)
    return BloomResult(level, matched, dict(scores), evidence)


def classify_v2(title: str, body: str, title_weight: float = 2.0, body_weight: float = 0.5,
                phrase_weight: float = 3.0) -> BloomResult:
    scores: Counter = Counter()
    evidence = []
    for text, verb_weight, place in ((title, title_weight, 2.0), (body, body_weight, 1.0)):
        for entry, word in _verb_hits(tokenize(text), refined=True):
            for level in entry.levels:
                scores[level] += verb_weight
            evidence.append(word)
        lowered = (text or "").lower()
        # At most one phrase per level per text, so overlapping patterns ("most efficient"
        # and "efficient") don't count the same words twice.
        for level, patterns in COMPILED_PHRASES.items():
            for pattern in patterns:
                found = pattern.search(lowered)
                if found:
                    scores[level] += phrase_weight * place
                    evidence.append(f'"{found.group(0)}"')
                    break
    level, matched = _pick(scores)
    return BloomResult(level, matched, dict(scores), evidence)


CLASSIFIERS = {"v1": classify_v1, "v2": classify_v2}


def accuracy_report(true: list[str], pred: list[str]) -> dict:
    """Accuracy, within-one-level accuracy, per-level precision/recall and a confusion matrix."""
    if len(true) != len(pred):
        raise ValueError("true and pred differ in length")
    unknown = sorted({x for x in list(true) + list(pred) if x not in LEVEL_INDEX})
    if unknown:
        raise ValueError(f"not Bloom's levels: {unknown}; use exactly one of {LEVELS}")
    n = len(true)
    correct = sum(t == p for t, p in zip(true, pred))
    within_one = sum(abs(LEVEL_INDEX[t] - LEVEL_INDEX[p]) <= 1 for t, p in zip(true, pred))
    confusion = {t: {p: 0 for p in LEVELS} for t in LEVELS}
    for t, p in zip(true, pred):
        confusion[t][p] += 1
    per_level = {}
    for level in LEVELS:
        tp = confusion[level][level]
        predicted = sum(confusion[t][level] for t in LEVELS)
        actual = sum(confusion[level].values())
        per_level[level] = {
            "support": actual,
            "precision": tp / predicted if predicted else None,
            "recall": tp / actual if actual else None,
        }
    return {
        "n": n,
        "accuracy": correct / n if n else 0.0,
        "within_one": within_one / n if n else 0.0,
        "per_level": per_level,
        "confusion": confusion,
    }
