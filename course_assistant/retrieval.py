"""Small, dependency-free lexical retrieval used by offline mode and as a cross-check."""
from __future__ import annotations

import math
import re
from collections import Counter

from .guide import GUIDE, Section

# A deliberately small stopword list: dropping too much makes short questions empty.
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "can", "could", "did", "do", "does", "for", "from", "had", "has", "have",
    "he", "her", "here", "hers", "him", "his", "how", "i", "if", "in", "into",
    "is", "it", "its", "just", "me", "my", "no", "not", "of", "on", "or",
    "our", "out", "she", "should", "so", "some", "such", "than", "that", "the",
    "their", "them", "then", "there", "these", "they", "this", "those", "to",
    "too", "up", "very", "was", "we", "were", "what", "where", "which", "while",
    "who", "why", "will", "with", "would", "you", "your",
}

# Everyday wording -> words that actually occur in the guide. Keys are stems.
SYNONYMS: dict[str, list[str]] = {
    "deadline": ["access", "week", "end"],
    "expire": ["expire", "end"],
    "expir": ["expire", "end"],          # "expired"
    "end": ["end", "access"],
    "left": ["access", "week"],
    "time": ["week", "hour"],
    "more": ["extension"],
    "extra": ["extension"],
    "extend": ["extension"],
    "extension": ["extension"],
    "fail": ["fail", "attempt", "pass", "resubmit"],
    "retake": ["attempt", "resubmit"],
    "retry": ["attempt", "resubmit"],
    "resit": ["attempt", "resubmit"],
    "contact": ["help", "support"],
    "stuck": ["help", "support"],
    "broken": ["help", "support"],
    "loading": ["technical"],
    "grade": ["pass", "mark", "score"],
    "score": ["score", "pass", "mark"],
    "mark": ["mark", "score", "pass"],
    "sequence": ["order"],
    "cert": ["certificate"],
    "proof": ["certificate", "verify"],
    "certificate": ["certificate", "verify"],
    "teacher": ["mentor"],
    "reply": ["answer"],
    "quickly": ["day"],
    "when": ["day", "hour"],
    "get": ["arrive"],
    "long": ["week", "hour"],
    "take": ["finish"],
    "usually": ["about"],
    "hindi": ["english"],
    "language": ["english"],
    "check": ["verify"],
    "real": ["verify"],
    "complete": ["pass", "finish"],
    "both": ["two", "attempt"],
    "times": ["attempt"],
    "twice": ["two"],
    "single": ["one"],
    "enrol": ["enrolment", "access"],
    "enrolment": ["enrolment", "access"],
    "help": ["help", "support"],
    "technical": ["technical", "support"],
    "office": ["office", "hour"],
}

# Multi-word phrases are expanded before tokenisation.
PHRASES: dict[str, list[str]] = {
    "more time": ["extension", "access"],
    "extra time": ["extension"],
    "time left": ["access", "week"],
    "how long": ["week"],
    "how many modules": ["six", "module"],
    "office hours": ["office", "hour"],
    "working days": ["work", "day"],
}

MIN_SCORE = 1.0
MIN_MATCHED_TERMS = 2
# "course" appears everywhere, so a title hit on it alone is not evidence.
GENERIC_TERMS = {"course"}
TITLE_BOOST = 0.8


def _stem(word: str) -> str:
    """Very light stemming; enough to join plurals and simple verb forms."""
    if not word.isalpha() or len(word) <= 3:
        return word
    if word.endswith("ies") and len(word) > 4:
        word = word[:-3] + "y"
    elif word.endswith("zzes") and len(word) > 5:
        word = word[:-3]  # quizzes -> quiz
    elif word.endswith("sses") and len(word) > 5:
        word = word[:-2]  # passes -> pass
    elif word.endswith(("xes", "ches", "shes")) and len(word) > 4:
        word = word[:-2]
    elif word.endswith("ing") and len(word) > 5:
        word = word[:-3]
    elif word.endswith("ed") and len(word) > 4:
        word = word[:-2]
    elif word.endswith("es") and len(word) > 4:
        word = word[:-1]  # certificates -> certificate, not certificat
    elif word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    # runn -> run, pass -> pas (consistent on both sides)
    while len(word) > 3 and word[-1] == word[-2]:
        word = word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    """Lowercase, strip punctuation, drop stopwords, then stem."""
    text = text.lower().replace("§", " section ")
    words = re.findall(r"[a-z0-9]+", text)
    return [_stem(w) for w in words if w not in STOPWORDS]


def _query_terms(question: str) -> set[str]:
    lowered = question.lower()
    terms: set[str] = set()
    for phrase, expansions in PHRASES.items():
        if phrase in lowered:
            for expansion in expansions:
                terms.update(tokenize(expansion))
    for word in tokenize(question):
        terms.add(word)
        for synonym in SYNONYMS.get(word, []):
            terms.update(tokenize(synonym))
    return terms


def _index() -> list[dict]:
    docs = []
    for section in GUIDE:
        title_terms = tokenize(section.title)
        body_terms = tokenize(section.text)
        # Repeating title terms gives them a gentle boost without a separate field score.
        all_terms = body_terms + title_terms * 2
        docs.append(
            {
                "section": section,
                "counts": Counter(all_terms),
                "length": len(all_terms),
                "title_terms": set(title_terms),
            }
        )
    return docs


_DOCS = _index()
_AVG_LEN = sum(d["length"] for d in _DOCS) / len(_DOCS)
_DF = Counter()
for _doc in _DOCS:
    _DF.update(_doc["counts"].keys())


def _idf(term: str) -> float:
    df = _DF.get(term, 0)
    return math.log(1 + (len(_DOCS) - df + 0.5) / (df + 0.5))


def rank(question: str) -> list[tuple[Section, float]]:
    """Return qualifying sections, best first. Empty means retrieval found no match."""
    terms = _query_terms(question)
    if not terms:
        return []

    scored: list[tuple[Section, float, int, int]] = []
    for doc in _DOCS:
        counts = doc["counts"]
        matched = {t for t in terms if counts.get(t)}
        if not matched:
            continue
        title_matched = matched & doc["title_terms"]
        strong_title_match = title_matched - GENERIC_TERMS
        if len(matched) < MIN_MATCHED_TERMS and not strong_title_match:
            continue

        score = 0.0
        for term in matched:
            tf = counts[term]
            idf = _idf(term)
            denominator = tf + 1.2 * (1 - 0.75 + 0.75 * doc["length"] / _AVG_LEN)
            score += idf * (tf * 2.2) / denominator
            if term in title_matched:
                score += TITLE_BOOST * idf
        if score >= MIN_SCORE:
            scored.append((doc["section"], score, len(matched), len(title_matched)))

    scored.sort(key=lambda item: item[1], reverse=True)
    return [(section, score) for section, score, _, _ in scored]


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [part.strip() for part in parts if part.strip()]


def extractive_answer(question: str) -> tuple[str, list[str]] | None:
    """Return the best 1-2 sentences plus a section citation, or None below thresholds."""
    ranked = rank(question)
    if not ranked:
        return None

    section = ranked[0][0]
    terms = _query_terms(question)
    sentences = _sentences(section.text)
    if not sentences:
        return None

    scores = []
    for index, sentence in enumerate(sentences):
        sentence_terms = set(tokenize(sentence))
        scores.append((index, len(terms & sentence_terms)))

    # Multi-part and yes/no policy questions need a third sentence to include the limit.
    lowered = f" {question.lower()} "
    max_sentences = 3 if " and " in lowered or re.search(r"\b(can|could|may)\b", lowered) else 2
    best_index = max(scores, key=lambda item: (item[1], -item[0]))[0]
    chosen = {best_index}
    covered = terms & set(tokenize(sentences[best_index]))
    while len(chosen) < min(max_sentences, len(sentences)):
        remaining = [item for item in scores if item[0] not in chosen]
        next_index = max(
            remaining,
            key=lambda item: (
                len(terms & set(tokenize(sentences[item[0]])) - covered),
                item[1],
                -item[0],
            ),
        )[0]
        new_terms = terms & set(tokenize(sentences[next_index])) - covered
        if not new_terms:
            break
        chosen.add(next_index)
        covered |= new_terms

    # Yes/no policy questions should show the limit, not only the permission.
    if re.search(r"\b(can|could|may)\b", lowered):
        for index, sentence in enumerate(sentences):
            if index in chosen:
                continue
            if re.search(r"\b(cannot|can't|not|only|before|after|ended)\b", sentence, re.I):
                chosen.add(index)
                if len(chosen) >= min(3, len(sentences)):
                    break

    answer = " ".join(sentences[i] for i in sorted(chosen))
    return f"{answer} ({section.id})", [section.id]
