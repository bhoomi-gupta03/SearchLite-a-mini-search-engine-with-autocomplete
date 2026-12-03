// SearchLite engine: Trie + inverted index + TF-IDF + min-heap top-K + LRU cache.
#pragma once
#include <algorithm>
#include <cctype>
#include <cmath>
#include <functional>
#include <list>
#include <memory>
#include <optional>
#include <queue>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace sl {

// Lowercase alphanumeric tokens. O(n) in input length.
inline std::vector<std::string> tokenize(const std::string& text) {
    std::vector<std::string> out;
    std::string cur;
    for (unsigned char ch : text) {
        if (std::isalnum(ch)) {
            cur.push_back(static_cast<char>(std::tolower(ch)));
        } else if (!cur.empty()) {
            out.push_back(std::move(cur));
            cur.clear();
        }
    }
    if (!cur.empty()) out.push_back(std::move(cur));
    return out;
}

// Prefix tree with per-word frequency. add O(L); suggest O(P + M log K)
// where P = prefix length, M = words under the prefix, K = result size.
class Trie {
    struct Node {
        std::unordered_map<char, std::unique_ptr<Node>> next;
        long freq = 0;
        bool is_word = false;
    };
    std::unique_ptr<Node> root_ = std::make_unique<Node>();

    using Entry = std::pair<long, std::string>;  // (freq, word)
    using MinHeap = std::priority_queue<Entry, std::vector<Entry>, std::greater<Entry>>;

    static void collect(const Node* n, std::string& path, size_t k, MinHeap& heap) {
        if (n->is_word && n->freq > 0) {
            heap.emplace(n->freq, path);
            if (heap.size() > k) heap.pop();  // keep only the K best
        }
        for (const auto& kv : n->next) {
            path.push_back(kv.first);
            collect(kv.second.get(), path, k, heap);
            path.pop_back();
        }
    }

public:
    // delta may be negative (document removed). Words with freq <= 0 are hidden.
    void add(const std::string& word, long delta = 1) {
        Node* n = root_.get();
        for (char c : word) {
            auto& slot = n->next[c];
            if (!slot) slot = std::make_unique<Node>();
            n = slot.get();
        }
        n->is_word = true;
        n->freq += delta;
    }

    std::vector<std::pair<std::string, long>> suggest(const std::string& prefix, size_t k) const {
        if (k == 0) return {};
        const Node* n = root_.get();
        for (char c : prefix) {
            auto it = n->next.find(c);
            if (it == n->next.end()) return {};
            n = it->second.get();
        }
        MinHeap heap;
        std::string path = prefix;
        collect(n, path, k, heap);
        std::vector<std::pair<std::string, long>> out;
        while (!heap.empty()) {
            out.emplace_back(heap.top().second, heap.top().first);
            heap.pop();
        }
        std::reverse(out.begin(), out.end());  // highest frequency first
        return out;
    }
};

// Generic O(1) LRU cache (doubly linked list + hash map).
template <typename K, typename V>
class LRUCache {
    using Item = std::pair<K, V>;
    size_t cap_;
    std::list<Item> items_;
    std::unordered_map<K, typename std::list<Item>::iterator> index_;

public:
    explicit LRUCache(size_t cap) : cap_(cap) {}

    std::optional<V> get(const K& key) {
        auto it = index_.find(key);
        if (it == index_.end()) return std::nullopt;
        items_.splice(items_.begin(), items_, it->second);  // move to front
        return it->second->second;
    }

    void put(const K& key, V value) {
        if (cap_ == 0) return;
        auto it = index_.find(key);
        if (it != index_.end()) {
            it->second->second = std::move(value);
            items_.splice(items_.begin(), items_, it->second);
            return;
        }
        items_.emplace_front(key, std::move(value));
        index_[key] = items_.begin();
        if (items_.size() > cap_) {
            index_.erase(items_.back().first);
            items_.pop_back();
        }
    }

    void clear() { items_.clear(); index_.clear(); }
    size_t size() const { return items_.size(); }
};

using Hit = std::pair<int, double>;  // (doc id, score)

class SearchEngine {
    // term -> (doc id -> weighted term count)
    std::unordered_map<std::string, std::unordered_map<int, int>> postings_;
    // doc id -> its terms (needed to remove a document cleanly)
    std::unordered_map<int, std::unordered_map<std::string, int>> doc_terms_;
    Trie trie_;
    LRUCache<std::string, std::vector<Hit>> cache_;

public:
    explicit SearchEngine(size_t cache_size = 256) : cache_(cache_size) {}

    size_t doc_count() const { return doc_terms_.size(); }
    size_t cache_size() const { return cache_.size(); }

    void add_document(int id, const std::string& title, const std::string& body) {
        remove_document(id);  // makes updates idempotent
        std::unordered_map<std::string, int> counts;
        for (const auto& t : tokenize(title)) counts[t] += 3;  // title weighs more
        for (const auto& t : tokenize(body)) counts[t] += 1;
        for (const auto& kv : counts) {
            postings_[kv.first][id] = kv.second;
            trie_.add(kv.first, 1);
        }
        doc_terms_[id] = std::move(counts);
        cache_.clear();
    }

    void remove_document(int id) {
        auto it = doc_terms_.find(id);
        if (it == doc_terms_.end()) return;
        for (const auto& kv : it->second) {
            auto p = postings_.find(kv.first);
            if (p != postings_.end()) {
                p->second.erase(id);
                if (p->second.empty()) postings_.erase(p);
            }
            trie_.add(kv.first, -1);
        }
        doc_terms_.erase(it);
        cache_.clear();
    }

    // TF-IDF ranking; top-K picked with a size-K min-heap: O(M log K).
    std::vector<Hit> search(const std::string& query, size_t k = 10) {
        const std::string key = query + "|" + std::to_string(k);
        if (auto cached = cache_.get(key)) return *cached;

        const double n_docs = static_cast<double>(doc_terms_.size());
        std::unordered_map<int, double> scores;
        std::unordered_set<std::string> seen;
        for (const auto& term : tokenize(query)) {
            if (!seen.insert(term).second) continue;
            auto p = postings_.find(term);
            if (p == postings_.end()) continue;
            const double idf = std::log(1.0 + n_docs / static_cast<double>(p->second.size()));
            for (const auto& kv : p->second)
                scores[kv.first] += (1.0 + std::log(static_cast<double>(kv.second))) * idf;
        }

        // min-heap on score; on ties the larger id is evicted first
        auto worse = [](const Hit& a, const Hit& b) {
            return a.second != b.second ? a.second > b.second : a.first < b.first;
        };
        std::priority_queue<Hit, std::vector<Hit>, decltype(worse)> heap(worse);
        if (k > 0) {
            for (const auto& kv : scores) {
                heap.emplace(kv.first, kv.second);
                if (heap.size() > k) heap.pop();
            }
        }
        std::vector<Hit> out;
        while (!heap.empty()) { out.push_back(heap.top()); heap.pop(); }
        std::reverse(out.begin(), out.end());
        cache_.put(key, out);
        return out;
    }

    std::vector<std::pair<std::string, long>> suggest(const std::string& prefix, size_t k = 8) const {
        std::string p;
        for (unsigned char c : prefix) p.push_back(static_cast<char>(std::tolower(c)));
        return trie_.suggest(p, k);
    }
};

}  // namespace sl
