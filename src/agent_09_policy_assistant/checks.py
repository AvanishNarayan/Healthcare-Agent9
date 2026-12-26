"""Plain-Python checks used by the agent. No model, database or network needed,
so these run in a fraction of a second and are easy to test."""
import re

STOPWORDS = {
    "that", "this", "from", "with", "have", "must", "should", "will", "there",
    "their", "they", "your", "also", "than", "then", "been", "were", "what",
    "which", "when", "into", "only", "each", "every", "because", "about",
    "these", "those", "after", "before", "other", "such", "does", "shall",
}
# Neutral words an answer may use without them being in the excerpt.
FILLER = {
    "according", "policy", "policies", "states", "stated", "state", "stating",
    "excerpt", "excerpts", "document", "documents", "used", "uses", "using",
    "would", "could", "require", "required", "requires", "need", "needs",
    "needed", "based", "provided", "please", "check", "refer", "answer",
    "following", "follows", "include", "includes", "included", "staff",
    "hospital",
}
NUMBER_WORDS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
    "seven": "7", "eight": "8", "nine": "9", "ten": "10", "twelve": "12",
    "twenty": "20", "thirty": "30",
}


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s", "ly"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def content_words(text: str) -> set[str]:
    """Meaningful words and numbers in a text. Number words become digits, and
    list numbering such as '3.' at the start of a line is ignored."""
    text = re.sub(r"(?m)^\s*\d+\.\s", "", text)
    found: set[str] = set()
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in NUMBER_WORDS:
            found.add(NUMBER_WORDS[word])
        elif word.isdigit():
            found.add(word)
        elif len(word) >= 4 and word not in STOPWORDS and word not in FILLER:
            found.add(_stem(word))
    return found


def _numbers(words: set[str]) -> set[str]:
    return {w for w in words if w.isdigit()}


def unsupported_numbers(answer: str, source_text: str) -> set[str]:
    """Numbers in the answer that appear nowhere in the source text."""
    return _numbers(content_words(answer)) - _numbers(content_words(source_text))


def word_coverage(answer: str, source_text: str) -> float:
    """Share of the answer's (non-number) content words found in the source."""
    answer_words = content_words(answer) - _numbers(content_words(answer))
    if not answer_words:
        return 1.0
    return len(answer_words & content_words(source_text)) / len(answer_words)


def pick_citations(question: str, answer: str, texts: list[str],
                   hinted: list[int] | None = None) -> list[int]:
    """Decide which excerpts (0-based) support the answer. Rarer words count
    more, so a topic word such as 'fall' outweighs common ones such as 'within'.
    The model's own source numbers (1-based) are used only to break ties."""
    word_sets = [content_words(t) for t in texts]
    wanted = content_words(f"{question} {answer}")
    doc_freq = {w: sum(1 for s in word_sets if w in s) for w in wanted}
    weights = {w: 1.0 / n for w, n in doc_freq.items() if n > 0}
    total = sum(weights.values()) or 1.0
    scores = [sum(weights[w] for w in weights if w in s) / total for s in word_sets]
    best = max(scores)
    candidates = [i for i, s in enumerate(scores) if s > 0 and s >= best * 0.85]
    hinted_zero = {h - 1 for h in (hinted or [])}
    preferred = [i for i in candidates if i in hinted_zero]
    return preferred or candidates[:1] or [scores.index(best)]


def topic_overlap(text_a: str, text_b: str) -> float:
    """How much two texts talk about the same things (0 to 1), ignoring numbers."""
    a = content_words(text_a) - _numbers(content_words(text_a))
    b = content_words(text_b) - _numbers(content_words(text_b))
    return len(a & b) / len(a | b) if a | b else 0.0


def numbers_differ(text_a: str, text_b: str) -> bool:
    return _numbers(content_words(text_a)) != _numbers(content_words(text_b))


def unverified_numbers(answer: str, texts: list[str], doc_ids: list[str],
                       picked: list[int]) -> set[str]:
    """Numbers in the answer that are missing from every excerpt of the
    documents the answer is cited to. This catches a real number attached to
    the wrong topic (for example the Code Blue number given as the fire number)."""
    cited_docs = {doc_ids[i] for i in picked}
    cited_text = " ".join(t for t, d in zip(texts, doc_ids) if d in cited_docs)
    return unsupported_numbers(answer, cited_text)


def unsupported_sentences(answer: str, texts: list[str], doc_ids: list[str],
                          picked: list[int], min_coverage: float = 0.6) -> list[str]:
    """Sentences of the answer that the cited documents do not support.
    Every claim must be backed by the document it is cited to, so a true-sounding
    sentence taken from a different, uncited document is caught."""
    cited_docs = {doc_ids[i] for i in picked}
    cited_text = " ".join(t for t, d in zip(texts, doc_ids) if d in cited_docs)
    problems = []
    for sentence in re.split(r"(?<=[.!?])\s+", answer.strip()):
        words = content_words(sentence)
        if not (words - _numbers(words)):
            continue  # nothing to check, for example "Yes." or "No."
        if word_coverage(sentence, cited_text) < min_coverage:
            problems.append(sentence)
    return problems
