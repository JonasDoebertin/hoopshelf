import AxeBuilder from '@axe-core/playwright';
import type { Locator, Page, TestInfo } from '@playwright/test';
import { expect } from './fixtures';

const WCAG_AA = ['wcag2a', 'wcag2aa'];
const MIN_TARGET_PX = 44;

/** Scans the page against WCAG 2 A and AA and names every violation with the elements it hits. */
export async function expectNoAxeViolations(page: Page, screen: string) {
	const { violations } = await new AxeBuilder({ page }).withTags(WCAG_AA).analyze();
	const findings = violations.map(
		(violation) =>
			`${violation.id} (${violation.impact}): ${violation.help} at ${violation.nodes
				.map((node) => node.target.join(' '))
				.join(', ')}`
	);
	expect.soft(findings, `${screen} has no WCAG A or AA violations`).toEqual([]);
}

/** A sheet that is still sliding in has its lowest buttons outside the screen. */
async function animationsFinished(page: Page) {
	await page.evaluate(async () => {
		const ending = document
			.getAnimations()
			.filter((animation) => Number.isFinite(animation.effect?.getComputedTiming().endTime));
		await Promise.allSettled(ending.map((animation) => animation.finished));
	});
}

/**
 * Every visible button, link and form control whose hit area is smaller than 44 by 44 px,
 * measured by hit testing around its center so that enlarged hit areas count. Links inside
 * running text are exempt. While a modal is open only the modal is measured.
 */
export async function smallTargets(page: Page, overlay?: Locator) {
	await animationsFinished(page);
	const root = overlay ?? page.locator('body');
	return root.evaluate((container, minimum) => {
		const CONTROLS = [
			'a[href]',
			'button',
			'input:not([type="hidden"])',
			'select',
			'textarea',
			'summary',
			'[role="button"]',
			'[role="link"]',
			'[role="tab"]',
			'[role="switch"]',
			'[role="checkbox"]',
			'[role="radio"]',
			'[role="option"]',
			'[role="menuitem"]',
			'[role="menuitemradio"]'
		].join(',');
		const reach = minimum / 2 - 1;
		const scope = document.querySelector('dialog:modal') ?? container;

		const isInRunningText = (element: Element) => {
			const paragraph = element.closest('p');
			return (
				element.tagName === 'A' &&
				paragraph !== null &&
				(paragraph.textContent ?? '').trim() !== (element.textContent ?? '').trim()
			);
		};
		const hitTarget = (control: Element): Element => {
			const rect = control.getBoundingClientRect();
			const tiny = rect.width <= 2 || rect.height <= 2;
			const label = (control as HTMLInputElement).labels?.[0];
			return tiny && label ? label : control;
		};
		const describe = (element: Element) => {
			const name =
				element.getAttribute('aria-label') ??
				(element as HTMLInputElement).labels?.[0]?.textContent ??
				element.textContent ??
				'';
			return `${element.tagName.toLowerCase()} “${name.trim().replace(/\s+/g, ' ').slice(0, 40)}”`;
		};

		const findings: string[] = [];
		for (const control of scope.querySelectorAll(CONTROLS)) {
			if (!(control instanceof HTMLElement)) continue;
			if (!control.checkVisibility({ visibilityProperty: true, opacityProperty: true })) continue;
			if (control.closest('[inert], [aria-hidden="true"]') || isInRunningText(control)) continue;
			const target = hitTarget(control);
			if (target === control && control.getBoundingClientRect().width <= 2) continue;
			target.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' });
			const { left, top, width, height } = target.getBoundingClientRect();
			const x = left + width / 2;
			const y = top + height / 2;
			const probes = [
				[x - reach, y],
				[x + reach, y],
				[x, y - reach],
				[x, y + reach]
			];
			const labels = [...((control as HTMLInputElement).labels ?? [])];
			const reaches = (hit: Element | null) =>
				hit !== null && [target, ...labels].some((area) => area.contains(hit));
			const missed = probes.filter(([px, py]) => !reaches(document.elementFromPoint(px, py)));
			if (missed.length > 0) {
				findings.push(`${describe(control)} measures ${Math.round(width)}×${Math.round(height)}`);
			}
		}
		return [...new Set(findings)];
	}, MIN_TARGET_PX);
}

async function expectTouchTargets(
	page: Page,
	testInfo: TestInfo,
	screen: string,
	overlay?: Locator
) {
	if (testInfo.project.name === 'laptop') return;
	expect
		.soft(await smallTargets(page, overlay), `${screen} has touch targets of 44 px`)
		.toEqual([]);
}

/** Scans the page; with an open overlay only the overlay is measured for touch targets. */
export async function checkScreen(
	page: Page,
	testInfo: TestInfo,
	screen: string,
	overlay?: Locator
) {
	await expectNoAxeViolations(page, screen);
	await expectTouchTargets(page, testInfo, screen, overlay);
}
