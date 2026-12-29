export type FilterChoice = { label: string; active: boolean; onselect: () => void };

export type FilterOption = {
	/** Stable across languages and names, so a value named like the "All" entry stays apart. */
	key: string;
	label: string;
	checked: boolean;
	onselect: () => void;
};

/** A text field above the options that narrows them down. */
export type FilterMenuSearch = {
	label: string;
	placeholder: string;
	value: string;
	oninput: (value: string) => void;
};

export type FilterMenu = {
	label: string;
	/** The label on the phone, where the chips are narrower. */
	phoneLabel?: string;
	title: string;
	active: boolean;
	selection: 'single' | 'multiple';
	align?: 'start' | 'end';
	options: FilterOption[];
	search?: FilterMenuSearch;
	/** A quiet line under the options, for example when nothing matches or loading failed. */
	note?: string;
	onclose?: () => void;
};

/** The switch between opening and picking patterns. */
export type SelectMode = { active: boolean; ontoggle: () => void };

export type ViewMode = 'grid' | 'list';
