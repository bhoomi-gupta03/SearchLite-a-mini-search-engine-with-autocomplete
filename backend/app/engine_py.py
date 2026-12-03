"""Pure-Python fallback with the same API as the C++ engine.

Used only when the compiled `searchlite_engine` module is not installed
(e.g. quick local dev without a compiler).
"""
import heapq
import math
import re
from collections import OrderedDict, defaultdict

_TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str):
    return _TOKEN.findall(text.lower())


class SearchEngine:
    def __init__(self, cache_size: int = 256):
        self.postings = defaultdict(dict)   # term -> {doc_id: weighted count}
        self.doc_terms = {}                 # doc_id -> {term: weighted count}
        self.term_freq = defaultdict(int)   # term -> number of docs containing it
        self.cache = OrderedDict()
        self.cache_cap = cache_size

    def doc_count(self):
        return len(self.doc_terms)

    def cache_size(self):
        return len(self.cache)

    def add_document(self, doc_id, title, body):
        self.remove_document(doc_id)
        counts = defaultdict(int)
        for t in tokenize(title):
            counts[t] += 3
        for t in tokenize(body):
            counts[t] += 1
        for term, c in counts.items():
            self.postings[term][doc_id] = c
            self.term_freq[term] += 1
        self.doc_terms[doc_id] = dict(counts)
        self.cache.clear()

    def remove_document(self, doc_id):
        terms = self.doc_terms.pop(doc_id, None)
        if terms is None:
            return
        for term in terms:
            self.postings[term].pop(doc_id, None)
            self.term_freq[term] -= 1
            if not self.postings[term]:
                del self.postings[term]
            if self.term_freq[term] <= 0:
                del self.term_freq[term]
        self.cache.clear()

    def search(self, query, k=10):
        key = (query, k)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        n = len(self.doc_terms)
        scores = defaultdict(float)
        for term in set(tokenize(query)):
            posting = self.postings.get(term)
            if not posting:
                continue
            idf = math.log(1.0 + n / len(posting))
            for doc, count in posting.items():
                scores[doc] += (1.0 + math.log(count)) * idf
        top = heapq.nlargest(k, scores.items(), key=lambda kv: (kv[1], -kv[0]))
        if self.cache_cap > 0:
            self.cache[key] = top
            if len(self.cache) > self.cache_cap:
                self.cache.popitem(last=False)
        return top

    def suggest(self, prefix, k=8):
        p = prefix.lower()
        matches = [(t, c) for t, c in self.term_freq.items() if t.startswith(p)]
        return heapq.nlargest(k, matches, key=lambda tc: (tc[1], tc[0]))
