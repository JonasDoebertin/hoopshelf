import { describe, expect, it } from 'vitest';
import { downloadFileName } from './download-name.js';

describe('downloadFileName', () => {
	it.each([
		['Autumn Leaves Set', 'Autumn-Leaves-Set_EXP.zip'],
		['Herbstblätter – Autumn Leaves Set', 'Herbstblätter-Autumn-Leaves-Set_EXP.zip'],
		['  ', 'Pattern_EXP.zip'],
		['HB_eiche_100', 'HB-eiche-100_EXP.zip'],
		['Ünïcödé 2026!', 'Ünïcödé-2026_EXP.zip'],
		['Herbstbla\u0308tter A\u0308pfel', 'Herbstblätter-Äpfel_EXP.zip']
	])('names the archive of “%s” like the server does', (title, expected) => {
		expect(downloadFileName(title, 'EXP')).toBe(expected);
	});
});
