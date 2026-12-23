import React, {useEffect, useMemo, useRef, useState} from 'react';
import styles from './UppChart.module.css';

const W = 760;
const H = 390;
const M = {top: 26, right: 148, bottom: 48, left: 56};
const PW = W - M.left - M.right;
const PH = H - M.top - M.bottom;

function formatY(val, fmt) {
  if (fmt === 'percent') return `${val.toFixed(1)}%`;
  if (fmt === 'percent-int') return `${Math.round(val)}%`;
  if (fmt === 'currency') return `$${Math.round(val).toLocaleString()}`;
  if (fmt === 'currency-usd-b') {
    return val >= 1000
      ? `$${(val / 1000).toFixed(2)}T`
      : `$${Math.round(val).toLocaleString()}B`;
  }
  if (fmt === 'currency-usd-t') return `$${val.toFixed(1)}T`;
  if (fmt === 'decimal') return `${val.toFixed(2)}`;
  if (fmt === 'decimal1') return `${val.toFixed(1)}`;
  if (fmt === 'temp-c') return `${val >= 0 ? '+' : ''}${val.toFixed(2)}°C`;
  if (fmt === 'tons') return `${val.toFixed(1)} t`;
  if (fmt === 'cents-kwh') return `$${val.toFixed(3)}/kWh`;
  if (fmt === 'millions') return `${val.toFixed(1)}M`;
  if (fmt === 'billions') return `$${val >= 100 ? Math.round(val).toLocaleString() : val.toFixed(1)}B`;
  if (fmt === 'm-tonnes') return `${val >= 100 ? Math.round(val).toLocaleString() : val.toFixed(1)} Mt`;
  if (fmt === 'b-tonnes') return `${val.toFixed(1)} Gt`;
  if (fmt === 'score') return `${val.toFixed(2)}`;
  if (fmt === 'per-100k') return `${Math.round(val).toLocaleString()}`;
  if (fmt === 'hours') return `${Math.round(val).toLocaleString()} hrs`;
  return `${Math.round(val).toLocaleString()}`;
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
  const minY = M.top + 10;
  const maxY = M.top + PH;
  for (let i = 0; i < sorted.length; i++) {
    if (sorted[i].y < minY) sorted[i].y = minY;
    if (i > 0 && sorted[i].y - sorted[i - 1].y < minGap) {
      sorted[i].y = sorted[i - 1].y + minGap;
    }
  }
  for (let i = sorted.length - 1; i >= 0; i--) {
    if (sorted[i].y > maxY) {
      sorted[i].y = maxY;
      if (i > 0 && sorted[i].y - sorted[i - 1].y < minGap) {
        sorted[i - 1].y = sorted[i].y - minGap;
      }
    }
  }
  for (let i = 0; i < sorted.length; i++) {
    if (sorted[i].y < minY) sorted[i].y = minY;
  }
  return sorted;
}

function slugHeader(text, fallback) {
  if (!text) return fallback;
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '') || fallback;
}

function buildCsv(chart) {
  if (chart.type === 'horizontal-bar') {
    const header = ['label', 'value', 'year', 'note'];
    const rows = chart.bars.map((b) => [
      `"${String(b.label || '').replace(/"/g, '""')}"`,
      b.value,
      b.year ?? '',
      `"${String(b.note || '').replace(/"/g, '""')}"`,
    ]);
    return [header.join(','), ...rows.map((r) => r.join(','))].join('\n');
  }
  if (chart.type === 'scatter-outlier') {
    const header = [
      'country',
      'year',
      slugHeader(chart.xLabel, 'x_value'),
      slugHeader(chart.yLabel, 'y_value'),
    ];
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

  const {xMin, xMax, yInfo, xs, xScale, yScale, endLabels, areaPath, singleAreaPath} = useMemo(() => {
    const allPts = chart.series.flatMap((s) => s.data);
    const xsUniq = Array.from(new Set(allPts.map((d) => d.x))).sort((a, b) => a - b);
    const x0 = xsUniq[0];
    const x1 = xsUniq[xsUniq.length - 1];
    const ys = allPts.map((d) => d.y);
    const ysMin = Math.min(...ys);
    const ysMax = Math.max(...ys);
    const rawMin =
      chart.minY != null
        ? chart.minY
        : chart.yFormat === 'percent'
          ? 0
          : ysMin < 0
            ? ysMin * 1.08
            : ysMin * 0.94;
    const rawMax = ysMax <= 0 ? 0.1 : ysMax * 1.06;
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
    const labels = resolveLabelCollisions(rawLabels, 22);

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

    let singleD = '';
    if (chart.type === 'single-area' && chart.series.length >= 1 && chart.series[0].data.length > 1) {
      const pts = chart.series[0].data;
      const baseVal = chart.zeroLine ? 0 : yi.min;
      const baseY = sy(baseVal).toFixed(1);
      const fwd = pts.map((d, i) => `${i === 0 ? 'M' : 'L'}${sx(d.x).toFixed(1)},${sy(d.y).toFixed(1)}`).join(' ');
      singleD = `${fwd} L${sx(pts[pts.length - 1].x).toFixed(1)},${baseY} L${sx(pts[0].x).toFixed(1)},${baseY} Z`;
    }

    return {
      xMin: x0,
      xMax: x1,
      yInfo: yi,
      xs: xsUniq,
      xScale: sx,
      yScale: sy,
      endLabels: labels,
      areaPath: gapD,
      singleAreaPath: singleD,
    };
  }, [chart]);

  const xTicks = useMemo(() => {
    const span = xMax - xMin;
    const step = span > 90 ? 20 : span > 50 ? 10 : span > 20 ? 5 : span > 10 ? 2 : 1;
    const start = Math.ceil(xMin / step) * step;
    const ticks = [];
    for (let v = start; v <= xMax; v += step) ticks.push(v);
    const lastT = ticks[ticks.length - 1];
    const maxFloor = Math.floor(xMax);
    if (lastT === undefined || maxFloor - lastT >= Math.max(2, step * 0.45)) {
      ticks.push(maxFloor);
    }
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

        {/* Shaded extraction/affordability gap or single area */}
        {areaPath && <path d={areaPath} className={styles.gapArea} />}
        {singleAreaPath && (
          <path d={singleAreaPath} fill={chart.series[0].color} fillOpacity={0.14} />
        )}

        {/* Zero reference line when crossing zero */}
        {chart.zeroLine && yInfo.min < 0 && yInfo.max > 0 && (
          <line
            x1={M.left}
            x2={M.left + PW}
            y1={yScale(0)}
            y2={yScale(0)}
            className={styles.axisLine}
          />
        )}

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

function HorizontalBarChartSvg({chart}) {
  const [hovered, setHovered] = useState(null);
  const rowH = 28;
  const BM = {top: 22, right: 86, bottom: 38, left: 168};
  const BH = Math.max(260, BM.top + BM.bottom + chart.bars.length * rowH);
  const BPW = W - BM.left - BM.right;
  const BPH = BH - BM.top - BM.bottom;

  const {xInfo, sx} = useMemo(() => {
    const vals = chart.bars.map((b) => b.value);
    const refVal = chart.referenceLine?.value || 0;
    const maxVal = Math.max(...vals, refVal, 1);
    const xi = niceTicks(0, maxVal * 1.08, 4);
    return {
      xInfo: xi,
      sx: (v) => BM.left + (v / (xi.max || 1)) * BPW,
    };
  }, [chart, BPW]);

  const refX = chart.referenceLine ? sx(chart.referenceLine.value) : null;
  const stepY = BPH / Math.max(chart.bars.length, 1);
  const barH = Math.min(18, Math.max(12, stepY * 0.68));

  return (
    <div className={styles.svgWrap}>
      <svg
        viewBox={`0 0 ${W} ${BH}`}
        className={styles.svg}
        role="img"
        aria-label={chart.title}
      >
        {/* Vertical gridlines */}
        {xInfo.ticks.map((t) => (
          <g key={t}>
            <line
              x1={sx(t)}
              x2={sx(t)}
              y1={BM.top}
              y2={BM.top + BPH}
              className={styles.gridLine}
            />
            <text
              x={sx(t)}
              y={BM.top + BPH + 20}
              textAnchor="middle"
              className={styles.tickText}
            >
              {formatY(t, chart.yFormat)}
            </text>
          </g>
        ))}

        {/* Baseline */}
        <line
          x1={BM.left}
          x2={BM.left}
          y1={BM.top}
          y2={BM.top + BPH}
          className={styles.axisLine}
        />

        {/* Reference line */}
        {chart.referenceLine && refX !== null && (
          <g>
            <line
              x1={refX}
              x2={refX}
              y1={BM.top - 4}
              y2={BM.top + BPH}
              className={styles.annotLine}
            />
            <text
              x={refX + 4}
              y={BM.top - 8}
              className={styles.annotText}
            >
              {chart.referenceLine.label}
            </text>
          </g>
        )}

        {/* Bars */}
        {chart.bars.map((b, idx) => {
          const cy = BM.top + idx * stepY + stepY / 2;
          const by = cy - barH / 2;
          const bw = Math.max(1.5, sx(b.value) - BM.left);
          const isHov = hovered?.label === b.label;
          const fill = b.color || (b.highlight ? '#b84a39' : '#1d6576');
          return (
            <g
              key={b.label}
              onMouseEnter={() => setHovered(b)}
              onMouseLeave={() => setHovered(null)}
              style={{cursor: 'pointer'}}
            >
              <text
                x={BM.left - 10}
                y={cy + 4}
                textAnchor="end"
                className={b.highlight ? styles.barLabelHighlight : styles.barLabel}
              >
                {b.label}
              </text>
              <rect
                x={BM.left}
                y={by}
                width={bw}
                height={barH}
                rx="3"
                fill={fill}
                opacity={hovered && !isHov ? 0.68 : 1}
              />
              <text
                x={BM.left + bw + 7}
                y={cy + 4}
                className={b.highlight ? styles.barLabelHighlight : styles.endValue}
              >
                {formatY(b.value, chart.yFormat)}
              </text>
            </g>
          );
        })}
      </svg>

      {hovered && (
        <div className={styles.tooltip} style={{right: '14px', top: '10px'}}>
          <div className={styles.tooltipDate}>
            {hovered.label}
            {hovered.year ? ` (${hovered.year})` : ''}
          </div>
          <div className={styles.tooltipRow}>
            <span>Value:</span>
            <strong>{formatY(hovered.value, chart.yFormat)}</strong>
          </div>
          {hovered.note && (
            <div style={{fontSize: '0.72rem', opacity: 0.85, marginTop: '0.2rem'}}>
              {hovered.note}
            </div>
          )}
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
    a.download = `${chart.id.replace(/\//g, '-')}.csv`;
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
      ) : chart.type === 'horizontal-bar' ? (
        <HorizontalBarChartSvg chart={chart} />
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
