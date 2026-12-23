import React, {useEffect, useMemo, useRef, useState} from 'react';
import styles from './UppChart.module.css';

const W = 760;
const H = 390;
const M = {top: 26, right: 148, bottom: 48, left: 56};
const PW = W - M.left - M.right;
const PH = H - M.top - M.bottom;

function formatY(val, fmt) {
  if (fmt === 'percent') return `${val.toFixed(1)}%`;
  if (fmt === 'currency') return `$${Math.round(val).toLocaleString()}`;
  return `${Math.round(val)}`;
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

function resolveLabelCollisions(items, minGap = 16) {
  const sorted = [...items].sort((a, b) => a.y - b.y);
  for (let i = 1; i < sorted.length; i++) {
    if (sorted[i].y - sorted[i - 1].y < minGap) {
      sorted[i].y = sorted[i - 1].y + minGap;
    }
  }
  // Keep inside plot bottom bound
  const maxY = M.top + PH;
  for (let i = sorted.length - 1; i >= 0; i--) {
    if (sorted[i].y > maxY) {
      sorted[i].y = maxY;
      if (i > 0 && sorted[i].y - sorted[i - 1].y < minGap) {
        sorted[i - 1].y = sorted[i].y - minGap;
      }
    }
  }
  return sorted;
}

function buildCsv(chart) {
  if (chart.type === 'scatter-outlier') {
    const header = ['country', 'year', 'health_spend_per_capita_usd_ppp', 'life_expectancy_years'];
    const rows = chart.points.map((p) => [
      `"${p.label.replace(/"/g, '""')}"`,
      p.year,
      p.x,
      p.y,
    ]);
    return [header.join(','), ...rows.map((r) => r.join(','))].join('\n');
  }
  const sList = chart.series || [];
  const xs = Array.from(new Set(sList.flatMap((s) => s.data.map((d) => d.x)))).sort((a, b) => a - b);
  const bySeries = sList.map((s) => new Map(s.data.map((d) => [d.x, d])));
  const header = ['date_or_year', ...sList.map((s) => `"${s.label.replace(/"/g, '""')}"`)];
  const rows = xs.map((x) => {
    const first = bySeries.find((m) => m.has(x))?.get(x);
    const lbl = first?.label || x;
    return [lbl, ...bySeries.map((m) => (m.has(x) ? m.get(x).y : ''))];
  });
  return [header.join(','), ...rows.map((r) => r.join(','))].join('\n');
}

function LineChartSvg({chart}) {
  const [hoverIdx, setHoverIdx] = useState(null);
  const svgRef = useRef(null);

  const {xMin, xMax, yInfo, xs, xScale, yScale, endLabels, areaPath} = useMemo(() => {
    const allPts = chart.series.flatMap((s) => s.data);
    const xsUniq = Array.from(new Set(allPts.map((d) => d.x))).sort((a, b) => a - b);
    const x0 = xsUniq[0];
    const x1 = xsUniq[xsUniq.length - 1];
    const ys = allPts.map((d) => d.y);
    const rawMin = chart.yFormat === 'percent' ? 0 : Math.min(...ys) * 0.94;
    const rawMax = Math.max(...ys) * 1.06;
    const yi = niceTicks(rawMin, rawMax, 5);
    const sx = (v) => M.left + ((v - x0) / (x1 - x0 || 1)) * PW;
    const sy = (v) => M.top + PH - ((v - yi.min) / (yi.max - yi.min || 1)) * PH;

    const rawLabels = chart.series.map((s) => {
      const last = s.data[s.data.length - 1];
      return {
        id: s.id,
        label: s.label,
        color: s.color,
        value: last.y,
        x: sx(last.x) + 8,
        y: sy(last.y),
      };
    });
    const labels = resolveLabelCollisions(rawLabels, 20);

    let gapD = '';
    if (chart.type === 'divergence-area' && chart.series.length >= 2) {
      const top = chart.series[0].data.filter((d) => d.x >= (chart.gapStart ?? x0));
      const botMap = new Map(chart.series[1].data.map((d) => [d.x, d.y]));
      const paired = top.filter((d) => botMap.has(d.x));
      if (paired.length > 1) {
        const fwd = paired.map((d, i) => `${i === 0 ? 'M' : 'L'}${sx(d.x).toFixed(1)},${sy(d.y).toFixed(1)}`).join(' ');
        const rev = [...paired]
          .reverse()
          .map((d) => `L${sx(d.x).toFixed(1)},${sy(botMap.get(d.x)).toFixed(1)}`)
          .join(' ');
        gapD = `${fwd} ${rev} Z`;
      }
    }

    return {xMin: x0, xMax: x1, yInfo: yi, xs: xsUniq, xScale: sx, yScale: sy, endLabels: labels, areaPath: gapD};
  }, [chart]);

  const xTicks = useMemo(() => {
    const start = Math.ceil(xMin / 5) * 5;
    const span = xMax - xMin;
    const step = span > 50 ? 10 : span > 20 ? 5 : 4;
    const ticks = [];
    for (let v = start; v <= xMax; v += step) ticks.push(v);
    if (ticks[ticks.length - 1] < Math.floor(xMax) - 2) ticks.push(Math.floor(xMax));
    return ticks;
  }, [xMin, xMax]);

  const handleMove = (e) => {
    const svg = svgRef.current;
    if (!svg) return;
    const rect = svg.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * W;
    if (px < M.left || px > M.left + PW) {
      setHoverIdx(null);
      return;
    }
    const targetX = xMin + ((px - M.left) / PW) * (xMax - xMin);
    let best = 0;
    let bestDist = Infinity;
    for (let i = 0; i < xs.length; i++) {
      const dist = Math.abs(xs[i] - targetX);
      if (dist < bestDist) {
        bestDist = dist;
        best = i;
      }
    }
    setHoverIdx(best);
  };

  const hoverX = hoverIdx !== null ? xs[hoverIdx] : null;
  const hoverPx = hoverX !== null ? xScale(hoverX) : null;
  const hoverRows =
    hoverX !== null
      ? chart.series.map((s) => {
          const pt = s.data.find((d) => d.x === hoverX);
          return {label: s.label, color: s.color, value: pt?.y, dateLbl: pt?.label || String(Math.round(hoverX))};
        })
      : [];

  return (
    <div className={styles.svgWrap}>
      <svg
        ref={svgRef}
        viewBox={`0 0 ${W} ${H}`}
        className={styles.svg}
        role="img"
        aria-label={chart.title}
        onMouseMove={handleMove}
        onMouseLeave={() => setHoverIdx(null)}
      >
        {/* Gridlines */}
        {yInfo.ticks.map((t) => (
          <g key={t}>
            <line
              x1={M.left}
              x2={M.left + PW}
              y1={yScale(t)}
              y2={yScale(t)}
              className={styles.gridLine}
            />
            <text x={M.left - 8} y={yScale(t) + 4} textAnchor="end" className={styles.tickText}>
              {formatY(t, chart.yFormat)}
            </text>
          </g>
        ))}

        {/* Shaded extraction/affordability gap */}
        {areaPath && <path d={areaPath} className={styles.gapArea} />}

        {/* X axis ticks */}
        <line x1={M.left} x2={M.left + PW} y1={M.top + PH} y2={M.top + PH} className={styles.axisLine} />
        {xTicks.map((t) => (
          <text key={t} x={xScale(t)} y={M.top + PH + 20} textAnchor="middle" className={styles.tickText}>
            {t}
          </text>
        ))}

        {/* Vertical annotations */}
        {(chart.annotations || []).map((a) => {
          const ax = xScale(a.x);
          return (
            <g key={a.label}>
              <line x1={ax} x2={ax} y1={M.top} y2={M.top + PH} className={styles.annotLine} />
              <text
                x={ax + 4}
                y={M.top + 11}
                className={styles.annotText}
              >
                {a.label}
              </text>
            </g>
          );
        })}

        {/* Lines */}
        {chart.series.map((s) => {
          const d = s.data
            .map((pt, i) => `${i === 0 ? 'M' : 'L'}${xScale(pt.x).toFixed(1)},${yScale(pt.y).toFixed(1)}`)
            .join(' ');
          return (
            <path
              key={s.id}
              d={d}
              fill="none"
              stroke={s.color}
              strokeWidth={s.id === chart.series[0].id ? 2.8 : 2.5}
              strokeLinejoin="round"
              strokeLinecap="round"
            />
          );
        })}

        {/* Direct inline end labels */}
        {endLabels.map((lbl) => (
          <g key={lbl.id}>
            <circle cx={lbl.x - 8} cy={yScale(lbl.value)} r="3.8" fill={lbl.color} />
            <text x={lbl.x} y={lbl.y - 2} className={styles.endLabel} fill={lbl.color}>
              {lbl.label}
            </text>
            <text x={lbl.x} y={lbl.y + 11} className={styles.endValue}>
              {formatY(lbl.value, chart.yFormat)}
            </text>
          </g>
        ))}

        {/* Hover crosshair */}
        {hoverPx !== null && (
          <g>
            <line x1={hoverPx} x2={hoverPx} y1={M.top} y2={M.top + PH} className={styles.crosshair} />
            {chart.series.map((s) => {
              const pt = s.data.find((d) => d.x === hoverX);
              if (!pt) return null;
              return <circle key={s.id} cx={hoverPx} cy={yScale(pt.y)} r="4.8" fill={s.color} stroke="#f4f1e8" strokeWidth="1.5" />;
            })}
          </g>
        )}

        {/* Gap callout */}
        {chart.gapLabel && (
          <text
            x={xScale((Math.max(chart.gapStart ?? xMin, xMin) + xMax) * 0.56)}
            y={M.top + PH * 0.48}
            textAnchor="middle"
            className={styles.gapLabel}
          >
            {chart.gapLabel}
          </text>
        )}
      </svg>

      {hoverX !== null && (
        <div
          className={styles.tooltip}
          style={{
            left: hoverPx > W * 0.62 ? 'auto' : `${(hoverPx / W) * 100 + 2}%`,
            right: hoverPx > W * 0.62 ? `${((W - hoverPx) / W) * 100 + 2}%` : 'auto',
          }}
        >
          <div className={styles.tooltipDate}>{hoverRows[0]?.dateLbl}</div>
          {hoverRows.map((r) => (
            <div key={r.label} className={styles.tooltipRow}>
              <span className={styles.dot} style={{background: r.color}} />
              <span>{r.label}:</span>
              <strong>{r.value != null ? formatY(r.value, chart.yFormat) : '—'}</strong>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function ScatterChartSvg({chart}) {
  const [hovered, setHovered] = useState(null);
  const SM = {top: 28, right: 36, bottom: 52, left: 58};
  const SPW = W - SM.left - SM.right;
  const SPH = H - SM.top - SM.bottom;

  const {xInfo, yInfo, sx, sy} = useMemo(() => {
    const xs = chart.points.map((p) => p.x);
    const ys = chart.points.map((p) => p.y);
    const xi = niceTicks(Math.min(...xs) * 0.85, Math.max(...xs) * 1.06, 5);
    const yi = niceTicks(Math.floor(Math.min(...ys) - 1), Math.ceil(Math.max(...ys) + 1), 5);
    return {
      xInfo: xi,
      yInfo: yi,
      sx: (v) => SM.left + ((v - xi.min) / (xi.max - xi.min || 1)) * SPW,
      sy: (v) => SM.top + SPH - ((v - yi.min) / (yi.max - yi.min || 1)) * SPH,
    };
  }, [chart]);

  return (
    <div className={styles.svgWrap}>
      <svg viewBox={`0 0 ${W} ${H}`} className={styles.svg} role="img" aria-label={chart.title}>
        {/* Horizontal grid */}
        {yInfo.ticks.map((t) => (
          <g key={t}>
            <line x1={SM.left} x2={SM.left + SPW} y1={sy(t)} y2={sy(t)} className={styles.gridLine} />
            <text x={SM.left - 8} y={sy(t) + 4} textAnchor="end" className={styles.tickText}>
              {t}
            </text>
          </g>
        ))}

        {/* Vertical ticks */}
        {xInfo.ticks.map((t) => (
          <g key={t}>
            <line x1={sx(t)} x2={sx(t)} y1={SM.top + SPH} y2={SM.top + SPH + 5} className={styles.axisLine} />
            <text x={sx(t)} y={SM.top + SPH + 20} textAnchor="middle" className={styles.tickText}>
              ${t.toLocaleString()}
            </text>
          </g>
        ))}
        <line x1={SM.left} x2={SM.left + SPW} y1={SM.top + SPH} y2={SM.top + SPH} className={styles.axisLine} />
        <text x={SM.left + SPW / 2} y={H - 10} textAnchor="middle" className={styles.axisTitle}>
          {chart.xLabel}
        </text>
        <text
          transform={`translate(16, ${SM.top + SPH / 2}) rotate(-90)`}
          textAnchor="middle"
          className={styles.axisTitle}
        >
          {chart.yLabel}
        </text>

        {/* Peer median reference lines */}
        {chart.medianX && (
          <g>
            <line x1={sx(chart.medianX)} x2={sx(chart.medianX)} y1={SM.top} y2={SM.top + SPH} className={styles.annotLine} />
            <text x={sx(chart.medianX) + 4} y={SM.top + 12} className={styles.annotText}>
              Peer median: ${chart.medianX.toLocaleString()}
            </text>
          </g>
        )}
        {chart.medianY && (
          <g>
            <line x1={SM.left} x2={SM.left + SPW} y1={sy(chart.medianY)} y2={sy(chart.medianY)} className={styles.annotLine} />
            <text x={SM.left + 6} y={sy(chart.medianY) - 6} className={styles.annotText}>
              Peer median life exp.: {chart.medianY} yrs
            </text>
          </g>
        )}

        {/* Dots */}
        {chart.points.map((p) => {
          const cx = sx(p.x);
          const cy = sy(p.y);
          const isUS = p.highlight;
          const isHov = hovered?.label === p.label;
          return (
            <g
              key={p.label}
              onMouseEnter={() => setHovered(p)}
              onMouseLeave={() => setHovered(null)}
              style={{cursor: 'pointer'}}
            >
              <circle
                cx={cx}
                cy={cy}
                r={isUS ? 8.5 : isHov ? 7 : 5.5}
                fill={isUS ? '#b84a39' : '#1d6576'}
                opacity={isUS ? 1 : 0.85}
                stroke={isHov || isUS ? '#102b3a' : 'none'}
                strokeWidth={isUS ? 1.8 : 1.2}
              />
              <text
                x={isUS ? cx - 12 : cx + 8}
                y={cy + 4}
                textAnchor={isUS ? 'end' : 'start'}
                className={isUS ? styles.usPointLabel : styles.peerPointLabel}
              >
                {p.label}
              </text>
            </g>
          );
        })}
      </svg>

      {hovered && (
        <div className={styles.tooltip} style={{right: '14px', top: '10px'}}>
          <div className={styles.tooltipDate}>
            {hovered.label} ({hovered.year})
          </div>
          <div className={styles.tooltipRow}>
            <span>Spending:</span>
            <strong>${hovered.x.toLocaleString()}</strong>
          </div>
          <div className={styles.tooltipRow}>
            <span>Life expectancy:</span>
            <strong>{hovered.y} yrs</strong>
          </div>
        </div>
      )}
    </div>
  );
}

export default function UppChart({id}) {
  const [chart, setChart] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    fetch(`/data/charts/${id}.json`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        if (active) setChart(data);
      })
      .catch((err) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [id]);

  const handleDownloadCsv = () => {
    if (!chart) return;
    const csvText = buildCsv(chart);
    const blob = new Blob([csvText], {type: 'text/csv;charset=utf-8;'});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${chart.id}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (error) {
    return <div className={styles.state}>Could not load chart data ({error}).</div>;
  }
  if (!chart) {
    return <div className={styles.state}>Loading chart…</div>;
  }

  return (
    <figure className={styles.card}>
      <div className={styles.header}>
        <p className={styles.kicker}>{chart.kicker}</p>
        <h3 className={styles.title}>{chart.title}</h3>
        <p className={styles.subtitle}>{chart.subtitle}</p>
      </div>

      {chart.type === 'scatter-outlier' ? (
        <ScatterChartSvg chart={chart} />
      ) : (
        <LineChartSvg chart={chart} />
      )}

      <figcaption className={styles.footer}>
        <span>
          Source:{' '}
          <a href={chart.sourceUrl} target="_blank" rel="noreferrer">
            {chart.source}
          </a>
          {chart.updated ? ` · Updated ${chart.updated}` : ''}
        </span>
        <button type="button" className={styles.csvBtn} onClick={handleDownloadCsv}>
          Download CSV
        </button>
      </figcaption>
    </figure>
  );
}
