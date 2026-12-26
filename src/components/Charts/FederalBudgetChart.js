import React, {useEffect, useMemo, useRef, useState} from 'react';
import styles from './FederalBudgetChart.module.css';

const CHART_W = 860;
const CHART_H = 310;
const MARGIN = {top: 22, right: 18, bottom: 34, left: 60};
const PW = CHART_W - MARGIN.left - MARGIN.right;
const PH = CHART_H - MARGIN.top - MARGIN.bottom;

const FALLBACK_COLORS = [
  '#1d6576',
  '#2b7a78',
  '#b84a39',
  '#345995',
  '#d9822b',
  '#5c6bc0',
  '#4c86a8',
  '#388e3c',
  '#6d597a',
  '#8d6e63',
  '#7a8c96',
];

function hexToRgb(hex) {
  const clean = (hex || '#1d6576').replace('#', '');
  const full =
    clean.length === 3
      ? clean
          .split('')
          .map((c) => c + c)
          .join('')
      : clean;
  const n = parseInt(full, 16);
  if (Number.isNaN(n)) return [29, 101, 118];
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function transformValue(rawVal, yearIdx, nodeKind, unit, data) {
  if (unit === 'real') {
    const defl = data.deflator[yearIdx] || 1;
    return rawVal / defl;
  }
  if (unit === 'pctBudget') {
    const base =
      nodeKind === 'revenue'
        ? data.totalRevenues[yearIdx]
        : data.totalOutlays[yearIdx];
    return base ? (rawVal / base) * 100 : 0;
  }
  if (unit === 'pctGdp') {
    const g = data.gdp[yearIdx] || 1;
    return (rawVal / g) * 100;
  }
  return rawVal;
}

function formatCell(val, unit, compact = true) {
  const neg = val < 0;
  const abs = Math.abs(val);
  if (unit === 'pctBudget' || unit === 'pctGdp') {
    if (abs < 0.05) return '0.0%';
    return `${neg ? '−' : ''}${abs >= 10 ? abs.toFixed(1) : abs.toFixed(1)}%`;
  }
  // Dollar billions
  if (abs < 0.05) return '$0';
  if (abs >= 1000) {
    const t = abs / 1000;
    return `${neg ? '−' : ''}$${t >= 10 ? t.toFixed(1) : t.toFixed(2)}T`;
  }
  if (compact && abs >= 100) {
    return `${neg ? '−' : ''}$${Math.round(abs).toLocaleString()}B`;
  }
  if (abs >= 10) {
    return `${neg ? '−' : ''}$${compact ? Math.round(abs) : abs.toFixed(1)}B`;
  }
  return `${neg ? '−' : ''}$${abs.toFixed(1)}B`;
}

function formatAxis(val, unit) {
  if (unit === 'pctBudget' || unit === 'pctGdp') {
    return `${Math.round(val)}%`;
  }
  const neg = val < 0;
  const abs = Math.abs(val);
  if (abs === 0) return '$0';
  if (abs >= 1000) return `${neg ? '−' : ''}$${(abs / 1000).toFixed(1)}T`;
  return `${neg ? '−' : ''}$${Math.round(abs)}B`;
}

function niceTicks(minVal, maxVal, count = 5) {
  const span = maxVal - minVal || 1;
  const rough = span / count;
  const pow = Math.pow(10, Math.floor(Math.log10(rough)));
  const frac = rough / pow;
  let step;
  if (frac <= 1) step = 1 * pow;
  else if (frac <= 2) step = 2 * pow;
  else if (frac <= 5) step = 5 * pow;
  else step = 10 * pow;
  const start = Math.floor(minVal / step) * step;
  const end = Math.ceil(maxVal / step) * step;
  const ticks = [];
  for (let v = start; v <= end + step * 0.01; v += step) {
    ticks.push(Number(v.toFixed(6)));
  }
  return {ticks, min: start, max: end};
}

function findNodeAndPath(roots, targetId, path = []) {
  for (const n of roots) {
    const nextPath = [...path, n];
    if (n.id === targetId) return {node: n, path: nextPath};
    if (n.children) {
      const found = findNodeAndPath(n.children, targetId, nextPath);
      if (found) return found;
    }
  }
  return null;
}

function collectExpandableIds(nodes, out = new Set()) {
  for (const n of nodes) {
    if (n.children && n.children.length) {
      out.add(n.id);
      collectExpandableIds(n.children, out);
    }
  }
  return out;
}

function flattenForCsv(nodes, depth = 0, out = []) {
  for (const n of nodes) {
    out.push({node: n, depth});
    if (n.children) flattenForCsv(n.children, depth + 1, out);
  }
  return out;
}

function Sparkline({values, color, isNegativeMode}) {
  const W = 56;
  const H = 18;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const pts = values
    .map((v, i) => {
      const x = (i / Math.max(values.length - 1, 1)) * (W - 4) + 2;
      const y = H - 2 - ((v - min) / span) * (H - 4);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
  const stroke = isNegativeMode ? '#b84a39' : color || '#1d6576';
  return (
    <svg width={W} height={H} className={styles.sparkSvg} aria-hidden="true">
      <polyline
        fill="none"
        stroke={stroke}
        strokeWidth="1.6"
        strokeLinejoin="round"
        strokeLinecap="round"
        points={pts}
      />
    </svg>
  );
}

function BudgetColumnsSvg({
  data,
  focusNode,
  yearIndices,
  unit,
  hoveredYearIdx,
  onHoverYearIdx,
  onSelectChild,
}) {
  const hasChildren = Boolean(focusNode.children && focusNode.children.length);
  const isTopOutlays =
    focusNode.id === 'total-outlays' || focusNode.id === 'total-outlays-dept';

  // For readability in stacked bar chart, show up to top 9 children + group tiny tail if >10
  const seriesItems = useMemo(() => {
    if (!hasChildren) {
      return [
        {
          id: focusNode.id,
          label: focusNode.label,
          color: focusNode.color || '#1d6576',
          kind: focusNode.kind,
          values: focusNode.values.map((v, i) =>
            transformValue(v, i, focusNode.kind, unit, data),
          ),
          node: focusNode,
        },
      ];
    }
    const raw = focusNode.children.map((ch, idx) => ({
      id: ch.id,
      label: ch.label,
      color: ch.color || FALLBACK_COLORS[idx % FALLBACK_COLORS.length],
      kind: ch.kind,
      values: ch.values.map((v, i) => transformValue(v, i, ch.kind, unit, data)),
      node: ch,
    }));
    if (raw.length <= 10) return raw;
    // Keep top 9 by latest year absolute value, bundle rest
    const sorted = [...raw].sort(
      (a, b) =>
        Math.abs(b.values[b.values.length - 1]) -
        Math.abs(a.values[a.values.length - 1]),
    );
    const head = sorted.slice(0, 9);
    const tail = sorted.slice(9);
    const tailVals = data.years.map((_, yi) =>
      tail.reduce((acc, s) => acc + s.values[yi], 0),
    );
    return [
      ...head,
      {
        id: '__other_tail__',
        label: `All Other (${tail.length} agencies/items)`,
        color: '#8d99ae',
        kind: focusNode.kind,
        values: tailVals,
        node: null,
      },
    ];
  }, [focusNode, hasChildren, unit, data]);

  // Compute per-year stacked positive & negative bounds
  const {minVal, maxVal, revSeries} = useMemo(() => {
    let mn = 0;
    let mx = 0;
    const rev = isTopOutlays
      ? data.totalRevenues.map((v, i) =>
          transformValue(v, i, 'outlay', unit, data),
        )
      : null;

    for (const yi of yearIndices) {
      let pos = 0;
      let neg = 0;
      for (const s of seriesItems) {
        const v = s.values[yi];
        if (v >= 0) pos += v;
        else neg += v;
      }
      if (pos > mx) mx = pos;
      if (neg < mn) mn = neg;
      if (rev && rev[yi] > mx) mx = rev[yi];
    }
    if (mx === mn) mx = mn + 10;
    return {minVal: mn, maxVal: mx * 1.07, revSeries: rev};
  }, [seriesItems, yearIndices, isTopOutlays, data, unit]);

  const {ticks, min: yMin, max: yMax} = niceTicks(minVal, maxVal, 5);
  const yScale = (v) =>
    MARGIN.top + PH - ((v - yMin) / Math.max(yMax - yMin, 1e-6)) * PH;
  const yZero = yScale(0);

  const colSlot = PW / yearIndices.length;
  const barW = Math.max(8, Math.min(34, colSlot * 0.72));

  const hoveredData = useMemo(() => {
    if (hoveredYearIdx === null || !yearIndices.includes(hoveredYearIdx)) {
      return null;
    }
    const yr = data.years[hoveredYearIdx];
    const total = transformValue(
      focusNode.values[hoveredYearIdx],
      hoveredYearIdx,
      focusNode.kind,
      unit,
      data,
    );
    const items = seriesItems
      .map((s) => ({
        label: s.label,
        color: s.color,
        value: s.values[hoveredYearIdx],
      }))
      .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
      .slice(0, 6);
    const rev = revSeries ? revSeries[hoveredYearIdx] : null;
    return {yr, total, items, rev};
  }, [hoveredYearIdx, yearIndices, data, focusNode, unit, seriesItems, revSeries]);

  return (
    <div>
      <div className={styles.svgWrap}>
        <svg
          viewBox={`0 0 ${CHART_W} ${CHART_H}`}
          className={styles.svg}
          role="img"
          aria-label={`${focusNode.label} from FY ${data.years[yearIndices[0]]} to FY ${data.years[yearIndices[yearIndices.length - 1]]}`}
          onMouseLeave={() => onHoverYearIdx(null)}
        >
          {/* Horizontal grid & Y ticks */}
          {ticks.map((t) => {
            const y = yScale(t);
            return (
              <g key={t}>
                <line
                  x1={MARGIN.left}
                  x2={MARGIN.left + PW}
                  y1={y}
                  y2={y}
                  className={t === 0 ? styles.axisLine : styles.gridLine}
                />
                <text
                  x={MARGIN.left - 8}
                  y={y + 3.5}
                  textAnchor="end"
                  className={styles.tickText}
                >
                  {formatAxis(t, unit)}
                </text>
              </g>
            );
          })}

          {/* Year columns */}
          {yearIndices.map((yi, idx) => {
            const cx = MARGIN.left + idx * colSlot + colSlot / 2;
            const x = cx - barW / 2;
            let posAcc = 0;
            let negAcc = 0;
            const isHov = hoveredYearIdx === yi;

            return (
              <g
                key={yi}
                onMouseEnter={() => onHoverYearIdx(yi)}
                style={{cursor: 'pointer'}}
              >
                {/* Hover column backdrop */}
                <rect
                  x={MARGIN.left + idx * colSlot}
                  y={MARGIN.top}
                  width={colSlot}
                  height={PH}
                  fill={isHov ? 'rgba(29, 101, 118, 0.10)' : 'transparent'}
                />

                {seriesItems.map((s) => {
                  const v = s.values[yi];
                  if (Math.abs(v) < 1e-4) return null;
                  let yTop;
                  let yBot;
                  if (v >= 0) {
                    yBot = yScale(posAcc);
                    posAcc += v;
                    yTop = yScale(posAcc);
                  } else {
                    yTop = yScale(negAcc);
                    negAcc += v;
                    yBot = yScale(negAcc);
                  }
                  const h = Math.max(0.8, yBot - yTop);
                  return (
                    <rect
                      key={s.id}
                      x={x}
                      y={yTop}
                      width={barW}
                      height={h}
                      fill={
                        focusNode.kind === 'balance' && v < 0
                          ? '#b84a39'
                          : s.color
                      }
                      opacity={hoveredYearIdx !== null && !isHov ? 0.58 : 0.94}
                      rx={seriesItems.length === 1 ? 2 : 0}
                    />
                  );
                })}

                {/* X-axis FY tick */}
                {(yearIndices.length <= 12 || idx % 2 === 0 || idx === yearIndices.length - 1) && (
                  <text
                    x={cx}
                    y={CHART_H - 12}
                    textAnchor="middle"
                    className={styles.tickText}
                    fontWeight={isHov ? '700' : '400'}
                  >
                    &apos;{String(data.years[yi]).slice(2)}
                  </text>
                )}
              </g>
            );
          })}

          {/* Overlay Total Revenues line when viewing Total Outlays */}
          {revSeries && (
            <g pointerEvents="none">
              <polyline
                className={styles.revLine}
                points={yearIndices
                  .map((yi, idx) => {
                    const cx = MARGIN.left + idx * colSlot + colSlot / 2;
                    return `${cx.toFixed(1)},${yScale(revSeries[yi]).toFixed(1)}`;
                  })
                  .join(' ')}
              />
              {yearIndices.map((yi, idx) => {
                const cx = MARGIN.left + idx * colSlot + colSlot / 2;
                const cy = yScale(revSeries[yi]);
                return (
                  <circle
                    key={yi}
                    cx={cx}
                    cy={cy}
                    r={hoveredYearIdx === yi ? 4.2 : 2.3}
                    fill="#1d6576"
                    stroke="#fff"
                    strokeWidth="1"
                  />
                );
              })}
            </g>
          )}
        </svg>

        {hoveredData && (
          <div className={styles.tooltip}>
            <div className={styles.tooltipTitle}>
              FY {hoveredData.yr} · {focusNode.label}
            </div>
            <div className={styles.tooltipRow}>
              <span>Total</span>
              <strong>{formatCell(hoveredData.total, unit, false)}</strong>
            </div>
            {hoveredData.rev !== null && (
              <div className={styles.tooltipRow}>
                <span>Federal Revenues</span>
                <strong>{formatCell(hoveredData.rev, unit, false)}</strong>
              </div>
            )}
            {hasChildren &&
              hoveredData.items.map((it) => (
                <div key={it.label} className={styles.tooltipRow}>
                  <span style={{display: 'flex', alignItems: 'center', gap: 5, overflow: 'hidden'}}>
                    <span
                      className={styles.swatch}
                      style={{background: it.color, width: 8, height: 8}}
                    />
                    <span style={{overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap'}}>
                      {it.label}
                    </span>
                  </span>
                  <strong>{formatCell(it.value, unit, false)}</strong>
                </div>
              ))}
          </div>
        )}
      </div>

      {/* Interactive Legend (click item to drill chart into it!) */}
      <div className={styles.legend}>
        {seriesItems.map((s) => (
          <button
            key={s.id}
            type="button"
            className={styles.legendItem}
            onClick={() => s.node && onSelectChild(s.node)}
            title={s.node ? `Click to focus chart on ${s.label}` : s.label}
          >
            <span className={styles.swatch} style={{background: s.color}} />
            <span>{s.label}</span>
          </button>
        ))}
        {isTopOutlays && (
          <span className={styles.legendItem} style={{cursor: 'default'}}>
            <span className={styles.swatchLine} />
            <span>Total Revenues (dashed line)</span>
          </span>
        )}
      </div>
    </div>
  );
}

export default function FederalBudgetChart() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [viewKey, setViewKey] = useState('byFunction');
  const [unit, setUnit] = useState('nominal'); // 'nominal' | 'real' | 'pctBudget' | 'pctGdp'
  const [span, setSpan] = useState('20yr'); // '20yr' | '10yr' | '5yr'
  const [expanded, setExpanded] = useState(() => new Set(['total-outlays']));
  const [focusId, setFocusId] = useState('total-outlays');
  const [search, setSearch] = useState('');
  const [hoveredYearIdx, setHoveredYearIdx] = useState(null);
  const tableOuterRef = useRef(null);

  // Default horizontal scroll to latest years (FY26) when container overflows
  useEffect(() => {
    if (data && tableOuterRef.current) {
      tableOuterRef.current.scrollLeft = tableOuterRef.current.scrollWidth;
    }
  }, [data, span, viewKey]);

  useEffect(() => {
    let active = true;
    fetch('/data/federal-budget-20yr.json')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((json) => {
        if (active) setData(json);
      })
      .catch((err) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, []);

  const roots = useMemo(
    () => (data ? data.views[viewKey]?.roots || [] : []),
    [data, viewKey],
  );

  // Switch default focus & expansion cleanly when toggling view
  const handleViewChange = (nextKey) => {
    setViewKey(nextKey);
    const defaultRootId =
      nextKey === 'byDepartment' ? 'total-outlays-dept' : 'total-outlays';
    setFocusId(defaultRootId);
    setExpanded(new Set([defaultRootId]));
  };

  const yearIndices = useMemo(() => {
    if (!data) return [];
    const n = data.years.length;
    if (span === '10yr') return Array.from({length: 10}, (_, i) => n - 10 + i);
    if (span === '5yr') return [0, 5, 10, 15, n - 1]; // 2007, 2012, 2017, 2022, 2026
    return Array.from({length: n}, (_, i) => i);
  }, [data, span]);

  const focusInfo = useMemo(() => {
    if (!roots.length) return null;
    return findNodeAndPath(roots, focusId) || {node: roots[0], path: [roots[0]]};
  }, [roots, focusId]);

  const toggleExpand = (id) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleLabelClick = (node) => {
    setFocusId(node.id);
    if (node.children && node.children.length && !expanded.has(node.id)) {
      setExpanded((prev) => new Set([...prev, node.id]));
    }
  };

  const handleExpandAll = () => {
    setExpanded(collectExpandableIds(roots));
  };

  const handleCollapseAll = () => {
    setExpanded(new Set());
  };

  // Build visible flat row list (supports search auto-expansion!)
  const visibleRows = useMemo(() => {
    const q = search.trim().toLowerCase();
    const out = [];

    function matchesTree(node) {
      if (node.label.toLowerCase().includes(q)) return true;
      if (node.note && node.note.toLowerCase().includes(q)) return true;
      return Boolean(node.children && node.children.some(matchesTree));
    }

    function walk(nodes, depth) {
      for (const n of nodes) {
        if (q && !matchesTree(n)) continue;
        const hasKids = Boolean(n.children && n.children.length);
        const isOpen = q ? hasKids : expanded.has(n.id);
        out.push({node: n, depth, hasKids, isOpen});
        if (hasKids && isOpen) {
          walk(n.children, depth + 1);
        }
      }
    }
    walk(roots, 0);
    return out;
  }, [roots, expanded, search]);

  const handleDownloadCsv = () => {
    if (!data) return;
    const flat = flattenForCsv(roots);
    const header = [
      'level',
      'category',
      'kind',
      ...data.years.map((y) => `FY${y}`),
    ];
    const lines = [header.join(',')];
    for (const {node, depth} of flat) {
      const vals = data.years.map((_, yi) =>
        transformValue(node.values[yi], yi, node.kind, unit, data).toFixed(2),
      );
      lines.push(
        [
          depth,
          `"${'  '.repeat(depth)}${node.label.replace(/"/g, '""')}"`,
          node.kind,
          ...vals,
        ].join(','),
      );
    }
    const blob = new Blob([lines.join('\n')], {type: 'text/csv;charset=utf-8;'});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `us-federal-budget-fy2007-fy2026-${viewKey}-${unit}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (error) {
    return (
      <div className={styles.state}>
        Could not load 20-year federal budget dataset ({error}).
      </div>
    );
  }
  if (!data || !focusInfo) {
    return (
      <div className={styles.state}>
        Loading 20-year U.S. Federal Budget ledger (FY 2007–FY 2026)…
      </div>
    );
  }

  const fNode = focusInfo.node;
  const fStart = transformValue(fNode.values[0], 0, fNode.kind, unit, data);
  const fEnd = transformValue(
    fNode.values[data.years.length - 1],
    data.years.length - 1,
    fNode.kind,
    unit,
    data,
  );
  const pctChange =
    Math.abs(fStart) >= 0.5 ? ((fEnd - fStart) / Math.abs(fStart)) * 100 : null;

  return (
    <figure className={styles.card}>
      <div className={styles.header}>
        <p className={styles.kicker}>{data.kicker}</p>
        <h2 className={styles.title}>{data.title}</h2>
        <p className={styles.subtitle}>{data.subtitle}</p>
      </div>

      {/* Controls Bar */}
      <div className={styles.controls}>
        <div className={styles.controlGroup}>
          <span className={styles.controlLabel}>Group</span>
          <button
            type="button"
            className={`${styles.pill} ${viewKey === 'byFunction' ? styles.pillActive : ''}`}
            onClick={() => handleViewChange('byFunction')}
          >
            By Function
          </button>
          <button
            type="button"
            className={`${styles.pill} ${viewKey === 'byDepartment' ? styles.pillActive : ''}`}
            onClick={() => handleViewChange('byDepartment')}
          >
            By Department
          </button>
        </div>

        <div className={styles.controlGroup}>
          <span className={styles.controlLabel}>Units</span>
          {[
            ['nominal', '$ Billions'],
            ['real', '2026 $'],
            ['pctBudget', '% Budget'],
            ['pctGdp', '% GDP'],
          ].map(([k, lbl]) => (
            <button
              key={k}
              type="button"
              className={`${styles.pill} ${unit === k ? styles.pillActive : ''}`}
              onClick={() => setUnit(k)}
            >
              {lbl}
            </button>
          ))}
        </div>

        <div className={styles.controlGroup}>
          <span className={styles.controlLabel}>Span</span>
          {[
            ['20yr', '20 Yrs'],
            ['10yr', '10 Yrs'],
            ['5yr', '5-Yr Steps'],
          ].map(([k, lbl]) => (
            <button
              key={k}
              type="button"
              className={`${styles.pill} ${span === k ? styles.pillActive : ''}`}
              onClick={() => setSpan(k)}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      {/* Focused Breadcrumb & 20-Yr KPI Strip */}
      <div className={styles.focusBar}>
        <div className={styles.breadcrumbs}>
          {focusInfo.path.map((pNode, idx) => {
            const isLast = idx === focusInfo.path.length - 1;
            return (
              <React.Fragment key={pNode.id}>
                {idx > 0 && <span className={styles.crumbSep}>›</span>}
                {isLast ? (
                  <span className={styles.crumbCurrent}>{pNode.label}</span>
                ) : (
                  <button
                    type="button"
                    className={styles.crumbBtn}
                    onClick={() => setFocusId(pNode.id)}
                  >
                    {pNode.label}
                  </button>
                )}
              </React.Fragment>
            );
          })}
        </div>

        <div className={styles.kpiStrip}>
          <span className={styles.kpiItem}>
            FY07: <strong>{formatCell(fStart, unit, false)}</strong>
          </span>
          <span className={styles.kpiItem}>
            FY26: <strong>{formatCell(fEnd, unit, false)}</strong>
          </span>
          {pctChange !== null && (
            <span className={styles.kpiItem}>
              20-Yr Change:{' '}
              <strong>
                {pctChange >= 0 ? '+' : ''}
                {Math.round(pctChange)}%
              </strong>
            </span>
          )}
        </div>
      </div>

      {/* Synchronized Interactive 20-Year Column Chart */}
      <BudgetColumnsSvg
        data={data}
        focusNode={fNode}
        yearIndices={yearIndices}
        unit={unit}
        hoveredYearIdx={hoveredYearIdx}
        onHoverYearIdx={setHoveredYearIdx}
        onSelectChild={(childNode) => handleLabelClick(childNode)}
      />

      {/* Matrix Toolbar */}
      <div className={styles.matrixBar}>
        <span className={styles.matrixHint}>
          <strong>Expandable 20-Year Matrix:</strong> click <strong>▸</strong> to reveal
          hidden sub-programs &amp; agencies, or click any row name to chart it above.
        </span>
        <div className={styles.controlGroup}>
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter programs…"
            className={styles.searchInput}
            aria-label="Filter federal budget lines"
          />
          <button type="button" className={styles.pill} onClick={handleExpandAll}>
            Expand All
          </button>
          <button type="button" className={styles.pill} onClick={handleCollapseAll}>
            Collapse All
          </button>
        </div>
      </div>

      {/* Interactive 20-Year Columns & Cells Tree-Grid */}
      <div className={styles.tableOuter} ref={tableOuterRef}>
        <table className={styles.table}>
          <thead>
            <tr>
              <th className={styles.stickyCol}>Budget Category / Agency</th>
              <th className={styles.sparkCell}>20-Yr</th>
              {yearIndices.map((yi) => (
                <th
                  key={yi}
                  className={hoveredYearIdx === yi ? styles.colHover : ''}
                  onMouseEnter={() => setHoveredYearIdx(yi)}
                  onMouseLeave={() => setHoveredYearIdx(null)}
                >
                  &apos;{String(data.years[yi]).slice(2)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visibleRows.map(({node, depth, hasKids, isOpen}) => {
              const rowVals = yearIndices.map((yi) =>
                transformValue(node.values[yi], yi, node.kind, unit, data),
              );
              const maxAbs = Math.max(...rowVals.map((v) => Math.abs(v)), 0.01);
              const [r, g, b] = hexToRgb(
                node.kind === 'balance' ? '#b84a39' : node.color || '#1d6576',
              );
              const isRoot = depth === 0;
              const isBalance = node.kind === 'balance';
              const isFocused = node.id === fNode.id;

              const rowClasses = [
                isRoot && !isBalance ? styles.rowRoot : '',
                isBalance ? styles.rowBalance : '',
                isFocused ? styles.rowFocused : '',
              ]
                .filter(Boolean)
                .join(' ');

              return (
                <tr key={node.id} className={rowClasses}>
                  <td className={styles.stickyCol}>
                    <div
                      className={styles.cellInner}
                      style={{paddingLeft: `${depth * 14 + 4}px`}}
                    >
                      {hasKids ? (
                        <button
                          type="button"
                          className={styles.expandBtn}
                          onClick={() => toggleExpand(node.id)}
                          aria-expanded={isOpen}
                          aria-label={`${isOpen ? 'Collapse' : 'Expand'} ${node.label}`}
                          title={isOpen ? 'Collapse sub-rows' : 'Expand hidden sub-rows'}
                        >
                          {isOpen ? '▾' : '▸'}
                        </button>
                      ) : (
                        <span className={styles.leafSpacer}>·</span>
                      )}

                      <span
                        className={styles.swatch}
                        style={{
                          background: isBalance
                            ? '#b84a39'
                            : node.color || '#1d6576',
                          width: isRoot ? 10 : 8,
                          height: isRoot ? 10 : 8,
                        }}
                      />

                      <button
                        type="button"
                        className={styles.labelBtn}
                        onClick={() => handleLabelClick(node)}
                        title={
                          node.note
                            ? `${node.label} — ${node.note} (click to focus chart)`
                            : `${node.label} (click to focus chart)`
                        }
                      >
                        {node.label}
                      </button>

                      {hasKids && !isOpen && (
                        <span
                          className={styles.childCount}
                          title={`${node.children.length} hidden sub-items`}
                        >
                          +{node.children.length}
                        </span>
                      )}
                    </div>
                  </td>

                  <td className={styles.sparkCell}>
                    <Sparkline
                      values={rowVals}
                      color={node.color}
                      isNegativeMode={isBalance}
                    />
                  </td>

                  {yearIndices.map((yi, idx) => {
                    const v = rowVals[idx];
                    const intensity = Math.min(1, Math.abs(v) / maxAbs);
                    const cellAlpha = isRoot
                      ? 0.04 + intensity * 0.14
                      : 0.02 + intensity * 0.22;
                    const barPct = Math.round(intensity * 100);
                    const isColHov = hoveredYearIdx === yi;
                    const rawNom = node.values[yi];
                    const pctGdp = data.gdp[yi]
                      ? ((rawNom / data.gdp[yi]) * 100).toFixed(2)
                      : '—';
                    const cellTitle = `FY ${data.years[yi]} · ${node.label}: ${formatCell(rawNom, 'nominal', false)} nominal (${pctGdp}% of GDP)`;

                    return (
                      <td
                        key={yi}
                        className={[
                          isColHov ? styles.colHover : '',
                          v < -0.05 ? styles.valNeg : '',
                          isBalance && v > 0.05 ? styles.valPos : '',
                        ]
                          .filter(Boolean)
                          .join(' ')}
                        style={{
                          backgroundColor:
                            v < -0.05 && !isBalance
                              ? `rgba(184, 74, 57, ${(0.04 + intensity * 0.18).toFixed(3)})`
                              : `rgba(${r}, ${g}, ${b}, ${cellAlpha.toFixed(3)})`,
                        }}
                        title={cellTitle}
                        onMouseEnter={() => setHoveredYearIdx(yi)}
                        onMouseLeave={() => setHoveredYearIdx(null)}
                        onClick={() => handleLabelClick(node)}
                      >
                        {formatCell(v, unit, true)}
                        <span
                          className={styles.cellBar}
                          style={{
                            width: `${Math.max(4, barPct)}%`,
                            background:
                              v < -0.05
                                ? 'rgba(184, 74, 57, 0.55)'
                                : `rgba(${r}, ${g}, ${b}, 0.45)`,
                          }}
                        />
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <figcaption className={styles.footer}>
        <span>
          Source:{' '}
          <a href={data.sourceUrl} target="_blank" rel="noreferrer">
            {data.source}
          </a>{' '}
          · Updated {data.updated}
        </span>
        <button type="button" className={styles.csvBtn} onClick={handleDownloadCsv}>
          Download 20-Yr CSV
        </button>
      </figcaption>
    </figure>
  );
}
