import type { LayoutServerLoad } from './$types';

export const load: LayoutServerLoad = async ({ locals }) => {
	return {
		user: locals.user
			? { username: locals.user.username, is_admin: locals.user.is_admin }
			: null,
	};
};
