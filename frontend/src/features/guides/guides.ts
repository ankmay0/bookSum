import type { ComponentType } from 'react';

interface Guide {
  path: string;
  name: string;
  load: () => Promise<ComponentType>;
}

export const guides: Guide[] = [
  {
    path: '/how-it-works',
    name: 'How it works',
    load: async () => (await import('./HowItWorksPage')).HowItWorksPage,
  },
  {
    path: '/architecture',
    name: 'Architecture',
    load: async () => (await import('./ArchitecturePage')).ArchitecturePage,
  },
  {
    path: '/data-flow',
    name: 'Data flow',
    load: async () => (await import('./DataFlowPage')).DataFlowPage,
  },
  {
    path: '/data-models',
    name: 'Data models',
    load: async () => (await import('./DataModelsPage')).DataModelsPage,
  },
  { path: '/api', name: 'API', load: async () => (await import('./ApiPage')).ApiPage },
];
