export type FilterChoice = { label: string; active: boolean; onselect: () => void };

export type FilterOption = { label: string; checked: boolean; onselect: () => void };

export type FilterMenu = {
	label: string;
	/** The label on the phone, where the chips are narrower. */
	phoneLabel?: string;
	title: string;
	active: boolean;
	selection: 'single' | 'multiple';
	align?: 'start' | 'end';
	options: FilterOption[];
};

export type ViewMode = 'grid' | 'list';
