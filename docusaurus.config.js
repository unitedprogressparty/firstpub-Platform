// @ts-check
// `@type` JSDoc annotations allow editor autocompletion and type checking
// (when paired with `@ts-check`).
// There are various equivalent ways to declare your Docusaurus config.
// See: https://docusaurus.io/docs/api/docusaurus-config

import {themes as prismThemes} from 'prism-react-renderer';

// This runs in Node.js - Don't use client-side code here (browser APIs, JSX...)

/** @type {import('@docusaurus/types').Config} */
const config = {
  title: 'United Progress Party',
  tagline: 'A public home for participation, policy, and practical progress.',
  favicon: 'img/favicon.ico',

  url: 'https://unitedprogressparty.com',
  baseUrl: '/',

  organizationName: 'unitedprogressparty',
  projectName: 'firstpub-Platform',

  onBrokenLinks: 'throw',
  onBrokenMarkdownLinks: 'throw',

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  presets: [
    [
      'classic',
      /** @type {import('@docusaurus/preset-classic').Options} */
      ({
        docs: {
          sidebarPath: './sidebars.js',
          async sidebarItemsGenerator({defaultSidebarItemsGenerator, ...args}) {
            const items = await defaultSidebarItemsGenerator(args);
            function stripLinkedIndexChildren(list) {
              return list.map((item) => {
                if (item.type === 'category' && Array.isArray(item.items)) {
                  const linkedId = item.link?.type === 'doc' ? item.link.id : null;
                  const cleaned = stripLinkedIndexChildren(item.items).filter(
                    (child) => !(child.type === 'doc' && (child.id === linkedId || child.id.endsWith('/index'))),
                  );
                  return {...item, items: cleaned};
                }
                return item;
              });
            }
            return stripLinkedIndexChildren(items).filter(
              (item) => !(item.type === 'doc' && item.id.endsWith('/index')),
            );
          },
        },
        blog: false,
        theme: {
          customCss: './src/css/custom.css',
        },
      }),
    ],
  ],

  themeConfig:
    /** @type {import('@docusaurus/preset-classic').ThemeConfig} */
    ({
      image: 'img/upp-social-card.jpg',
      navbar: {
        title: 'United Progress Party',
        items: [
          {
            type: 'dropdown',
            label: 'Vision',
            position: 'left',
            items: [
              {
                to: '/docs/Big Changes',
                label: 'The United Progress Party',
              },
              {
                to: '/docs/The Wonders We Have Made',
                label: 'The Wonders We Have Made',
              },
              {
                to: '/docs/Vision For Progress',
                label: 'Vision for Progress',
              },
              {
                to: '/docs/Existential threats to us quality of life and global hegemony',
                label: 'Existential Threats',
              },
              {
                to: '/docs/SEE Comparison To Other Parties',
                label: 'Comparison to Other Parties',
              },
            ],
          },
          {
            type: 'dropdown',
            label: 'End Fascism',
            position: 'left',
            items: [
              {
                to: '/docs/Preface End facism',
                label: 'Overview',
              },
              {
                to: '/docs/Preface End facism/Post mortem analysis',
                label: '2024 Post-Mortem',
              },
              {
                to: '/docs/Preface End facism/How to win',
                label: 'How to Win',
              },
              {
                to: '/docs/Preface End facism/Top Urgent Priorities Based on Election Sweep',
                label: 'Top Urgent Priorities',
              },
              {
                to: '/docs/Preface End facism/Civic Restoration',
                label: 'Civic Restoration',
              },
              {
                to: '/docs/Preface End facism/oligarchy',
                label: 'Oligarchy & Corporate Power',
              },
              {
                to: '/docs/Preface End facism/The issues aren_t the problem',
                label: "The Issues Aren't the Problem",
              },
              {
                to: '/docs/Preface End facism/why-is-fascism-bad',
                label: 'Why Is Fascism Bad',
              },
              {
                to: '/docs/Preface End facism/Peaceful Resistance Guide',
                label: 'Peaceful Resistance Guide',
              },
            ],
          },
          {
            type: 'dropdown',
            label: 'Policy Agenda',
            position: 'left',
            items: [
              {
                to: '/docs/Domestic Agenda',
                label: 'Domestic Agenda',
              },
              {
                to: '/docs/Foreign Policy',
                label: 'Foreign Policy',
              },
              {
                to: '/docs/Federal budget',
                label: 'Federal Budget',
              },
              {
                to: '/docs/Endorsements/State By State',
                label: 'By State',
              },
            ],
          },
          {
            type: 'dropdown',
            label: 'By Department',
            position: 'left',
            items: [
              {
                to: '/docs/Branches',
                label: 'Overview (Implementation Matrix)',
              },
              {
                to: '/docs/Departments',
                label: 'Cabinet Departments',
              },
              {
                to: '/docs/Agencies/Independent Agencies',
                label: 'Independent Agencies',
              },
              {
                to: '/docs/Branches/Congress_Legislative_Mandate',
                label: 'U.S. Congress',
              },
              {
                to: '/docs/Branches/legislative-agencies/GAO',
                label: 'Legislative Agencies (GAO, CBO, LOC)',
              },
              {
                to: '/docs/Branches/Judiciary_and_State_Compacts',
                label: 'Federal Judiciary & State Compacts',
              },
            ],
          },
          {
            type: 'dropdown',
            label: 'Keep Track',
            position: 'left',
            items: [
              {
                to: '/docs/Preface End facism/keep track',
                label: 'Keep Track Hub',
              },
              {
                to: '/docs/Preface End facism/keep track/by_topic',
                label: 'By Topic',
              },
              {
                to: '/docs/Preface End facism/keep track/by_victim',
                label: 'By Victim (Federal & Local)',
              },
              {
                to: '/docs/Preface End facism/keep track/by_agency',
                label: 'By Agency',
              },
              {
                to: '/docs/Preface End facism/keep track/chronological_timeline',
                label: 'By Date (Timeline)',
              },
              {
                to: '/docs/Officials',
                label: 'By Official',
              },
              {
                to: '/docs/Preface End facism/keep track/by_solution',
                label: 'By Solution',
              },
              {
                to: '/docs/Preface End facism/Executive Orders',
                label: 'Executive Orders',
              },
              {
                to: '/docs/Preface End facism/keep track/project_2025',
                label: 'Project 2025 Tracker',
              },
            ],
          },
          {
            to: '/docs/Lit Summery',
            label: 'Research Library',
            position: 'left',
          },
          {
            type: 'dropdown',
            label: 'Party Business',
            position: 'left',
            items: [
              {
                to: '/docs/Party Business',
                label: 'Overview',
              },
              {
                to: '/docs/Party Business/Bylaws',
                label: 'Bylaws',
              },
              {
                to: '/docs/Party Business/Nominations and primaries',
                label: 'Nominations and Primaries',
              },
              {
                to: '/docs/Party Business/Compliance',
                label: 'Compliance',
              },
              {
                to: '/docs/Party Business/Party budget',
                label: 'Party Budget',
              },
              {
                to: '/docs/Party Business/Money',
                label: 'Party Finance',
              },
              {
                to: '/docs/Party Business/Intelligence',
                label: 'Polling & Voter Research',
              },
            ],
          },
          {
            to: '/search',
            label: 'Search',
            position: 'right',
          },
          {
            href: 'https://unitedprogressparty.com/explorer/',
            label: 'Live Explorer',
            position: 'right',
          },
        ],
      },
      footer: {
        style: 'dark',
        links: [
          {
            title: 'Start here',
            items: [
              {
                label: 'The United Progress Party',
                to: '/docs/Big Changes',
              },
              {
                label: 'The Wonders We Have Made',
                to: '/docs/The Wonders We Have Made',
              },
              {
                label: 'Vision for Progress',
                to: '/docs/Vision For Progress',
              },
              {
                label: 'How to Win',
                to: '/docs/Preface End facism/How to win',
              },
              {
                label: 'Oligarchy & Corporate Power',
                to: '/docs/Preface End facism/oligarchy',
              },
              {
                label: 'Keep Track',
                to: '/docs/Preface End facism/keep track',
              },
            ],
          },
          {
            title: 'The party',
            items: [
              {
                label: 'Bylaws',
                to: '/docs/Party Business/Bylaws',
              },
              {
                label: 'Comparison to Other Parties',
                to: '/docs/SEE Comparison To Other Parties',
              },
              {
                label: 'GitHub',
                href: 'https://github.com/unitedprogressparty/firstpub-Platform',
              },
            ],
          },
        ],
        copyright: `United Progress Party`,
      },
      prism: {
        theme: prismThemes.github,
        darkTheme: prismThemes.dracula,
      },
    }),
};

export default config;
