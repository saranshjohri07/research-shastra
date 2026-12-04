"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Library,
  MessageSquareText,
  Activity,
  StickyNote,
  FolderArchive,
  History,
  Settings,
  Sparkles,
  Info,
  CheckCircle2,
  AlertCircle,
} from "lucide-react";
import { cn } from "@/lib/utils";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  isImplemented: boolean;
  milestone?: string;
}

const navItems: NavItem[] = [
  {
    label: "Dashboard",
    href: "/",
    icon: LayoutDashboard,
    isImplemented: true,
  },
  {
    label: "Paper Library",
    href: "/library",
    icon: Library,
    isImplemented: true,
  },
  {
    label: "Research Chat",
    href: "/research",
    icon: MessageSquareText,
    isImplemented: true,
  },
  {
    label: "Agents / Live Trace",
    href: "/research",
    icon: Activity,
    isImplemented: true,
  },
  {
    label: "Notes",
    href: "#notes",
    icon: StickyNote,
    isImplemented: false,
    milestone: "Phase B5",
  },
  {
    label: "Collections",
    href: "#collections",
    icon: FolderArchive,
    isImplemented: false,
    milestone: "Phase B6",
  },
  {
    label: "History",
    href: "#history",
    icon: History,
    isImplemented: false,
    milestone: "Phase B6",
  },
];

interface AppSidebarProps {
  backendOnline?: boolean | null;
}

export function AppSidebar({ backendOnline = null }: AppSidebarProps) {
  const pathname = usePathname();

  return (
    <TooltipProvider delayDuration={150}>
      <aside className="fixed inset-y-0 left-0 z-30 flex w-64 flex-col border-r border-border bg-card/60 backdrop-blur-sm">
        {/* Brand Header */}
        <div className="flex h-16 items-center gap-3 border-b border-border px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary text-primary-foreground font-semibold text-sm shadow-sm select-none">
            RS
          </div>
          <div className="min-w-0 flex-1">
            <span className="block truncate text-sm font-semibold tracking-tight text-foreground">
              ResearchShastra
            </span>
            <span className="block truncate text-xs text-muted-foreground font-medium">
              Academic Workspace
            </span>
          </div>
        </div>

        {/* Primary Navigation */}
        <nav className="flex-1 space-y-1.5 overflow-y-auto px-3 py-4 scrollbar-thin">
          <div className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground/80">
            Workspace
          </div>

          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive =
              item.isImplemented &&
              (item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href));

            if (!item.isImplemented) {
              return (
                <Tooltip key={item.label}>
                  <TooltipTrigger asChild>
                    <div
                      role="button"
                      tabIndex={0}
                      className="group flex w-full cursor-not-allowed items-center justify-between rounded-md px-3 py-2 text-xs font-medium text-muted-foreground/60 transition-colors hover:bg-muted/30"
                    >
                      <div className="flex items-center gap-2.5">
                        <Icon className="h-4 w-4 text-muted-foreground/50" />
                        <span>{item.label}</span>
                      </div>
                      <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
                        {item.milestone}
                      </span>
                    </div>
                  </TooltipTrigger>
                  <TooltipContent side="right">
                    <p className="font-medium">{item.label}</p>
                    <p className="text-muted-foreground">
                      Coming in {item.milestone}
                    </p>
                  </TooltipContent>
                </Tooltip>
              );
            }

            return (
              <Link
                key={item.label}
                href={item.href}
                className={cn(
                  "flex items-center justify-between rounded-md px-3 py-2 text-xs font-medium transition-colors",
                  isActive
                    ? "bg-primary text-primary-foreground shadow-sm"
                    : "text-muted-foreground hover:bg-muted/60 hover:text-foreground",
                )}
              >
                <div className="flex items-center gap-2.5">
                  <Icon
                    className={cn(
                      "h-4 w-4",
                      isActive
                        ? "text-primary-foreground"
                        : "text-muted-foreground group-hover:text-foreground",
                    )}
                  />
                  <span>{item.label}</span>
                </div>
                {item.label === "Dashboard" && (
                  <span
                    className={cn(
                      "h-1.5 w-1.5 rounded-full",
                      isActive ? "bg-primary-foreground" : "bg-transparent",
                    )}
                  />
                )}
              </Link>
            );
          })}
        </nav>

        {/* Footer / Secondary Controls */}
        <div className="border-t border-border p-3 space-y-2">
          {/* Backend Status indicator */}
          <div className="flex items-center justify-between rounded-md bg-muted/40 px-3 py-2 text-xs">
            <span className="text-muted-foreground font-medium">Backend API</span>
            {backendOnline === true && (
              <span className="flex items-center gap-1.5 font-medium text-emerald-700">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                Online
              </span>
            )}
            {backendOnline === false && (
              <span className="flex items-center gap-1.5 font-medium text-rose-600">
                <AlertCircle className="h-3.5 w-3.5 text-rose-600" />
                Offline
              </span>
            )}
            {backendOnline === null && (
              <span className="text-muted-foreground">Checking…</span>
            )}
          </div>

          {/* Secondary Actions */}
          <Tooltip>
            <TooltipTrigger asChild>
              <div className="flex items-center justify-between px-3 py-1.5 text-xs text-muted-foreground hover:text-foreground cursor-pointer rounded transition-colors">
                <div className="flex items-center gap-2">
                  <Settings className="h-3.5 w-3.5" />
                  <span>Workspace Settings</span>
                </div>
                <Info className="h-3 w-3 opacity-60" />
              </div>
            </TooltipTrigger>
            <TooltipContent side="right">
              Configuration and project options
            </TooltipContent>
          </Tooltip>
        </div>
      </aside>
    </TooltipProvider>
  );
}
