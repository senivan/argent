import { dev } from '$app/environment';
import { error } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = () => {
  if (!dev) error(404, 'Page not found.');
  return {
    records: [
      {
        id: 'EX-001',
        name: 'Film pack',
        location: 'TRAY-A / 01',
        quantity: '5',
        status: 'Available',
      },
      {
        id: 'EX-002',
        name: 'Archival sleeves',
        location: 'CABINET-01',
        quantity: '25',
        status: 'Available',
      },
      {
        id: 'EX-003',
        name: 'Film canister',
        location: 'TRAY-A / 03',
        quantity: null,
        status: 'On hold',
      },
    ],
    slots: [
      { code: 'TRAY-A / 01', state: 'Available' },
      { code: 'TRAY-A / 02', state: 'Available' },
      { code: 'TRAY-A / 03', state: 'Occupied', reference: 'EX-003' },
      { code: 'TRAY-A / 04', state: 'Unavailable' },
    ] as const,
  };
};
