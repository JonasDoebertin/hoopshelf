import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

const WCAG_AA_TEXT = 4.5;
const WCAG_AA_NON_TEXT = 3;

const tokens = new Map(
	[
		...readFileSync(new URL('./tokens.css', import.meta.url), 'utf8').matchAll(
			/--([\w-]+):\s*(#[0-9a-f]{6})\s*;/gi
		)
	].map(([, name, value]) => [name, value])
);

/** Text colors and the backgrounds they are set on, as the screens use them. */
const TEXT_PAIRS: [text: string, background: string][] = [
	['text', 'bg'],
	['text', 'surface'],
	['text', 'surface-sunken'],
	['text-muted', 'bg'],
	['text-muted', 'surface'],
	['text-muted', 'surface-sunken'],
	['text-inverse', 'accent'],
	['text-inverse', 'danger'],
	['accent-ink', 'accent-soft'],
	['secondary-ink', 'secondary'],
	// `success` reaches only 4.4:1 on its soft background, so text there takes the darker green.
	['accent-ink', 'success-soft'],
	['warning', 'warning-soft'],
	['danger', 'danger-soft'],
	['info', 'info-soft']
];

/** Boundaries that identify a control, and the backgrounds the control sits on. */
const BOUNDARY_PAIRS: [boundary: string, background: string][] = [
	['border-input', 'bg'],
	['border-input', 'surface'],
	['border-input', 'surface-sunken']
];

function channel(value: number) {
	const share = value / 255;
	return share <= 0.04045 ? share / 12.92 : ((share + 0.055) / 1.055) ** 2.4;
}

function luminance(hex: string) {
	const [red, green, blue] = [1, 3, 5].map((start) =>
		channel(parseInt(hex.slice(start, start + 2), 16))
	);
	return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
}

function contrast(text: string, background: string) {
	const [lighter, darker] = [luminance(text), luminance(background)].sort((a, b) => b - a);
	return (lighter + 0.05) / (darker + 0.05);
}

function token(name: string) {
	const value = tokens.get(name);
	if (!value) throw new Error(`tokens.css has no color --${name}`);
	return value;
}

describe('text contrast of the design tokens', () => {
	it('computes the WCAG ratio', () => {
		expect(contrast('#000000', '#ffffff')).toBeCloseTo(21);
		expect(contrast('#777777', '#ffffff')).toBeCloseTo(4.48, 2);
	});

	it.each(TEXT_PAIRS)('%s on %s reaches AA', (text, background) => {
		expect(contrast(token(text), token(background))).toBeGreaterThanOrEqual(WCAG_AA_TEXT);
	});
});

describe('control boundary contrast of the design tokens', () => {
	it.each(BOUNDARY_PAIRS)('%s on %s reaches 3:1', (boundary, background) => {
		expect(contrast(token(boundary), token(background))).toBeGreaterThanOrEqual(WCAG_AA_NON_TEXT);
	});
});
