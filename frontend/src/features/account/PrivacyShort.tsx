// «Dette lagrer vi»: the short player information above the sign-up button (NFR-3, UX-DR36),
// from the same source as /personvern.
import Link from "next/link";
import { PRIVACY_ITEMS } from "./privacy";
import styles from "./AccountForm.module.css";

export function PrivacyShort() {
  return (
    <section className={styles.infoBox} aria-labelledby="privacy-short-heading">
      <h2 id="privacy-short-heading" className={styles.infoHeading}>
        Dette lagrer vi
      </h2>
      <ul className={styles.infoList}>
        {PRIVACY_ITEMS.map((item) => (
          <li key={item.title}>{item.short}</li>
        ))}
      </ul>
      <p>
        <Link href="/personvern">Les hele personvernet</Link>
      </p>
    </section>
  );
}
