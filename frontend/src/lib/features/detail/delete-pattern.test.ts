import { beforeEach, describe, expect, it, vi } from 'vitest';
import { deletePattern } from '#lib/api/editing.js';
import { ApiFailure } from '#lib/api/failure.js';
import { deletePatternAndLeave } from './delete-pattern.js';
import { leavePage } from './page-behind.svelte.js';

vi.mock('$app/paths', () => ({ resolve: (path: string) => path }));
vi.mock('$app/state', () => ({ page: { state: {} } }));
vi.mock('#lib/api/editing.js', () => ({ deletePattern: vi.fn() }));
vi.mock('./page-behind.svelte.js', () => ({ leavePage: vi.fn(() => Promise.resolve()) }));
const { showToast, forgetPattern } = vi.hoisted(() => ({
	showToast: vi.fn(),
	forgetPattern: vi.fn()
}));
vi.mock('#lib/stores/toasts.svelte.js', () => ({ toasts: { show: showToast } }));
vi.mock('#lib/stores/upload.svelte.js', () => ({ upload: { forgetPattern } }));

describe('deletePatternAndLeave', () => {
	beforeEach(() => {
		vi.clearAllMocks();
	});

	it('leaves the page after the pattern is deleted', async () => {
		vi.mocked(deletePattern).mockResolvedValue();

		expect(await deletePatternAndLeave(7)).toBe(true);

		expect(forgetPattern).toHaveBeenCalledWith(7);
		expect(leavePage).toHaveBeenCalledOnce();
		expect(showToast).not.toHaveBeenCalled();
	});

	it('counts a pattern the server no longer knows as gone', async () => {
		vi.mocked(deletePattern).mockRejectedValue(new ApiFailure(undefined, 404));

		expect(await deletePatternAndLeave(7)).toBe(true);

		expect(forgetPattern).toHaveBeenCalledWith(7);
		expect(leavePage).toHaveBeenCalledOnce();
		expect(showToast).not.toHaveBeenCalled();
	});

	it('stays on the page with a toast when the delete fails otherwise', async () => {
		vi.mocked(deletePattern).mockRejectedValue(new ApiFailure(undefined, 500));

		expect(await deletePatternAndLeave(7)).toBe(false);

		expect(showToast).toHaveBeenCalledWith(expect.any(String), { tone: 'danger' });
		expect(forgetPattern).not.toHaveBeenCalled();
		expect(leavePage).not.toHaveBeenCalled();
	});
});
