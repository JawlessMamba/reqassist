"use client";

import { useQueryClient } from "@tanstack/react-query";
import { FolderKanban, LogOut, Menu as MenuIcon, PanelLeftClose, PanelLeftOpen, Settings } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Dialog as D } from "radix-ui";
import * as React from "react";

import { Logo } from "@/components/logo";
import { Tooltip } from "@/components/ui/misc";
import { useMe } from "@/lib/api/hooks";
import { supabaseBrowser } from "@/lib/supabase/client";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/projects", label: "Projects", icon: FolderKanban },
  { href: "/settings", label: "Settings", icon: Settings },
];

function useSignOut() {
  const router = useRouter();
  const qc = useQueryClient();
  return async () => {
    await supabaseBrowser().auth.signOut();
    qc.clear();
    router.replace("/login");
    router.refresh();
  };
}

interface NavProps {
  collapsed: boolean;
  onNavigate?: () => void;
}

/** Reads the URL, so it sits in its own Suspense boundary (Cache Components prerenders the rest). */
function ActiveNavLinks(props: NavProps) {
  return <NavLinks {...props} pathname={usePathname()} />;
}

function NavLinks({ collapsed, onNavigate, pathname }: NavProps & { pathname: string }) {
  return (
    <>
      {NAV.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        const link = (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex h-9 items-center gap-3 rounded-sm px-2.5 text-body font-medium transition-colors duration-150",
              active ? "bg-surface-3 text-fg" : "text-fg-secondary hover:bg-surface-2 hover:text-fg",
              collapsed && "justify-center px-0",
            )}
          >
            <item.icon className="size-4 shrink-0" aria-hidden="true" />
            {collapsed ? <span className="sr-only">{item.label}</span> : item.label}
          </Link>
        );
        return collapsed ? (
          <Tooltip key={item.href} content={item.label}>
            {link}
          </Tooltip>
        ) : (
          link
        );
      })}
    </>
  );
}

function SidebarBody({ collapsed, onNavigate }: NavProps) {
  const me = useMe();
  const signOut = useSignOut();
  const usage = me.data?.usage;

  return (
    <div className="flex h-full flex-col">
      <div
        className={cn(
          "flex h-topbar shrink-0 items-center border-b border-line",
          collapsed ? "justify-center" : "px-4",
        )}
      >
        <Logo href="/projects" collapsed={collapsed} />
      </div>
      <nav className="flex flex-1 flex-col gap-1 p-2" aria-label="App">
        <React.Suspense fallback={<NavLinks collapsed={collapsed} onNavigate={onNavigate} pathname="" />}>
          <ActiveNavLinks collapsed={collapsed} onNavigate={onNavigate} />
        </React.Suspense>
      </nav>
      <div className="flex flex-col gap-3 border-t border-line p-3">
        {usage && !collapsed && (
          <div className="flex flex-col gap-1.5 px-1" aria-label="AI usage today">
            <div className="flex justify-between text-caption text-fg-secondary">
              <span>Analyses today</span>
              <span className="font-mono">
                {usage.analyses} / {usage.analyses_limit}
              </span>
            </div>
            <div className="h-1 overflow-hidden rounded-full bg-surface-3">
              <div
                className={cn(
                  "h-full rounded-full",
                  usage.analyses >= usage.analyses_limit ? "bg-danger" : "bg-accent",
                )}
                style={{ width: `${Math.min(100, (usage.analyses / Math.max(1, usage.analyses_limit)) * 100)}%` }}
              />
            </div>
          </div>
        )}
        <div className={cn("flex items-center gap-2", collapsed && "justify-center")}>
          {!collapsed && (
            <div className="min-w-0 flex-1 px-1">
              <p className="truncate text-small text-fg">{me.data?.user.full_name || me.data?.user.email || " "}</p>
              <p className="truncate text-caption text-fg-muted">{me.data?.org.name ?? " "}</p>
            </div>
          )}
          <Tooltip content="Sign out">
            <button
              type="button"
              onClick={signOut}
              className="rounded-sm p-2 text-fg-muted hover:bg-surface-2 hover:text-fg"
              aria-label="Sign out"
            >
              <LogOut className="size-4" />
            </button>
          </Tooltip>
        </div>
      </div>
    </div>
  );
}

// The collapsed preference lives in localStorage; read it as an external store (no hydration mismatch).
const COLLAPSED_KEY = "sidebar-collapsed";
const listeners = new Set<() => void>();
function subscribeCollapsed(cb: () => void) {
  listeners.add(cb);
  window.addEventListener("storage", cb);
  return () => {
    listeners.delete(cb);
    window.removeEventListener("storage", cb);
  };
}
function setCollapsedPref(v: boolean) {
  window.localStorage.setItem(COLLAPSED_KEY, v ? "1" : "0");
  listeners.forEach((cb) => cb());
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const collapsed = React.useSyncExternalStore(
    subscribeCollapsed,
    () => window.localStorage.getItem(COLLAPSED_KEY) === "1",
    () => false,
  );
  const [mobileOpen, setMobileOpen] = React.useState(false);
  const toggle = () => setCollapsedPref(!collapsed);

  return (
    <div className="flex min-h-screen">
      <aside
        className={cn(
          "sticky top-0 hidden h-screen shrink-0 border-r border-line bg-surface-1 transition-[width] duration-200 ease-soft md:block",
          collapsed ? "w-sidebar-collapsed" : "w-sidebar",
        )}
      >
        <SidebarBody collapsed={collapsed} />
      </aside>

      <D.Root open={mobileOpen} onOpenChange={setMobileOpen}>
        <D.Portal>
          <D.Overlay className="fixed inset-0 z-40 bg-bg/70 data-[state=open]:animate-fade md:hidden" />
          <D.Content className="fixed inset-y-0 left-0 z-50 w-sidebar border-r border-line bg-surface-1 shadow-pop data-[state=open]:animate-fade md:hidden">
            <D.Title className="sr-only">Navigation</D.Title>
            <D.Description className="sr-only">App navigation</D.Description>
            <SidebarBody collapsed={false} onNavigate={() => setMobileOpen(false)} />
          </D.Content>
        </D.Portal>
      </D.Root>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-topbar shrink-0 items-center gap-2 border-b border-line bg-bg/85 px-3 backdrop-blur md:px-4">
          <button
            type="button"
            className="rounded-sm p-2 text-fg-secondary hover:bg-surface-2 hover:text-fg md:hidden"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation"
          >
            <MenuIcon className="size-4" />
          </button>
          <button
            type="button"
            className="hidden rounded-sm p-2 text-fg-secondary hover:bg-surface-2 hover:text-fg md:inline-flex"
            onClick={toggle}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
          </button>
          <div className="flex-1" />
        </header>
        <main className="mx-auto w-full max-w-content flex-1 px-4 py-6 md:px-8 md:py-8">{children}</main>
      </div>
    </div>
  );
}
