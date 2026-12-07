// The account row (DESIGN «Account row», `components.account-row`; mockup `.acc`; Story
// 3.1): a 40px paper icon tile, the title with a sub line under it, and the amount at the
// right. It is a list item: the caller owns the list. Every text and amount comes from the
// engine.
import { Icon, type IconName } from "../Icon/Icon";
import styles from "./AccountRow.module.css";

type AccountRowProps = {
  icon: IconName;
  title: string;
  sub?: string | null;
  /** The engine's formatted amount («5 048 kr»). */
  amount: string;
};

export function AccountRow({ icon, title, sub, amount }: AccountRowProps) {
  return (
    <li className={styles.row}>
      <span className={styles.icon}>
        <Icon name={icon} />
      </span>
      <span className={styles.text}>
        <span className={styles.title}>{title}</span>
        {sub && <span className={styles.sub}>{sub}</span>}
      </span>
      <span className={styles.amount}>{amount}</span>
    </li>
  );
}

/** The list the rows sit in, with the hairline dividers. */
export const accountListClass = styles.list;
