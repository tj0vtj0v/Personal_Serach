declare global {
	namespace App {
		interface Locals {
			user: { authenticated: boolean; username: string; is_admin: boolean } | null;
		}
		interface PageData {}
		interface ActionData {
			error?: string;
		}
	}
}
export {};
