"""TF-IDF + Logistic Regression NLP classifier with pure-Python fallback."""

import math
import re
from collections import Counter

from app.ai.constants import (
    CIVIC_CATEGORIES,
    CRITICAL_KEYWORDS,
    HIGH_KEYWORDS,
    LOW_KEYWORDS,
    TRAINING_CORPUS,
    URGENT_KEYWORDS,
)

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline

    SKLEARN_AVAILABLE = True
except ImportError:  # pragma: no cover - fallback when scikit-learn isn't installed
    SKLEARN_AVAILABLE = False

TOKEN_RE = re.compile(r"[a-zA-Z]{2,}")


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text or "")]


def text_cosine_similarity(text_a: str, text_b: str) -> float:
    """Compute bag-of-words cosine similarity between two complaint texts."""
    tokens_a = tokenize(text_a)
    tokens_b = tokenize(text_b)
    if not tokens_a or not tokens_b:
        return 0.0
    counter_a = Counter(tokens_a)
    counter_b = Counter(tokens_b)
    common = set(counter_a.keys()) & set(counter_b.keys())
    dot = sum(counter_a[t] * counter_b[t] for t in common)
    norm_a = math.sqrt(sum(v * v for v in counter_a.values()))
    norm_b = math.sqrt(sum(v * v for v in counter_b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return round(dot / (norm_a * norm_b), 4)


def suggest_priority(text: str) -> str:
    """Infer suggested grievance priority from urgency cues in text (rule-based)."""
    lowered = (text or "").lower()
    if any(kw in lowered for kw in CRITICAL_KEYWORDS):
        return "critical"
    if any(kw in lowered for kw in URGENT_KEYWORDS):
        return "urgent"
    if any(kw in lowered for kw in HIGH_KEYWORDS):
        return "high"
    if any(kw in lowered for kw in LOW_KEYWORDS):
        return "low"
    return "medium"


class CivicNLPClassifier:
    """Classifies grievance text into civic categories."""

    def __init__(self):
        self._pipeline = None
        self._backend = "tfidf_cosine_fallback"
        self._doc_vectors: dict[str, Counter] = {}
        self._idf: dict[str, float] = {}
        self._fit()

    def _fit(self) -> None:
        texts = [doc for doc, _label in TRAINING_CORPUS]
        labels = [label for _doc, label in TRAINING_CORPUS]

        if SKLEARN_AVAILABLE:
            self._pipeline = Pipeline(
                [
                    ("tfidf", TfidfVectorizer(ngram_range=(1, 2), stop_words="english")),
                    ("clf", LogisticRegression(max_iter=1000)),
                ]
            )
            self._pipeline.fit(texts, labels)
            self._backend = "sklearn_tfidf_logreg"
        else:
            self._fit_fallback(texts, labels)

    def _fit_fallback(self, texts: list[str], labels: list[str]) -> None:
        grouped: dict[str, list[str]] = {c: [] for c in CIVIC_CATEGORIES}
        df: Counter = Counter()
        for text, label in zip(texts, labels):
            toks = tokenize(text)
            grouped.setdefault(label, []).extend(toks)
            for term in set(toks):
                df[term] += 1

        total_docs = len(texts)
        self._idf = {
            term: math.log((1 + total_docs) / (1 + count)) + 1.0
            for term, count in df.items()
        }
        for category, toks in grouped.items():
            tf = Counter(toks)
            total = sum(tf.values()) or 1
            self._doc_vectors[category] = {
                term: (count / total) * self._idf.get(term, 1.0)
                for term, count in tf.items()
            }

    def predict(self, text: str) -> dict:
        cleaned = (text or "").strip()
        tokens = tokenize(cleaned)
        is_gibberish = len(tokens) < 2 or len(set(tokens)) < 2

        if self._pipeline is not None:
            probs = self._pipeline.predict_proba([cleaned])[0]
            classes = list(self._pipeline.classes_)
            scores = {
                cls: round(float(prob), 4) for cls, prob in zip(classes, probs)
            }
        else:
            query_tf = Counter(tokens)
            total_q = sum(query_tf.values()) or 1
            q_vec = {
                term: (count / total_q) * self._idf.get(term, 1.0)
                for term, count in query_tf.items()
                if term in self._idf
            }
            q_norm = math.sqrt(sum(v * v for v in q_vec.values()))
            raw_scores = {}
            for cat, c_vec in self._doc_vectors.items():
                dot = sum(val * c_vec.get(term, 0.0) for term, val in q_vec.items())
                c_norm = math.sqrt(sum(v * v for v in c_vec.values()))
                raw_scores[cat] = dot / (q_norm * c_norm) if q_norm and c_norm else 0.0
            total_s = sum(raw_scores.values())
            if total_s > 0:
                scores = {k: round(v / total_s, 4) for k, v in raw_scores.items()}
            else:
                uniform = round(1.0 / len(CIVIC_CATEGORIES), 4)
                scores = {k: uniform for k in CIVIC_CATEGORIES}

        predicted = max(scores, key=scores.get)
        confidence = scores[predicted]
        if is_gibberish:
            confidence = round(min(confidence, 0.25), 4)

        return {
            "backend": self._backend,
            "predicted_category": predicted,
            "confidence": confidence,
            "scores": scores,
            "is_meaningful": not is_gibberish,
            "suggested_priority": suggest_priority(cleaned),
        }
