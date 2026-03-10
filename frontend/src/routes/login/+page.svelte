<script lang="ts">
	import type { ActionData } from './$types';
	let { form }: { form: ActionData } = $props();
</script>

<main class="min-h-screen flex items-center justify-center bg-gray-50">
	<form method="POST" class="bg-white p-8 rounded-lg shadow-md w-full max-w-sm space-y-4">
		<h1 class="text-2xl font-semibold text-gray-800">PersonalSearch</h1>
		{#if form?.error}
			<p class="text-red-600 text-sm">{form.error}</p>
		{/if}
		<div>
			<label for="username" class="block text-sm font-medium text-gray-700">Username</label>
			<input id="username" name="username" type="text" required autocomplete="username"
				class="mt-1 block w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
		</div>
		<div>
			<label for="password" class="block text-sm font-medium text-gray-700">Password</label>
			<input id="password" name="password" type="password" required autocomplete="current-password"
				class="mt-1 block w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
		</div>
		<button type="submit"
			class="w-full bg-blue-600 text-white py-2 px-4 rounded-md text-sm font-medium hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500">
			Log In
		</button>
	</form>
</main>
