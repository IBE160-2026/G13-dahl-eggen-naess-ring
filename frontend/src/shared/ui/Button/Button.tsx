// Buttons (DESIGN: Buttons). Primary, secondary, CTA and danger are pills with a 2px ink
// border; danger is the white pill with danger-red text (mockup `.btn.danger`, «Slett bruker»);
// ghost is underlined text. With `href` it renders a link (next/link), otherwise a button.
// A button that is `saving` stays focusable and is `aria-disabled` with the progress cursor
// (UX-DR21): the caller shows «Lagrer …» and ignores clicks while it saves.
import Link from "next/link";
import type { ButtonHTMLAttributes, ComponentProps, ReactNode } from "react";
import styles from "./Button.module.css";

export type ButtonVariant = "primary" | "secondary" | "cta" | "danger" | "ghost";

type CommonProps = {
  variant?: ButtonVariant;
  /** Full width of its container. */
  block?: boolean;
  className?: string;
  children: ReactNode;
};

type LinkButtonProps = CommonProps &
  Omit<ComponentProps<typeof Link>, "className" | "children"> & { href: string };

type NativeButtonProps = CommonProps &
  Omit<ButtonHTMLAttributes<HTMLButtonElement>, "className" | "children"> & {
    href?: undefined;
    /** A request from this button is out: aria-disabled, with the progress cursor. */
    saving?: boolean;
  };

export type ButtonProps = LinkButtonProps | NativeButtonProps;

export function buttonClassName(
  variant: ButtonVariant = "secondary",
  block = false,
  extra?: string,
): string {
  return [styles.button, styles[variant], block ? styles.block : undefined, extra]
    .filter(Boolean)
    .join(" ");
}

export function Button(props: ButtonProps) {
  if (props.href !== undefined) {
    const { variant, block, className, children, ...rest } = props;
    return (
      <Link {...rest} className={buttonClassName(variant, block, className)}>
        {children}
      </Link>
    );
  }
  const { variant, block, className, children, type = "button", saving, ...rest } = props;
  const extra = saving ? [styles.saving, className].filter(Boolean).join(" ") : className;
  return (
    <button
      {...rest}
      {...(saving ? { "aria-disabled": "true" as const } : {})}
      type={type}
      className={buttonClassName(variant, block, extra)}
    >
      {children}
    </button>
  );
}
