import { redirect } from '@sveltejs/kit';
import type { RequestHandler } from './$types';
export const POST: RequestHandler = async ({ cookies }) => {
  cookies.delete('argent_media', { path: '/photography' });
  redirect(303, '/photography/login');
};
