#include <cassert>
#include <chrono>
#include <iostream>
#include "searchlite.hpp"

using namespace sl;

int main() {
    assert((tokenize("Hello, World! C++17") == std::vector<std::string>{"hello", "world", "c", "17"}));

    Trie t;
    t.add("tree", 5); t.add("trie", 9); t.add("tray", 1); t.add("heap", 3);
    auto s = t.suggest("tr", 2);
    assert(s.size() == 2 && s[0].first == "trie" && s[1].first == "tree");
    assert(t.suggest("zzz", 5).empty());
    t.add("trie", -9);
    assert(t.suggest("tr", 5).size() == 2);

    LRUCache<int, int> c(2);
    c.put(1, 1); c.put(2, 2); c.get(1); c.put(3, 3);  // evicts key 2
    assert(c.get(2) == std::nullopt && c.get(1).value() == 1 && c.get(3).value() == 3);

    SearchEngine e;
    e.add_document(1, "Binary Search", "Binary search halves the search space each step");
    e.add_document(2, "Hash Tables", "Hash tables give average O(1) lookup");
    e.add_document(3, "Graph Search", "BFS and DFS explore a graph");
    auto r = e.search("binary search", 3);
    assert(!r.empty() && r[0].first == 1);
    assert(e.search("nonexistentterm").empty());
    assert(e.search("search", 10).size() == 2);

    assert(e.cache_size() > 0);
    e.remove_document(1);
    assert(e.cache_size() == 0);
    assert(e.search("binary").empty());
    assert(e.doc_count() == 2);

    e.add_document(2, "Hash Maps", "Hash maps");
    assert(e.doc_count() == 2 && e.search("tables").empty());

    SearchEngine big(1024);
    const char* words[] = {"graph","tree","heap","sort","hash","queue","stack","array","list","cache","index","trie"};
    for (int i = 0; i < 20000; ++i) {
        std::string body;
        for (int j = 0; j < 40; ++j) body += std::string(words[(i * 7 + j * 13) % 12]) + std::to_string((i + j) % 500) + " ";
        big.add_document(i, "doc " + std::to_string(i), body);
    }
    auto t0 = std::chrono::steady_clock::now();
    for (int q = 0; q < 200; ++q) big.search("graph" + std::to_string(q % 500) + " tree" + std::to_string(q % 300), 10);
    double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "20k docs, 200 uncached queries: " << ms / 200 << " ms/query\n";
    std::cout << "ALL C++ TESTS PASSED\n";
}
