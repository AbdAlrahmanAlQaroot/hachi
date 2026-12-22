import styles from './SkipLink.module.css';

export interface SkipLinkProps {
  /** id of the element that holds the page content. It must be focusable. */
  targetId: string;
}

/** Lets a keyboard user jump past the sidebar's links to the page content. */
export function SkipLink({ targetId }: SkipLinkProps) {
  return (
    <a
      href={`#${targetId}`}
      className={styles.link}
      onClick={(e) => {
        // Move focus without writing the hash into the address bar.
        e.preventDefault();
        document.getElementById(targetId)?.focus();
      }}
    >
      Skip to content
    </a>
  );
}
