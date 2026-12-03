const BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

async function get(path, params = {}) {
  const url = new URL(BASE + path);
  Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Request failed (${res.status})`);
  return res.json();
}

export const api = {
  search: (q, page = 1) => get("/search", { q, page, page_size: 5 }),
  suggest: (prefix) => get("/suggest", { prefix, k: 6 }),
  history: () => get("/history", { limit: 15 }),
  popular: () => get("/popular", { top: 5 }),
  health: () => get("/health"),
};
