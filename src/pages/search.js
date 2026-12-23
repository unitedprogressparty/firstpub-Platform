import React, {useEffect, useMemo, useState} from 'react';
import Layout from '@theme/Layout';
import Link from '@docusaurus/Link';
import {useLocation, useHistory} from '@docusaurus/router';

const FILTERS = [
  'All',
  'Vision',
  'Policy Agenda',
  'By Department',
  'Oligarchy',
  'End Fascism',
  'Keep Track',
  'By Topic',
  'By Victim',
  'Executive Orders',
  'Officials',
  'Research Library',
  'Party Business',
];

const KEEP_TRACK_SECTIONS = new Set([
  'Keep Track',
  'By Topic',
  'By Victim',
  'By Agency',
  'Timeline',
]);

const MAX_RESULTS = 60;

export default function SearchPage() {
  const location = useLocation();
  const history = useHistory();
  const initialQuery = useMemo(() => {
    const params = new URLSearchParams(location.search);
    return params.get('q') || '';
  }, [location.search]);

  const [query, setQuery] = useState(initialQuery);
  const [section, setSection] = useState('All');
  const [index, setIndex] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    setQuery(initialQuery);
  }, [initialQuery]);

  useEffect(() => {
    let active = true;
    fetch('/search-index.json')
      .then((res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return res.json();
      })
      .then((data) => {
        if (active) {
          setIndex(Array.isArray(data) ? data : []);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          setError(`Could not load search index (${err.message}).`);
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const handleQueryChange = (e) => {
    const next = e.target.value;
    setQuery(next);
    const params = new URLSearchParams(location.search);
    if (next.trim()) {
      params.set('q', next);
    } else {
      params.delete('q');
    }
    const qs = params.toString();
    history.replace({pathname: location.pathname, search: qs ? `?${qs}` : ''});
  };

  const results = useMemo(() => {
    const trimmed = query.trim().toLowerCase();
    const tokens = trimmed ? trimmed.split(/\s+/).filter(Boolean) : [];
    const scored = [];

    for (const item of index) {
      if (section !== 'All') {
        if (section === 'Keep Track') {
          if (!KEEP_TRACK_SECTIONS.has(item.s)) continue;
        } else if (item.s !== section) {
          continue;
        }
      }

      if (tokens.length === 0) {
        if (section === 'All') continue;
        scored.push({item, score: 1});
        continue;
      }

      const title = (item.t || '').toLowerCase();
      const excerpt = (item.x || '').toLowerCase();
      const sec = (item.s || '').toLowerCase();
      let score = 0;
      let allMatch = true;

      for (const tok of tokens) {
        const inTitle = title.includes(tok);
        const inExcerpt = excerpt.includes(tok);
        const inSec = sec.includes(tok);
        if (!inTitle && !inExcerpt && !inSec) {
          allMatch = false;
          break;
        }
        if (title === tok) score += 20;
        else if (title.startsWith(tok)) score += 12;
        else if (inTitle) score += 8;
        if (inSec) score += 2;
        if (inExcerpt) score += 3;
      }

      if (!allMatch) continue;
      if (title.includes(trimmed)) score += 10;
      scored.push({item, score});
    }

    scored.sort((a, b) => b.score - a.score || (a.item.t || '').localeCompare(b.item.t || ''));
    return {
      total: scored.length,
      items: scored.slice(0, MAX_RESULTS).map((s) => s.item),
    };
  }, [index, query, section]);

  return (
    <Layout
      title="Search the Platform"
      description="Search across all United Progress Party platform documents, policy agendas, executive orders, officials, and harm trackers.">
      <main style={{maxWidth: 960, margin: '0 auto', padding: '2rem 1.25rem 4rem'}}>
        <header style={{marginBottom: '1.5rem'}}>
          <h1 style={{marginBottom: '0.4rem'}}>Search the Platform</h1>
          <p style={{margin: 0, opacity: 0.8}}>
            Instant search across {index.length ? index.length.toLocaleString() : '2,000+'} platform pages,
            policy plans, victim records, executive orders, and officials. Looking for event-level filtering across
            12,269 documented Trump administration actions?{' '}
            <a href="/explorer/">Open the Live Damage Explorer</a>.
          </p>
        </header>

        <div style={{marginBottom: '1rem'}}>
          <input
            type="search"
            value={query}
            onChange={handleQueryChange}
            placeholder="Search policies, names, executive orders, agencies, or topics..."
            aria-label="Search platform documents"
            autoFocus
            style={{
              width: '100%',
              padding: '0.9rem 1.1rem',
              fontSize: '1.05rem',
              fontWeight: 500,
              borderRadius: '8px',
              border: '2px solid var(--ifm-color-emphasis-300)',
              background: 'var(--ifm-background-surface-color)',
              color: 'var(--ifm-font-color-base)',
              boxSizing: 'border-box',
            }}
          />
        </div>

        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: '0.45rem',
            marginBottom: '1.5rem',
          }}>
          {FILTERS.map((label) => {
            const active = section === label;
            return (
              <button
                key={label}
                type="button"
                onClick={() => setSection(label)}
                style={{
                  padding: '0.35rem 0.75rem',
                  fontSize: '0.85rem',
                  fontWeight: active ? 700 : 500,
                  borderRadius: '999px',
                  border: active
                    ? '1px solid var(--ifm-color-primary)'
                    : '1px solid var(--ifm-color-emphasis-300)',
                  background: active ? 'var(--ifm-color-primary)' : 'transparent',
                  color: active ? '#fff' : 'var(--ifm-font-color-base)',
                  cursor: 'pointer',
                }}>
                {label}
              </button>
            );
          })}
        </div>

        {loading && <p>Loading search index…</p>}
        {error && <p style={{color: 'var(--ifm-color-danger)'}}>{error}</p>}

        {!loading && !error && !query.trim() && section === 'All' && (
          <div style={{opacity: 0.78}}>
            <p>
              Try searching for <strong>Medicare</strong>, <strong>ICE</strong>, <strong>Mar-a-Lago</strong>,{' '}
              <strong>EO 14439</strong>, <strong>consent decree</strong>, or <strong>universal basic income</strong>.
            </p>
          </div>
        )}

        {!loading && !error && (query.trim() || section !== 'All') && (
          <>
            <p style={{fontSize: '0.9rem', opacity: 0.75, marginBottom: '1rem'}}>
              {results.total === 0
                ? 'No matching pages found.'
                : results.total > MAX_RESULTS
                ? `Showing top ${MAX_RESULTS} of ${results.total.toLocaleString()} matching pages.`
                : `${results.total.toLocaleString()} matching ${results.total === 1 ? 'page' : 'pages'}.`}
            </p>

            <div style={{display: 'flex', flexDirection: 'column', gap: '0.9rem'}}>
              {results.items.map((item) => (
                <article
                  key={item.u}
                  style={{
                    padding: '0.95rem 1.1rem',
                    borderRadius: '8px',
                    border: '1px solid var(--ifm-color-emphasis-200)',
                    background: 'var(--ifm-card-background-color)',
                  }}>
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.55rem',
                      flexWrap: 'wrap',
                      marginBottom: item.x ? '0.35rem' : 0,
                    }}>
                    <span
                      style={{
                        fontSize: '0.72rem',
                        fontWeight: 700,
                        textTransform: 'uppercase',
                        letterSpacing: '0.04em',
                        padding: '0.15rem 0.5rem',
                        borderRadius: '4px',
                        background: 'var(--ifm-color-emphasis-200)',
                        color: 'var(--ifm-font-color-base)',
                      }}>
                      {item.s}
                    </span>
                    <Link
                      to={item.u}
                      style={{
                        fontSize: '1.05rem',
                        fontWeight: 600,
                        textDecoration: 'none',
                      }}>
                      {item.t}
                    </Link>
                  </div>
                  {item.x && (
                    <p
                      style={{
                        margin: 0,
                        fontSize: '0.9rem',
                        lineHeight: 1.45,
                        opacity: 0.85,
                      }}>
                      {item.x}
                    </p>
                  )}
                </article>
              ))}
            </div>
          </>
        )}
      </main>
    </Layout>
  );
}
