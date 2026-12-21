declare global {
	namespace App {
		interface PageState {
			/** On a search result entry: the library address the search started from. */
			searchStartedFrom?: string;
		}
	}
}

export {};
