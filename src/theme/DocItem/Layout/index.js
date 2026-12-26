import React from 'react';
import clsx from 'clsx';
import Layout from '@theme-original/DocItem/Layout';
import {useDoc} from '@docusaurus/plugin-content-docs/client';
import styles from './styles.module.css';

export default function LayoutWrapper(props) {
  const {frontMatter} = useDoc();
  const img = frontMatter?.spread_image;

  if (!img) {
    return <Layout {...props} />;
  }

  const alt = frontMatter.spread_alt || frontMatter.title || '';
  const kicker = frontMatter.spread_kicker;
  const caption = frontMatter.spread_caption;
  const credit = frontMatter.spread_credit;
  const license = frontMatter.spread_license;
  const sourceUrl = frontMatter.spread_source_url;
  const isBanner = frontMatter.spread_layout === 'banner';

  return (
    <div
      className={clsx(
        'upp-textbook-spread',
        isBanner ? styles.bannerWrap : styles.spreadGrid,
      )}
    >
      <aside
        className={isBanner ? styles.bannerHero : styles.spreadLeft}
        aria-label={alt}
      >
        <img
          src={img}
          alt={alt}
          className={styles.spreadImage}
          loading="eager"
          decoding="async"
        />
        {(kicker || caption || credit) && (
          <div className={styles.spreadOverlay}>
            {kicker && <div className={styles.spreadKicker}>{kicker}</div>}
            {caption && <p className={styles.spreadCaption}>{caption}</p>}
            {credit && (
              <div className={styles.spreadCredit}>
                Photo:{' '}
                {sourceUrl ? (
                  <a href={sourceUrl} target="_blank" rel="noopener noreferrer">
                    {credit}
                  </a>
                ) : (
                  credit
                )}
                {license ? ` (${license})` : ''}
              </div>
            )}
          </div>
        )}
      </aside>
      <div className={isBanner ? styles.bannerBody : styles.spreadRight}>
        <Layout {...props} />
      </div>
    </div>
  );
}
