import { sequence } from '@sveltejs/kit/hooks';
import { redirect } from '@sveltejs/kit';
import type { Handle } from '@sveltejs/kit';

const BACKEND_URL = process.env.BACKEND_URL ?? 'http://localhost:8000';
const PUBLIC_ROUTES = ['/login', '/api/auth/'];

const authHandle: Handle = async ({ event, resolve }) => {
	const token = event.cookies.get('access_token');
	const isPublic = PUBLIC_ROUTES.some((r) => event.url.pathname.startsWith(r));

	if (!token && !isPublic) {
		redirect(302, '/login');
	}

	if (token) {
		try {
			const meRes = await fetch(`${BACKEND_URL}/api/auth/me`, {
				headers: { Cookie: `access_token=${token}` },
			});
			if (meRes.ok) {
				const me = await meRes.json() as { username: string; is_admin: boolean };
				event.locals.user = { authenticated: true, username: me.username, is_admin: me.is_admin };
			} else {
				event.locals.user = null;
			}
		} catch {
			event.locals.user = null;
		}
	} else {
		event.locals.user = null;
	}
	return resolve(event);
};

const apiProxyHandle: Handle = async ({ event, resolve }) => {
	if (event.url.pathname.startsWith('/api/')) {
		const target = `${BACKEND_URL}${event.url.pathname}${event.url.search}`;
		return fetch(target, {
			method: event.request.method,
			headers: event.request.headers,
			body: event.request.body,
			// @ts-expect-error - duplex required for streaming bodies in Node
			duplex: 'half'
		});
	}
	return resolve(event);
};

export const handle = sequence(authHandle, apiProxyHandle);
