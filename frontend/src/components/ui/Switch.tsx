import { useId } from 'react';
import styles from './Switch.module.css';

export interface SwitchProps {
  checked: boolean;
  onChange: (v: boolean) => void;
  label?: string;
  /** Accessible name when no visible label is provided. */
  ariaLabel?: string;
  disabled?: boolean;
  /** id for the input, so a label elsewhere on the row can point at it with htmlFor. */
  id?: string;
}

export function Switch({
  checked,
  onChange,
  label,
  ariaLabel,
  disabled = false,
  id: idProp,
}: SwitchProps) {
  const generatedId = useId();
  const id = idProp ?? generatedId;

  return (
    <label htmlFor={id} className={disabled ? `${styles.wrap} ${styles.disabled}` : styles.wrap}>
      <input
        id={id}
        type="checkbox"
        role="switch"
        className={styles.input}
        checked={checked}
        onChange={(e) => !disabled && onChange(e.target.checked)}
        disabled={disabled}
        aria-label={!label ? ariaLabel : undefined}
      />
      <span className={styles.hitArea} aria-hidden="true">
        <span className={styles.track}>
          <span className={styles.thumb} />
        </span>
      </span>
      {label && <span className={styles.label}>{label}</span>}
    </label>
  );
}
