import styles from './SlashItem.module.css';
// SlashItem: a row in the "/" slash-command autocomplete popup.

interface SlashItemProps {
  id?: string;
  cmd: string;
  desc: string;
  active: boolean;
  onPick: () => void;
}

export function SlashItem({ id, cmd, desc, active, onPick }: SlashItemProps) {
  return (
    <button
      id={id}
      type="button"
      role="option"
      aria-selected={active}
      tabIndex={-1}
      className={['hachi-slash-item', styles.item].filter(Boolean).join(' ')}
      onMouseDown={(event) => event.preventDefault()}
      onClick={onPick}
    >
      <span className={styles.command}>{cmd}</span>
      <span className={styles.description}>{desc}</span>
    </button>
  );
}
