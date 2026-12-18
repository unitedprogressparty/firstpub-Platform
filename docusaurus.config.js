// @ts-check
// `@type` JSDoc annotations allow editor autocompletion and type checking
// (when paired with `@ts-check`).
// There are various equivalent ways to declare your Docusaurus config.
// See: https://docusaurus.io/docs/api/docusaurus-config

import {themes as prismThemes} from 'prism-react-renderer';

// This runs in Node.js - Don't use client-side code here (browser APIs, JSX...)

const partyHome = 'https://unitedprogressparty.com/';

/** @type {import('@docusaurus/types').Config} */
const config = {
  title: 'United Progress Party',
  tagline: 'A public home for participation, policy, and practical progress.',
  favicon: 'img/favicon.ico',

  url: 'https://unitedprogressparty.github.io',
  baseUrl: '/firstpub-Platform/',

  organizationName: 'unitedprogressparty',
  projectName: 'firstpub-Platform',

  onBrokenLinks: 'throw',
  onBrokenMarkdownLinks: 'warn',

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
          editUrl:
            'https://github.com/unitedprogressparty/firstpub-Platform/tree/main/',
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
      image: 'img/docusaurus-social-card.jpg',
      navbar: {
        title: 'United Progress Party',
        items: [
          {
            type: 'docSidebar',
            sidebarId: 'tutorialSidebar',
            position: 'left',
            label: 'Platform',
          },
          {
            type: 'dropdown',
            label: 'Manifesto',
            position: 'left',
            items: [
              {
                to: '/docs/Big Changes',
                label: 'Big Changes',
              },
              {
                to: '/docs/The Wonders We Have Made',
                label: 'The Wonders We Have Made',
              },
              {
                to: '/docs/Vision For Progress',
                label: 'Vision',
              },
              {
                to: '/docs/Preface End facism/How to win',
                label: 'How to Win',
              },
            ],
          },
          {
            type: 'dropdown',
            label: 'Government',
            position: 'left',
            items: [
              {
                to: '/docs/Departments',
                label: 'Cabinet Departments',
              },
              {
                to: '/docs/Agencies/Independent Agencies',
                label: 'Independent Agencies',
              },
              {
                to: '/docs/Branches',
                label: 'Implementation Matrix',
              },
              {
                to: '/docs/Endorsements/State By State',
                label: 'States & Territories',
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
                href: 'https://unitedprogressparty.github.io/firstpub-Platform/explorer/',
                label: 'Live Damage Explorer',
              },
              {
                to: '/docs/Preface End facism/keep track/by_agency',
                label: 'By Agency',
              },
              {
                to: '/docs/Preface End facism/Executive Orders',
                label: 'By Executive Order',
              },
              {
                to: '/docs/Preface End facism/keep track/tarrifs',
                label: 'By Topic: Tariffs & Trade',
              },
              {
                to: '/docs/Officials',
                label: 'By Official',
              },
              {
                to: '/docs/Preface End facism/keep track/chronological_timeline',
                label: 'By Date (Timeline)',
              },
              {
                to: '/docs/Preface End facism/keep track/by_solution',
                label: 'By Solution & Reversal',
              },
              {
                to: '/docs/Preface End facism/keep track/project_2025',
                label: 'Project 2025 Tracker',
              },
            ],
          },
          {
            href: partyHome,
            label: 'Party home',
            position: 'right',
          },
          {
            href: 'https://github.com/unitedprogressparty/firstpub-Platform',
            label: 'GitHub',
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
                label: 'Big Changes',
                to: '/docs/Big Changes',
              },
              {
                label: 'Vision',
                to: '/docs/Vision For Progress',
              },
              {
                label: 'How to win',
                to: '/docs/Preface End facism/How to win',
              },
              {
                label: 'Vision for the Future',
                to: '/docs/Big Changes',
              },
            ],
          },
          {
            title: 'The party',
            items: [
              {
                label: 'unitedprogressparty.com',
                href: partyHome,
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
