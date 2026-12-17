// Adapted from shadcn/ui (MIT, https://github.com/shadcn-ui/ui, apps/v4/registry/new-york-v4/ui/skeleton.tsx).
// See frontend/THIRD_PARTY_NOTICES.md. Import paths changed for this project.
import { cn } from "@/lib/utils"

function Skeleton({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="skeleton"
      className={cn("animate-pulse rounded-md bg-accent", className)}
      {...props}
    />
  )
}

export { Skeleton }
