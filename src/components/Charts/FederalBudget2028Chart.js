import React, {useEffect, useMemo, useState} from 'react';
import Link from '@docusaurus/Link';
import styles from './FederalBudget2028Chart.module.css';

function fmtVal(val, unit, gdpVal, showSign = false) {
  const num = unit === 'pctGdp' ? (val / gdpVal) * 100 : val;
  const neg = num < -0.04;
  const pos = num > 0.04;
  const abs = Math.abs(num);
  const sign = neg ? '−' : showSign && pos ? '+' : '';
  if (unit === 'pctGdp') {
    return `${sign}${abs.toFixed(1)}%`;
  }
  if (abs < 0.05) return '$0';
  if (abs >= 1000) {
    return `${sign}$${(Math.round(abs / 10) / 100).toFixed(2)}T`;
  }
  return `${sign}$${Math.round(abs).toLocaleString()}B`;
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

function trunc(s, n = 22) {
  return s.length > n ? `${s.slice(0, n - 1).trimEnd()}…` : s;
}

function WaterfallSvg({data, unit}) {
  const [hov, setHov] = useState(null);
  const W = 860;
  const H = 310;
  const M = {top: 26, right: 20, bottom: 72, left: 62};
  const PW = W - M.left - M.right;
  const PH = H - M.top - M.bottom;
  const gdp28 = data.gdp.fy28;

  const steps = useMemo(() => {
    const out = [];
    let running = 0;
    for (const s of data.waterfall) {
      const v = unit === 'pctGdp' ? (s.value / gdp28) * 100 : s.value;
      if (s.type === 'total') {
        out.push({...s, v, start: 0, end: v});
        running = v;
      } else {
        const start = running;
        const end = running + v;
        out.push({...s, v, start, end});
        running = end;
      }
    }
    return out;
  }, [data, unit, gdp28]);

  const minRaw = Math.min(0, ...steps.flatMap((s) => [s.start, s.end]));
  const maxRaw = Math.max(0, ...steps.flatMap((s) => [s.start, s.end]));
  const pad = (maxRaw - minRaw) * 0.12 || 1;
  const {ticks, min: yMin, max: yMax} = niceTicks(minRaw - pad, maxRaw + pad, 5);

  const yScale = (v) =>
    M.top + PH - ((v - yMin) / Math.max(yMax - yMin, 1e-6)) * PH;
  const slot = PW / steps.length;
  const barW = Math.min(54, slot * 0.66);

  return (
    <div className={styles.svgWrap}>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className={styles.svg}
        role="img"
        aria-label="FY 2028 Deficit Bridge Waterfall from Status-Quo Baseline to UPP Proposed Budget"
        onMouseLeave={() => setHov(null)}
      >
        {ticks.map((t) => {
          const y = yScale(t);
          return (
            <g key={t}>
              <line
                x1={M.left}
                x2={M.left + PW}
                y1={y}
                y2={y}
                className={t === 0 ? styles.axisLine : styles.gridLine}
              />
              <text
                x={M.left - 8}
                y={y + 3.5}
                textAnchor="end"
                className={styles.tickText}
              >
                {unit === 'pctGdp'
                  ? `${t.toFixed(1)}%`
                  : t === 0
                    ? '$0'
                    : `${t < 0 ? '−' : ''}$${Math.abs(t) >= 1000 ? `${(Math.abs(t) / 1000).toFixed(1)}T` : `${Math.round(Math.abs(t))}B`}`}
              </text>
            </g>
          );
        })}

        {steps.map((s, idx) => {
          const cx = M.left + idx * slot + slot / 2;
          const x = cx - barW / 2;
          const y1 = yScale(s.start);
          const y2 = yScale(s.end);
          const yTop = Math.min(y1, y2);
          const h = Math.max(2, Math.abs(y2 - y1));
          const fill =
            s.type === 'total'
              ? idx === 0
                ? '#7a8c96'
                : '#1d6576'
              : s.v >= 0
                ? '#2a8560'
                : '#b84a39';
          const isHov = hov && hov.id === s.id;

          // Connector line to next bar
          const nextStep = steps[idx + 1];
          const connY = yScale(s.end);

          // Use crisp pre-fitted shortLines so adjacent 2-line labels never collide
          const [line1, line2] = Array.isArray(s.shortLines)
            ? s.shortLines
            : [trunc(s.label, 12), ''];

          return (
            <g
              key={s.id}
              onMouseEnter={() => setHov(s)}
              style={{cursor: 'pointer'}}
            >
              {nextStep && (
                <line
                  x1={x + barW}
                  x2={M.left + (idx + 1) * slot + slot / 2 - barW / 2}
                  y1={connY}
                  y2={connY}
                  stroke="rgba(16, 43, 58, 0.28)"
                  strokeDasharray="3 2"
                />
              )}
              <rect
                x={x}
                y={yTop}
                width={barW}
                height={h}
                rx={2}
                fill={fill}
                opacity={hov && !isHov ? 0.55 : 0.94}
              />
              <text
                x={cx}
                y={s.v >= 0 ? yTop - 6 : yTop + h + 12}
                textAnchor="middle"
                className={styles.barValText}
              >
                {fmtVal(s.value, unit, gdp28, s.type !== 'total')}
              </text>
              <text
                x={cx}
                y={H - 42}
                textAnchor="middle"
                className={styles.tickText}
                fontWeight={s.type === 'total' ? '700' : '400'}
              >
                {line1}
              </text>
              {line2 && (
                <text
                  x={cx}
                  y={H - 28}
                  textAnchor="middle"
                  className={styles.tickText}
                  fontWeight={s.type === 'total' ? '700' : '400'}
                >
                  {line2}
                </text>
              )}
            </g>
          );
        })}
      </svg>

      {hov && (
        <div className={styles.tooltip}>
          <div className={styles.tooltipTitle}>{hov.label}</div>
          <div className={styles.tooltipRow}>
            <span>FY 2028 Impact:</span>
            <strong>{fmtVal(hov.value, unit, gdp28, hov.type !== 'total')}</strong>
          </div>
          <div className={styles.tooltipRow}>
            <span>Running Balance:</span>
            <strong>
              {unit === 'pctGdp'
                ? `${hov.end.toFixed(1)}% GDP`
                : fmtVal(hov.end, 'nominal', gdp28, false)}
            </strong>
          </div>
        </div>
      )}

      <div className={styles.legend}>
        <span className={styles.legendItem}>
          <span className={styles.swatch} style={{background: '#7a8c96'}} />
          <span>FY 2028 Baseline Deficit</span>
        </span>
        <span className={styles.legendItem}>
          <span className={styles.swatch} style={{background: '#2a8560'}} />
          <span>Progressive Revenue &amp; Waste Cuts (Reduces Deficit)</span>
        </span>
        <span className={styles.legendItem}>
          <span className={styles.swatch} style={{background: '#b84a39'}} />
          <span>New Public Investments (UBI, Healthcare, Housing, Ed, Grid)</span>
        </span>
        <span className={styles.legendItem}>
          <span className={styles.swatch} style={{background: '#1d6576'}} />
          <span>
            FY 2028 UPP Proposed Deficit (
            {fmtVal(data.totals.balance.delta, unit, gdp28, true)} Smaller)
          </span>
        </span>
      </div>
    </div>
  );
}

function GroupedComparisonSvg({rows, unit, gdp, title}) {
  const [hov, setHov] = useState(null);
  const W = 860;
  const rowH = 38;
  const M = {top: 18, right: 76, bottom: 26, left: 235};
  const H = M.top + M.bottom + rows.length * rowH;
  const PW = W - M.left - M.right;

  const vals = rows.flatMap((r) => [
    unit === 'pctGdp' ? (r.fy26 / gdp.fy26) * 100 : r.fy26,
    unit === 'pctGdp' ? (r.fy28Baseline / gdp.fy28) * 100 : r.fy28Baseline,
    unit === 'pctGdp' ? (r.fy28Proposed / gdp.fy28) * 100 : r.fy28Proposed,
  ]);
  const maxVal = Math.max(...vals, 1) * 1.08;
  const {ticks, max: xMax} = niceTicks(0, maxVal, 5);
  const xScale = (v) => M.left + (Math.max(0, v) / Math.max(xMax, 1e-6)) * PW;

  return (
    <div className={styles.svgWrap}>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className={styles.svg}
        role="img"
        aria-label={title}
        onMouseLeave={() => setHov(null)}
      >
        {ticks.map((t) => {
          const x = xScale(t);
          return (
            <g key={t}>
              <line
                x1={x}
                x2={x}
                y1={M.top}
                y2={H - M.bottom}
                className={t === 0 ? styles.axisLine : styles.gridLine}
              />
              <text
                x={x}
                y={H - 8}
                textAnchor="middle"
                className={styles.tickText}
              >
                {unit === 'pctGdp'
                  ? `${t.toFixed(1)}%`
                  : t === 0
                    ? '$0'
                    : t >= 1000
                      ? `$${(t / 1000).toFixed(1)}T`
                      : `$${Math.round(t)}B`}
              </text>
            </g>
          );
        })}

        {rows.map((r, idx) => {
          const y0 = M.top + idx * rowH;
          const v26 = unit === 'pctGdp' ? (r.fy26 / gdp.fy26) * 100 : r.fy26;
          const v28b =
            unit === 'pctGdp'
              ? (r.fy28Baseline / gdp.fy28) * 100
              : r.fy28Baseline;
          const v28p =
            unit === 'pctGdp'
              ? (r.fy28Proposed / gdp.fy28) * 100
              : r.fy28Proposed;
          const isHov = hov && hov.id === r.id;

          return (
            <g
              key={r.id}
              onMouseEnter={() => setHov(r)}
              opacity={hov && !isHov ? 0.52 : 1}
              style={{cursor: 'pointer'}}
            >
              <text
                x={M.left - 10}
                y={y0 + 21}
                textAnchor="end"
                className={styles.tickText}
                fontWeight="600"
              >
                <title>{r.label}</title>
                {trunc(r.label, 33)}
              </text>

              {/* FY26 Actual */}
              <rect
                x={M.left}
                y={y0 + 4}
                width={Math.max(0, xScale(v26) - M.left)}
                height={7}
                fill="#b8c4ca"
                rx={1}
              />
              {/* FY28 Baseline */}
              <rect
                x={M.left}
                y={y0 + 13}
                width={Math.max(0, xScale(v28b) - M.left)}
                height={8}
                fill="#7a8c96"
                rx={1}
              />
              {/* FY28 UPP Proposed */}
              <rect
                x={M.left}
                y={y0 + 23}
                width={Math.max(0, xScale(v28p) - M.left)}
                height={10}
                fill={r.color || '#1d6576'}
                rx={1.5}
              />

              <text
                x={xScale(Math.max(v28p, v28b, 0)) + 6}
                y={y0 + 31}
                className={styles.barValText}
              >
                {fmtVal(r.fy28Proposed, unit, gdp.fy28, false)}
              </text>
            </g>
          );
        })}
      </svg>

      {hov && (
        <div className={styles.tooltip}>
          <div className={styles.tooltipTitle}>{hov.label}</div>
          <div className={styles.tooltipRow}>
            <span>FY 2026 Actual:</span>
            <strong>{fmtVal(hov.fy26, unit, gdp.fy26)}</strong>
          </div>
          <div className={styles.tooltipRow}>
            <span>FY 2028 Baseline:</span>
            <strong>{fmtVal(hov.fy28Baseline, unit, gdp.fy28)}</strong>
          </div>
          <div className={styles.tooltipRow}>
            <span>UPP Policy Delta:</span>
            <strong>{fmtVal(hov.delta, unit, gdp.fy28, true)}</strong>
          </div>
          <div className={styles.tooltipRow}>
            <span>FY 2028 UPP Proposed:</span>
            <strong>{fmtVal(hov.fy28Proposed, unit, gdp.fy28)}</strong>
          </div>
        </div>
      )}

      <div className={styles.legend}>
        <span className={styles.legendItem}>
          <span className={styles.swatch} style={{background: '#b8c4ca'}} />
          <span>FY 2026 Actual (Treasury)</span>
        </span>
        <span className={styles.legendItem}>
          <span className={styles.swatch} style={{background: '#7a8c96'}} />
          <span>FY 2028 Status-Quo Baseline</span>
        </span>
        <span className={styles.legendItem}>
          <span className={styles.swatch} style={{background: '#1d6576'}} />
          <span>FY 2028 UPP Proposed (Colored by Category)</span>
        </span>
      </div>
    </div>
  );
}

export default function FederalBudget2028Chart() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [chartMode, setChartMode] = useState('waterfall'); // 'waterfall' | 'spending' | 'revenues'
  const [unit, setUnit] = useState('nominal'); // 'nominal' | 'pctGdp'
  const [expanded, setExpanded] = useState(() => new Set());

  useEffect(() => {
    let active = true;
    fetch('/data/federal-budget-2028-proposal.json')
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

  const toggleRow = (id) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleExpandAll = () => {
    if (!data) return;
    setExpanded(
      new Set([
        ...data.spending.map((r) => r.id),
        ...data.revenues.map((r) => r.id),
      ]),
    );
  };

  const handleCollapseAll = () => setExpanded(new Set());

  const handleDownloadCsv = () => {
    if (!data) return;
    const header = [
      'section',
      'category_or_policy',
      'fy26_actual_b',
      'fy28_baseline_b',
      'upp_delta_b',
      'fy28_upp_proposed_b',
      'fy32_steady_state_b',
      'notes',
    ];
    const lines = [header.join(',')];
    const emit = (secName, rows) => {
      for (const r of rows) {
        lines.push(
          [
            secName,
            `"${r.label.replace(/"/g, '""')}"`,
            r.fy26,
            r.fy28Baseline,
            r.delta,
            r.fy28Proposed,
            r.fy32Proposed,
            `"${r.baselineDriver.replace(/"/g, '""')}"`,
          ].join(','),
        );
        for (const it of r.items) {
          lines.push(
            [
              `${secName} - Policy`,
              `"  ${it.label.replace(/"/g, '""')}"`,
              '',
              '',
              it.delta,
              '',
              '',
              `"${it.note.replace(/"/g, '""')}"`,
            ].join(','),
          );
        }
      }
    };
    emit('Spending', data.spending);
    emit('Revenues', data.revenues);
    const b = data.totals.balance;
    lines.push(
      ['Summary', '"Federal Surplus / Deficit"', b.fy26, b.fy28Baseline, b.delta, b.fy28Proposed, b.fy32Proposed, '""'].join(','),
    );
    const blob = new Blob([lines.join('\n')], {type: 'text/csv;charset=utf-8;'});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'upp-proposed-fy2028-federal-budget.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  if (error) {
    return (
      <div className={styles.state}>
        Could not load FY 2028 Proposed Budget data ({error}).
      </div>
    );
  }
  if (!data) {
    return (
      <div className={styles.state}>
        Loading Proposed FY 2028 UPP Federal Budget…
      </div>
    );
  }

  const {spending: sTot, revenues: rTot, balance: bTot} = data.totals;
  const {gdp} = data;

  const renderGroup = (rows, sectionTitle, totObj, isRevenue) => (
    <>
      <tr className={styles.sectionRow}>
        <td>{sectionTitle}</td>
        <td>{fmtVal(totObj.fy26, unit, gdp.fy26)}</td>
        <td>{fmtVal(totObj.fy28Baseline, unit, gdp.fy28)}</td>
        <td
          className={
            (isRevenue ? totObj.delta >= 0 : totObj.delta <= 0)
              ? styles.posText
              : styles.negText
          }
        >
          {fmtVal(totObj.delta, unit, gdp.fy28, true)}
        </td>
        <td className={styles.proposedCol}>
          {fmtVal(totObj.fy28Proposed, unit, gdp.fy28)}
        </td>
        <td>{fmtVal(totObj.fy32Proposed, unit, gdp.fy32)}</td>
      </tr>

      {rows.map((r) => {
        const isOpen = expanded.has(r.id);
        const deltaGood = isRevenue ? r.delta > 0.04 : r.delta < -0.04;
        const deltaCost = isRevenue ? r.delta < -0.04 : r.delta > 0.04;
        return (
          <React.Fragment key={r.id}>
            <tr className={styles.catRow} onClick={() => toggleRow(r.id)}>
              <td>
                <div className={styles.cellFlex}>
                  <button
                    type="button"
                    className={styles.expandBtn}
                    aria-expanded={isOpen}
                    aria-label={`${isOpen ? 'Collapse' : 'Expand'} ${r.label}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      toggleRow(r.id);
                    }}
                  >
                    {isOpen ? '▾' : '▸'}
                  </button>
                  <span
                    className={styles.swatch}
                    style={{background: r.color || '#1d6576'}}
                  />
                  <strong>{r.label}</strong>
                  {!isOpen && (
                    <span className={styles.countBadge}>
                      +{r.items.length}
                    </span>
                  )}
                </div>
              </td>
              <td>{fmtVal(r.fy26, unit, gdp.fy26)}</td>
              <td>{fmtVal(r.fy28Baseline, unit, gdp.fy28)}</td>
              <td
                className={
                  deltaGood ? styles.posText : deltaCost ? styles.negText : ''
                }
              >
                {fmtVal(r.delta, unit, gdp.fy28, true)}
              </td>
              <td className={styles.proposedCol}>
                {fmtVal(r.fy28Proposed, unit, gdp.fy28)}
              </td>
              <td>{fmtVal(r.fy32Proposed, unit, gdp.fy32)}</td>
            </tr>

            {isOpen && (
              <>
                <tr className={styles.driverRow}>
                  <td colSpan={6} style={{paddingLeft: '2.2rem'}}>
                    FY 2026 → FY 2028 Baseline Cost Driver: {r.baselineDriver}
                  </td>
                </tr>
                {r.items.map((it) => {
                  const itGood = isRevenue ? it.delta > 0.04 : it.delta < -0.04;
                  const itCost = isRevenue ? it.delta < -0.04 : it.delta > 0.04;
                  return (
                    <tr key={it.id} className={styles.itemRow}>
                      <td style={{paddingLeft: '2.2rem'}}>
                        <div>
                          <strong>{it.label}</strong>
                          {it.policyUrl && (
                            <Link to={it.policyUrl} className={styles.policyLink}>
                              Policy →
                            </Link>
                          )}
                        </div>
                        <div className={styles.itemNote}>{it.note}</div>
                      </td>
                      <td>—</td>
                      <td>—</td>
                      <td
                        className={
                          itGood ? styles.posText : itCost ? styles.negText : ''
                        }
                      >
                        {fmtVal(it.delta, unit, gdp.fy28, true)}
                      </td>
                      <td className={styles.proposedCol}>—</td>
                      <td>—</td>
                    </tr>
                  );
                })}
              </>
            )}
          </React.Fragment>
        );
      })}
    </>
  );

  return (
    <figure className={styles.card}>
      <div className={styles.header}>
        <p className={styles.kicker}>{data.kicker}</p>
        <h2 className={styles.title}>{data.title}</h2>
        <p className={styles.subtitle}>{data.subtitle}</p>
      </div>

      {/* 4 Executive Summary KPI Cards */}
      <div className={styles.kpiGrid}>
        <div className={styles.kpiCard}>
          <div className={styles.kpiLabel}>FY 2028 Proposed Outlays</div>
          <div className={styles.kpiMain}>
            {fmtVal(sTot.fy28Proposed, unit, gdp.fy28)}
          </div>
          <div className={styles.kpiSub}>
            Baseline: {fmtVal(sTot.fy28Baseline, unit, gdp.fy28)} (
            <span className={styles.negText}>
              {fmtVal(sTot.delta, unit, gdp.fy28, true)}
            </span>{' '}
            net investments)
          </div>
        </div>

        <div className={styles.kpiCard}>
          <div className={styles.kpiLabel}>FY 2028 Proposed Revenues</div>
          <div className={styles.kpiMain}>
            {fmtVal(rTot.fy28Proposed, unit, gdp.fy28)}
          </div>
          <div className={styles.kpiSub}>
            Baseline: {fmtVal(rTot.fy28Baseline, unit, gdp.fy28)} (
            <span className={styles.posText}>
              {fmtVal(rTot.delta, unit, gdp.fy28, true)}
            </span>{' '}
            top-down reform)
          </div>
        </div>

        <div className={`${styles.kpiCard} ${styles.kpiHighlight}`}>
          <div className={styles.kpiLabel}>FY 2028 Annual Deficit</div>
          <div className={styles.kpiMain}>
            {fmtVal(bTot.fy28Proposed, unit, gdp.fy28)}
          </div>
          <div className={styles.kpiSub}>
            Baseline: {fmtVal(bTot.fy28Baseline, unit, gdp.fy28)} →{' '}
            <span className={styles.posText}>
              {fmtVal(bTot.delta, unit, gdp.fy28, true)} smaller
            </span>
          </div>
        </div>

        <div className={styles.kpiCard}>
          <div className={styles.kpiLabel}>Hard Platform Guardrails</div>
          <div className={styles.kpiMain}>$300B Def · $0 VAT</div>
          <div className={styles.kpiSub}>
            Zero housing assistance or vouchers,{' '}
            <span className={styles.posText}>−$755B</span> defense cap, and{' '}
            <span className={styles.posText}>−$110B</span> tariff relief.
          </div>
        </div>
      </div>

      {/* Controls */}
      <div className={styles.controls}>
        <div className={styles.controlGroup}>
          <span className={styles.controlLabel}>Chart</span>
          {[
            ['waterfall', 'Deficit Bridge'],
            ['spending', 'Spending Comparison'],
            ['revenues', 'Revenue Comparison'],
          ].map(([k, lbl]) => (
            <button
              key={k}
              type="button"
              className={`${styles.pill} ${chartMode === k ? styles.pillActive : ''}`}
              onClick={() => setChartMode(k)}
            >
              {lbl}
            </button>
          ))}
        </div>

        <div className={styles.controlGroup}>
          <span className={styles.controlLabel}>Units</span>
          {[
            ['nominal', '$ Billions'],
            ['pctGdp', '% of GDP'],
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
      </div>

      {/* Top Interactive Visualization */}
      {chartMode === 'waterfall' ? (
        <WaterfallSvg data={data} unit={unit} />
      ) : chartMode === 'spending' ? (
        <GroupedComparisonSvg
          rows={data.spending}
          unit={unit}
          gdp={gdp}
          title="FY 2026 Actual vs FY 2028 Baseline vs FY 2028 UPP Proposed Spending"
        />
      ) : (
        <GroupedComparisonSvg
          rows={data.revenues}
          unit={unit}
          gdp={gdp}
          title="FY 2026 Actual vs FY 2028 Baseline vs FY 2028 UPP Proposed Revenues"
        />
      )}

      {/* Expandable Line-by-Line Matrix */}
      <div className={styles.matrixBar}>
        <span className={styles.matrixHint}>
          <strong>Line-by-Line FY 2028 Proposal:</strong> click <strong>▸</strong> on any
          category to inspect baseline growth drivers and itemized UPP policy adjustments.
        </span>
        <div className={styles.controlGroup}>
          <button type="button" className={styles.pill} onClick={handleExpandAll}>
            Expand All
          </button>
          <button type="button" className={styles.pill} onClick={handleCollapseAll}>
            Collapse All
          </button>
        </div>
      </div>

      <div className={styles.tableOuter}>
        <table className={styles.table}>
          <thead>
            <tr>
              <th>Budget Category / Itemized Policy</th>
              <th>FY26 Actual</th>
              <th>FY28 Baseline</th>
              <th>UPP Policy Δ</th>
              <th>FY28 Proposed</th>
              <th>FY32 Steady</th>
            </tr>
          </thead>
          <tbody>
            {renderGroup(data.spending, 'Total Federal Outlays (Spending)', sTot, false)}
            {renderGroup(data.revenues, 'Total Federal Revenues (Receipts)', rTot, true)}
            <tr className={styles.balanceRow}>
              <td>Federal Surplus (+) / Deficit (−)</td>
              <td className={styles.negText}>{fmtVal(bTot.fy26, unit, gdp.fy26)}</td>
              <td className={styles.negText}>{fmtVal(bTot.fy28Baseline, unit, gdp.fy28)}</td>
              <td className={styles.posText}>{fmtVal(bTot.delta, unit, gdp.fy28, true)}</td>
              <td className={`${styles.proposedCol} ${styles.negText}`}>
                {fmtVal(bTot.fy28Proposed, unit, gdp.fy28)}
              </td>
              <td className={styles.negText}>{fmtVal(bTot.fy32Proposed, unit, gdp.fy32)}</td>
            </tr>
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
          Download FY28 Proposal CSV
        </button>
      </figcaption>
    </figure>
  );
}
