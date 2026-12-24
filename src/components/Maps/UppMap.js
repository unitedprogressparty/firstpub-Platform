import React, {useEffect, useState} from 'react';
import useBaseUrl from '@docusaurus/useBaseUrl';
import styles from './UppMap.module.css';

function parseSvgMeta(svgText) {
  const readAttr = (name) => {
    const match = svgText.match(new RegExp(`data-${name}="([^"]*)"`));
    return match ? match[1] : '';
  };
  return {
    kicker: readAttr('kicker'),
    title: readAttr('title'),
    subtitle: readAttr('subtitle'),
    projection: readAttr('projection') || 'Lambert Azimuthal Equal-Area',
    source: readAttr('source') || 'Natural Earth (public domain)',
    sourceUrl: readAttr('source-url') || 'https://www.naturalearthdata.com/',
  };
}

export default function UppMap({id}) {
  const svgPath = id.includes('/') ? `/maps/${id}.svg` : `/maps/countries/${id}.svg`;
  const svgUrl = useBaseUrl(svgPath);
  const [svgMarkup, setSvgMarkup] = useState('');
  const [meta, setMeta] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    fetch(svgUrl)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.text();
      })
      .then((text) => {
        if (!active) return;
        setSvgMarkup(text);
        setMeta(parseSvgMeta(text));
      })
      .catch((err) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [svgUrl]);

  if (error) {
    return <div className={styles.state}>Could not load map ({error}).</div>;
  }
  if (!svgMarkup || !meta) {
    return <div className={styles.state}>Loading map…</div>;
  }

  return (
    <figure className={styles.card}>
      <div className={styles.header}>
        {meta.kicker && <p className={styles.kicker}>{meta.kicker}</p>}
        {meta.title && <h3 className={styles.title}>{meta.title}</h3>}
        {meta.subtitle && <p className={styles.subtitle}>{meta.subtitle}</p>}
      </div>

      <div
        className={styles.mapWrap}
        dangerouslySetInnerHTML={{__html: svgMarkup}}
      />

      <figcaption className={styles.footer}>
        <span>
          Source:{' '}
          <a
            href={meta.sourceUrl}
            target="_blank"
            rel="noreferrer"
          >
            {meta.source}
          </a>
          {meta.projection ? ` · ${meta.projection}` : ''}
        </span>
        <a
          className={styles.downloadBtn}
          href={svgUrl}
          download={`${id.replace(/\//g, '-')}.svg`}
        >
          Download SVG
        </a>
      </figcaption>
    </figure>
  );
}
