// Wraps every query term found in `text` with <mark>. Pure React, no innerHTML.
export default function Highlight({ text, query }) {
  const terms = (query.toLowerCase().match(/[a-z0-9]+/g) || []).filter(Boolean);
  if (!terms.length) return <>{text}</>;
  const pattern = new RegExp(`(${terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi");
  return (
    <>
      {text.split(pattern).map((part, i) =>
        terms.includes(part.toLowerCase()) ? <mark key={i}>{part}</mark> : <span key={i}>{part}</span>
      )}
    </>
  );
}
