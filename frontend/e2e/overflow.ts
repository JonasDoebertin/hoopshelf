import type { Page } from '@playwright/test';

/** The elements that reach past the right edge of the window, to name the culprit. */
export async function sidewaysOverflow(page: Page) {
	return page.evaluate(() => {
		const { scrollWidth, clientWidth } = document.documentElement;
		if (scrollWidth <= clientWidth) return null;
		const describe = (element: Element) => {
			const classes = [...element.classList].filter((name) => !name.startsWith('s-'));
			return [element.tagName.toLowerCase(), ...classes].join('.');
		};
		const culprits = [...document.body.querySelectorAll('*')]
			.filter((element) => element.getBoundingClientRect().right > clientWidth + 0.5)
			.filter(
				(element) =>
					!element.parentElement ||
					element.parentElement.getBoundingClientRect().right <= clientWidth + 0.5
			)
			.map((element) => `${describe(element)} ends at ${element.getBoundingClientRect().right}`);
		return { scrollWidth, clientWidth, culprits };
	});
}
