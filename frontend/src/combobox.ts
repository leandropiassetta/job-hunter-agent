// Keyboard behaviour of the list combobox (WAI-ARIA combobox pattern with a
// listbox and aria-activedescendant). Pure so it can be tested without a DOM.
export interface ComboboxState {
  open: boolean;
  active: number;
}

export type ComboboxAction = ComboboxState & { select?: number; passThrough?: boolean };

/** The next state for a key, or null when the key belongs to the text input. */
export function comboboxKey(state: ComboboxState, key: string, count: number): ComboboxAction | null {
  switch (key) {
    case "ArrowDown":
      if (count === 0) return { open: true, active: -1 };
      return { open: true, active: state.open ? (state.active + 1) % count : 0 };
    case "ArrowUp":
      if (count === 0) return { open: true, active: -1 };
      return { open: true, active: state.open && state.active > 0 ? state.active - 1 : count - 1 };
    case "Enter":
      if (!state.open || state.active < 0 || state.active >= count) return null;
      return { open: false, active: -1, select: state.active };
    case "Escape":
      return { open: false, active: -1 };
    case "Tab":
      return { open: false, active: -1, passThrough: true };
    default:
      return null;
  }
}
