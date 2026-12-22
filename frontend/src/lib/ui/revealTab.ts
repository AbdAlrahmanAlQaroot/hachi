/** Reveal a selected tab in a scrolling strip without moving keyboard focus. */
export function revealTab(tab: HTMLButtonElement | null): void {
  tab?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
}
