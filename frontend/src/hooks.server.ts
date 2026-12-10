import { redirect, type Handle } from '@sveltejs/kit';
import { mediaAuthenticated } from '$lib/server/media';
export const handle: Handle = async ({ event, resolve }) => {
  if (
    event.url.pathname.startsWith('/photography') &&
    event.url.pathname !== '/photography/login' &&
    !mediaAuthenticated(event.cookies.get('argent_media'))
  ) {
    redirect(303, '/photography/login');
  }
  return resolve(event);
};
