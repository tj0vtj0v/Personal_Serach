import type { Handle } from '@sveltejs/kit';

const BACKEND_URL = process.env.BACKEND_URL ?? 'http://localhost:8000';

export const handle: Handle = async ({ event, resolve }) => {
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
