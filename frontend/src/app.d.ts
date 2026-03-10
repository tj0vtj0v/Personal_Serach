declare global {
	namespace App {
		interface Locals {
			user: { authenticated: boolean } | null;
		}
		interface PageData {}
		interface ActionData {
			error?: string;
		}
	}
}
export {};
