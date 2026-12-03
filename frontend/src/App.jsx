import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { useDebounce } from "./useDebounce";
import Highlight from "./Highlight.jsx";

export default function App() {
  const [tab, setTab] = useState("search");
  const [input, setInput] = useState("");
  const [submitted, setSubmitted] = useState("");
  const [page, setPage] = useState(1);
  const [suggestions, setSuggestions] = useState([]);
  const [showSuggest, setShowSuggest] = useState(false);
  const [data, setData] = useState(null);
  const [status, setStatus] = useState("idle"); // idle | loading | error
  const [error, setError] = useState("");
  const [engine, setEngine] = useState("");
  const debounced = useDebounce(input, 250);
  const boxRef = useRef(null);

  // typeahead: suggest from the last word being typed
  useEffect(() => {
    const word = debounced.trim().split(/\s+/).pop();
    if (!word) { setSuggestions([]); return; }
    let cancelled = false;
    api.suggest(word).then((s) => !cancelled && setSuggestions(s)).catch(() => !cancelled && setSuggestions([]));
    return () => { cancelled = true; };
  }, [debounced]);

  useEffect(() => { api.health().then((h) => setEngine(h.engine)).catch(() => {}); }, []);

  // run the search whenever the submitted query or page changes
  useEffect(() => {
    if (!submitted) return;
    let cancelled = false;
    setStatus("loading");
    api.search(submitted, page)
      .then((d) => { if (!cancelled) { setData(d); setStatus("idle"); } })
      .catch((e) => { if (!cancelled) { setError(e.message); setStatus("error"); } });
    return () => { cancelled = true; };
  }, [submitted, page]);

  useEffect(() => {
    const close = (e) => boxRef.current && !boxRef.current.contains(e.target) && setShowSuggest(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const runSearch = (q) => {
    const value = q.trim();
    if (!value) return;
    setInput(value); setPage(1); setSubmitted(value); setShowSuggest(false); setTab("search");
  };

  const pickSuggestion = (term) => {
    const words = input.trim().split(/\s+/);
    words[words.length - 1] = term;
    setInput(words.join(" ") + " ");
    setShowSuggest(false);
  };

  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <main className="container">
      <header>
        <h1>Search<span>Lite</span></h1>
        <p className="tagline">Autocomplete and ranked search powered by a C++ engine (trie, inverted index, TF-IDF).</p>
      </header>

      <div className="searchbox" ref={boxRef}>
        <form onSubmit={(e) => { e.preventDefault(); runSearch(input); }} role="search">
          <input
            value={input}
            onChange={(e) => { setInput(e.target.value); setShowSuggest(true); }}
            onFocus={() => setShowSuggest(true)}
            placeholder="Try: binary search, trie, cache, graph..."
            aria-label="Search documents"
            autoComplete="off"
          />
          <button type="submit">Search</button>
        </form>
        {showSuggest && suggestions.length > 0 && (
          <ul className="suggestions" role="listbox">
            {suggestions.map((s) => (
              <li key={s.term} role="option" onMouseDown={() => pickSuggestion(s.term)}>
                {s.term} <small>{s.count} docs</small>
              </li>
            ))}
          </ul>
        )}
      </div>

      <nav className="tabs">
        {["search", "history", "popular"].map((t) => (
          <button key={t} className={tab === t ? "active" : ""} onClick={() => setTab(t)}>{t}</button>
        ))}
      </nav>

      {tab === "search" && (
        <section>
          {status === "loading" && <p className="muted">Searching…</p>}
          {status === "error" && <p className="error">Could not reach the API: {error}</p>}
          {status === "idle" && !data && <p className="muted">Type a query to begin.</p>}
          {status === "idle" && data && (
            <>
              <p className="meta">
                {data.total} result{data.total === 1 ? "" : "s"} in {data.took_ms} ms
                {engine && <> · engine: <b>{engine === "cpp" ? "C++" : "Python fallback"}</b></>}
              </p>
              {data.results.length === 0 && <p className="muted">No documents matched “{data.query}”.</p>}
              {data.results.map((r) => (
                <article key={r.id} className="result">
                  <h3><Highlight text={r.title} query={data.query} /></h3>
                  <p><Highlight text={r.snippet} query={data.query} /></p>
                  <small>score {r.score}</small>
                </article>
              ))}
              {data.total > data.page_size && (
                <div className="pager">
                  <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
                  <span>Page {page} of {pages}</span>
                  <button disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
                </div>
              )}
            </>
          )}
        </section>
      )}

      {tab === "history" && <HistoryTab onPick={runSearch} />}
      {tab === "popular" && <PopularTab onPick={runSearch} />}

      <footer>React · FastAPI · PostgreSQL · C++ (pybind11)</footer>
    </main>
  );
}

function useFetch(fn) {
  const [state, setState] = useState({ loading: true, data: null, error: "" });
  useEffect(() => {
    let cancelled = false;
    fn().then((data) => !cancelled && setState({ loading: false, data, error: "" }))
        .catch((e) => !cancelled && setState({ loading: false, data: null, error: e.message }));
    return () => { cancelled = true; };
  }, []);
  return state;
}

function HistoryTab({ onPick }) {
  const { loading, data, error } = useFetch(api.history);
  if (loading) return <p className="muted">Loading…</p>;
  if (error) return <p className="error">{error}</p>;
  if (!data.length) return <p className="muted">No searches yet.</p>;
  return (
    <ul className="list">
      {data.map((h) => (
        <li key={h.id}>
          <button className="link" onClick={() => onPick(h.query)}>{h.query}</button>
          <small>{h.result_count} results · {new Date(h.created_at).toLocaleString()}</small>
        </li>
      ))}
    </ul>
  );
}

function PopularTab({ onPick }) {
  const { loading, data, error } = useFetch(api.popular);
  if (loading) return <p className="muted">Loading…</p>;
  if (error) return <p className="error">{error}</p>;
  if (!data.length) return <p className="muted">No data yet. Run a few searches first.</p>;
  return (
    <ul className="list">
      {data.map((p) => (
        <li key={`${p.day}-${p.query}`}>
          <span>#{p.rank} <button className="link" onClick={() => onPick(p.query)}>{p.query}</button></span>
          <small>{p.count}× on {p.day}</small>
        </li>
      ))}
    </ul>
  );
}
