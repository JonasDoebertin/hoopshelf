declare global {
	namespace App {
		interface PageState {
			/** On a search result entry: the library address the search started from. */
			searchStartedFrom?: string;
			/** On a pattern page entry: the entry before it is a library view. */
			libraryBehind?: boolean;
			/** On a pattern's edit page entry: the entry before it is that pattern's page. */
			patternBehind?: boolean;
		}
	}
}

export {};
