"""Offline "demo mode" backends.

Demo mode lets the app run with no OpenAI key, so the web UI can be shown
anywhere. It is deliberately simple and is labelled as demo mode in the API
and the UI -- it is NOT the real RAG quality:

* ``HashingEmbeddings`` turns text into a bag-of-words vector by hashing each
  word into a fixed number of buckets. Texts that share words get similar
  vectors, so retrieval is keyword-like, not semantic.
* ``ExtractiveChat`` does not generate text. It picks the sentences from the
  retrieved excerpts that share the most words with the question.
"""
import hashlib
import math
import re
from types import SimpleNamespace

from langchain_core.embeddings import Embeddings

_WORD = re.compile(r"[a-z0-9$%.]+")
_STOP = {
    "the", "a", "an", "of", "to", "in", "on", "and", "or", "is", "was", "were", "are",
    "for", "by", "with", "what", "how", "much", "many", "did", "does", "do", "that",
    "this", "it", "its", "as", "at", "from", "be", "than", "which", "who", "when",
}


def _words(text: str) -> list[str]:
    found = (w.strip(".") for w in _WORD.findall(text.lower()))
    return [w for w in found if w and w not in _STOP]


class HashingEmbeddings(Embeddings):
    def __init__(self, size: int = 512) -> None:
        self.size = size

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self.size
        for word in _words(text):
            bucket = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16) % self.size
            vec[bucket] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class ExtractiveChat:
    """Stands in for the chat model: returns the best-matching source sentences."""

    def invoke(self, messages):
        prompt = messages[-1].content
        excerpts, _, question = prompt.partition("Question:")
        question = question.split("Answer using only")[0].strip()
        wanted = set(_words(question))

        # PDF text wraps at line ends, so join each excerpt's lines before splitting sentences.
        sentences = []
        for block in re.split(r"\[Excerpt[^\]]*\]", excerpts):
            flat = " ".join(block.split())
            sentences += [(sent.strip(), set(_words(sent))) for sent in re.split(r"(?<=[.!?])\s+", flat)]
        # Words found in many sentences (like "total") say little; rarer words count more.
        df = {w: sum(1 for _, ws in sentences if w in ws) for w in wanted}
        scored = []
        for sent, ws in sentences:
            score = sum(1 / df[w] for w in wanted if w in ws)
            if score:
                scored.append((score, sent))
        if not scored:
            text = "The retrieved excerpts do not seem to contain an answer to that question."
        else:
            scored.sort(key=lambda s: -s[0])
            text = " ".join(s for _, s in scored[:2])
        return SimpleNamespace(content=text)
