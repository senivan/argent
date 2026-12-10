import { env } from '$env/dynamic/private';
import { timingSafeEqual } from 'node:crypto';
import { fail, redirect } from '@sveltejs/kit';
import { mediaSession } from '$lib/server/media';
import type { Actions } from './$types';
export const actions: Actions = {
  default: async ({ request, cookies, url }) => {
    const form = await request.formData();
    const password = String(form.get('password') ?? '');
    const configured = env.ARGENT_MEDIA_PASSWORD ?? '';
    if (
      !configured ||
      !env.ARGENT_MEDIA_TOKEN ||
      Buffer.byteLength(password) !== Buffer.byteLength(configured) ||
      !timingSafeEqual(Buffer.from(password), Buffer.from(configured))
    )
      return fail(401, {
        error:
          'Media access denied. Check the operator password or server configuration.',
      });
    const timestamp = String(Date.now());
    cookies.set('argent_media', timestamp + '.' + mediaSession(timestamp), {
      path: '/photography',
      httpOnly: true,
      sameSite: 'strict',
      secure: url.protocol === 'https:',
      maxAge: 8 * 60 * 60,
    });
    redirect(303, '/photography');
  },
};
