import React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
import { clsx } from "clsx";
const styles = cva(
  "btn inline-flex items-center justify-center gap-2 rounded-xl font-semibold disabled:cursor-not-allowed",
  {
    variants: {
      variant: { default: "primary", outline: "outlineBtn", ghost: "ghost" },
    },
    defaultVariants: { variant: "default" },
  },
);
type Props = React.ButtonHTMLAttributes<HTMLButtonElement> &
  VariantProps<typeof styles> & { asChild?: boolean };
export const Button = React.forwardRef<HTMLButtonElement, Props>(
  ({ asChild, variant, className, ...props }, ref) => {
    const C = asChild ? Slot : "button";
    return (
      <C
        ref={ref}
        className={twMerge(clsx(styles({ variant }), className))}
        {...props}
      />
    );
  },
);
Button.displayName = "Button";
