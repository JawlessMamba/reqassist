import Link from "next/link";

import { cn } from "@/lib/utils";

export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={cn("size-6", className)} aria-hidden="true">
      <rect x="1" y="1" width="22" height="22" rx="6" className="fill-accent" />
      <path d="M7 8h10M7 12h7M7 16h4" className="stroke-accent-fg" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export function Logo({ href = "/", collapsed = false }: { href?: string; collapsed?: boolean }) {
  return (
    <Link href={href} className="flex items-center gap-2 rounded-sm text-body font-semibold text-fg">
      <LogoMark />
      {!collapsed && <span>ReqAssist</span>}
    </Link>
  );
}
