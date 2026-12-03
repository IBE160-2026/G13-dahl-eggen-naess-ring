// Buttons (DESIGN: Buttons). Primary, secondary, CTA and danger are pills with a 2px ink
// border; danger is the white pill with danger-red text (mockup `.btn.danger`, «Slett bruker»);
// ghost is underlined text. With `href` it renders a link (next/link), otherwise a button.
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
  Omit<ButtonHTMLAttributes<HTMLButtonElement>, "className" | "children"> & { href?: undefined };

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
  const { variant, block, className, children, type = "button", ...rest } = props;
  return (
    <button {...rest} type={type} className={buttonClassName(variant, block, className)}>
      {children}
    </button>
  );
}
