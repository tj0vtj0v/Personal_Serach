import { render, screen } from '@testing-library/svelte';
import { describe, it, expect } from 'vitest';
import LoginPage from '../../routes/login/+page.svelte';

describe('LoginPage', () => {
	it('renders username input, password input, and submit button', () => {
		render(LoginPage, { props: { data: {}, form: null } });
		expect(screen.getByLabelText(/username/i)).toBeInTheDocument();
		expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
		expect(screen.getByRole('button', { name: /log in/i })).toBeInTheDocument();
	});

	it('displays error message when form has error', () => {
		render(LoginPage, { props: { data: {}, form: { error: 'Invalid credentials' } } });
		expect(screen.getByText('Invalid credentials')).toBeInTheDocument();
	});
});
