import { redirect, fail } from '@sveltejs/kit';
import type { Actions } from './$types';

export const actions: Actions = {
	default: async ({ request, fetch }) => {
		const data = await request.formData();
		const username = data.get('username');
		const password = data.get('password');

		const res = await fetch('/api/auth/login', {
			method: 'POST',
			headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
			body: new URLSearchParams({
				username: String(username),
				password: String(password)
			})
		});

		if (!res.ok) {
			return fail(401, { error: 'Invalid credentials' });
		}

		// FastAPI Set-Cookie header is forwarded to the browser automatically
		// through the SvelteKit response pipeline — no manual cookies.set() needed.
		redirect(302, '/');
	}
};
