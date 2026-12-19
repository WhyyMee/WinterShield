import * as D from "@radix-ui/react-dialog";
import { X } from "lucide-react";
export function Sheet({
  title,
  close,
  children,
  bottom = false,
}: {
  title: string;
  close: () => void;
  children: React.ReactNode;
  bottom?: boolean;
}) {
  return (
    <D.Root
      open
      onOpenChange={(open) => {
        if (!open) close();
      }}
    >
      <D.Portal>
        <D.Overlay className="veil" />
        <D.Content
          aria-describedby={undefined}
          className={"drawer " + (bottom ? "bottom" : "")}
        >
          <div className="row spread mb-5">
            <D.Title>{title}</D.Title>
            <D.Close className="icon" aria-label="Close panel">
              <X />
            </D.Close>
          </div>
          {children}
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
