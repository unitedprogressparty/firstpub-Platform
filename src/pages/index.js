import React from 'react';
import Layout from '@theme/Layout';
import Link from '@docusaurus/Link';
import styles from './index.module.css';

const PILLARS = [
  {
    kicker: 'Vision',
    title: 'The Wonders We Have Made',
    description:
      'What working hands have already built, our economic and social vision for progress, and what we refuse to surrender.',
    links: [
      {label: 'Wonders We Have Made', to: '/docs/The Wonders We Have Made'},
      {label: 'Political Philosophy', to: '/docs/Vision For Progress/Political Philosophy'},
      {label: 'Compare Parties', to: '/docs/SEE Comparison To Other Parties'},
    ],
  },
  {
    kicker: 'Policy Agenda',
    title: 'Domestic, Foreign & Budget',
    description:
      'Progressive taxation with zero VAT or regressive taxes, public options, clean energy, housing abundance, and restrained diplomacy.',
    links: [
      {label: 'Domestic Agenda', to: '/docs/Domestic Agenda'},
      {label: 'Foreign Policy', to: '/docs/Foreign Policy'},
      {label: 'Federal Budget', to: '/docs/Federal budget'},
    ],
  },
  {
    kicker: 'Governing Blueprint',
    title: 'By Department & Agency',
    description:
      'Every Cabinet department, all 65 independent agencies, and legislative oversight bodies mapped to forward-facing mandates.',
    links: [
      {label: 'Implementation Matrix', to: '/docs/Branches'},
      {label: 'Cabinet Departments', to: '/docs/Departments'},
      {label: 'Independent Agencies', to: '/docs/Agencies/Independent Agencies'},
    ],
  },
  {
    kicker: 'Structural Power',
    title: 'Oligarchy & Corporate Power',
    description:
      'Billionaire dynasties, corporate monopolies, private equity extractors, dark money, media capture, and carceral profiteers.',
    links: [
      {label: 'Open Section', to: '/docs/Preface End facism/oligarchy'},
      {label: 'Billionaires & Dynasties', to: '/docs/Preface End facism/oligarchy/Billionaires and Dynasties'},
      {label: 'Worst Corporations', to: '/docs/Preface End facism/oligarchy/Worst 50 Corporations and Monopolies'},
    ],
  },
  {
    kicker: 'Accountability',
    title: 'End Fascism & Keep Track',
    description:
      'Primary-source ledger tracking executive orders, named officials, agency harms, casualties, lawsuits, and reversal blueprints.',
    links: [
      {label: 'Keep Track Hub', to: '/docs/Preface End facism/keep track'},
      {label: 'Why Is Fascism Bad', to: '/docs/Preface End facism/why-is-fascism-bad'},
      {label: 'Live Explorer', href: 'https://unitedprogressparty.com/explorer/'},
    ],
  },
  {
    kicker: 'Organization',
    title: 'Party Business & Research',
    description:
      'Open bylaws, compliance standards, transparent party budgets, voter research, and the primary-source literature library.',
    links: [
      {label: 'Party Business', to: '/docs/Party Business'},
      {label: 'Bylaws', to: '/docs/Party Business/Bylaws'},
      {label: 'Nominations and Primaries', to: '/docs/Party Business/Nominations and primaries'},
      {label: 'Research Library', to: '/docs/Lit Summery'},
    ],
  },
];

export default function Home() {
  return (
    <Layout
      title="United Progress Party"
      description="A public home for participation, policy, and practical progress."
    >
      <main className={styles.page}>
        <section className={styles.hero}>
          <div className={styles.heroCopy}>
            <p className={styles.kicker}>United Progress Party</p>
            <h1 className={styles.title}>
              A public home for participation, policy, and practical progress.
            </h1>
            <p className={styles.lead}>
              An open-book platform pairing forward-looking economic, social,
              and constitutional reforms with a primary-source accountability
              record of oligarchic capture and executive abuse.
            </p>
            <div className={styles.actions}>
              <Link className={styles.primaryBtn} to="/docs/Big Changes">
                Read the Platform
              </Link>
              <Link
                className={styles.secondaryBtn}
                to="/docs/Preface End facism/keep track"
              >
                Explore Keep Track
              </Link>
              <Link className={styles.ghostBtn} to="/search">
                Search 2,160+ Docs
              </Link>
            </div>
          </div>
          <div className={styles.heroVisual}>
            <img
              src="/img/wonders/wonders-opener.jpg"
              alt="Golden Gate Bridge tower rising through Pacific fog above San Francisco"
              className={styles.heroImage}
            />
          </div>
        </section>

        <section className={styles.gridSection}>
          <div className={styles.grid}>
            {PILLARS.map((pillar) => (
              <article key={pillar.title} className={styles.card}>
                <p className={styles.cardKicker}>{pillar.kicker}</p>
                <h2 className={styles.cardTitle}>{pillar.title}</h2>
                <p className={styles.cardDesc}>{pillar.description}</p>
                <div className={styles.cardLinks}>
                  {pillar.links.map((item) =>
                    item.href ? (
                      <a
                        key={item.label}
                        href={item.href}
                        className={styles.cardLink}
                      >
                        {item.label} →
                      </a>
                    ) : (
                      <Link
                        key={item.label}
                        to={item.to}
                        className={styles.cardLink}
                      >
                        {item.label} →
                      </Link>
                    ),
                  )}
                </div>
              </article>
            ))}
          </div>
        </section>
      </main>
    </Layout>
  );
}
